# Thực hiện đánh giá ngoại tệ hoặc bút toán điều chỉnh theo quy trình được duyệt

## 1. Bối cảnh và kết quả học tập

Khi khóa sổ tháng, quý hoặc năm trên **SAP S/4HANA**, số dư kế toán không phải lúc nào cũng phản ánh đầy đủ nghĩa vụ và quyền lợi tại ngày báo cáo. Ví dụ: công nợ phải trả bằng USD được ghi nhận theo tỷ giá ngày hóa đơn, nhưng tỷ giá tại ngày lập báo cáo đã thay đổi; hoặc doanh nghiệp đã sử dụng một dịch vụ trong tháng nhưng chưa nhận hóa đơn. Người làm kế toán cần xử lý **đánh giá ngoại tệ (foreign currency valuation)** hoặc **bút toán điều chỉnh (adjusting journal entry)** theo chính sách được duyệt, sau đó đối chiếu số dư và giữ dấu vết kiểm toán.

Trong chương **Đối chiếu và khóa sổ** của nghiệp vụ **SAP_FUNCTIONAL**, tư vấn không chỉ biết thao tác ghi sổ. Họ phải **cấu hình và kiểm chứng quy trình SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics**, đồng thời **đối chiếu dữ liệu chủ, chứng từ, bút toán giữa các phân hệ** để xác định sai lệch. Một hóa đơn MM có thể ảnh hưởng AP và GR/IR; một hóa đơn SD ảnh hưởng AR và doanh thu; phát sinh xuất nhập kho ảnh hưởng MM/FI. Đánh giá ngoại tệ và điều chỉnh phải dựa trên các bút toán nguồn có thật, không che giấu lỗi nghiệp vụ chưa được xử lý.

Sau bài học, người học có thể:

1. Xác định **khi nào cần chạy đánh giá ngoại tệ**, khi nào cần **ghi bút toán điều chỉnh**, và khi nào phải sửa chứng từ nguồn.
2. Kiểm tra **phạm vi số dư, tỷ giá, phương pháp định giá, valuation area, accounting principle, ledger và currency type** trước khi chạy tác vụ.
3. Đọc **simulation, application log, kết quả hạch toán, reversal**, phân biệt lãi/lỗ tỷ giá chưa thực hiện và đã thực hiện.
4. Thiết kế, phê duyệt và hạch toán **journal adjustment** có số tham chiếu, chứng từ hỗ trợ, kỳ, tài khoản và trách nhiệm rõ ràng.
5. Đối chiếu báo cáo cuối kỳ giữa **FI-GL, AP, AR, MM, SD, CO** theo cùng company code, ledger, tiền tệ và thời điểm.

> **Giới hạn:** Bài sử dụng ví dụ giả định với đơn vị **VND** và ngoại tệ **USD**. Chính sách VAS, IFRS hay chuẩn kế toán của doanh nghiệp, phương pháp tỷ giá, tài khoản lãi/lỗ, kết chuyển và khả năng đảo bút toán có thể khác nhau. Các giao dịch SAP GUI/Fiori được nêu là ví dụ theo release và quyền đã cấp, không khẳng định tất cả có trên SAP S/4HANA Cloud Public Edition hoặc các cấu hình sổ phụ.

## 2. Phân biệt đánh giá ngoại tệ, chênh lệch đã thực hiện và điều chỉnh thủ công

### 2.1. Ba nhóm nghiệp vụ

| Nhóm | Điểm khởi phát | Tác động thường gặp | Bằng chứng chính |
|---|---|---|---|
| **Đánh giá ngoại tệ cuối kỳ** (*foreign currency valuation*, FCV) | Số dư/ khoản mục tiền tệ bằng ngoại tệ chưa tất toán hoặc số dư G/L cần được đánh giá tại ngày báo cáo | Ghi nhận thay đổi giá trị quy đổi theo chính sách, có thể qua tài khoản điều chỉnh và lãi/lỗ tỷ giá **chưa thực hiện** | Số dư ngoại tệ, tỷ giá, valuation method, valuation run, bút toán valuation |
| **Chênh lệch tỷ giá đã thực hiện** (*realized exchange difference*) | Thanh toán, thu tiền hoặc clearing ở tỷ giá khác lúc ghi nhận nghĩa vụ/quyền đòi nợ | Lãi/lỗ do tất toán, thường được xác định trong quá trình clearing/payment | Invoice, payment, clearing document, exchange difference posting |
| **Bút toán điều chỉnh** (*adjustment journal*) | Cần ghi nhận/điều chỉnh chi phí, doanh thu, dự phòng, phân loại tài khoản hoặc sửa sai có phê duyệt | Nợ/Có G/L, có thể ảnh hưởng CO/tài khoản đối ứng; có hoặc không cần reversal | Yêu cầu điều chỉnh, cơ sở tính, phê duyệt, journal document và đối chiếu |

**FCV không phải chính là thanh toán**: tỷ giá biến động ở ngày báo cáo có thể tạo lãi/lỗ chưa thực hiện dù hóa đơn vẫn mở. **Bút toán điều chỉnh không phải cách thay thế mặc định cho FCV**: nếu doanh nghiệp đã cấu hình tác vụ FCV chuẩn, tự post thủ công vào công nợ hoặc tài khoản đánh giá dễ gây tính trùng và sai đối chiếu AP/AR–GL.

### 2.2. Khoản mục tiền tệ và không phải tiền tệ

Khoản mục tiền tệ có quyền nhận hoặc nghĩa vụ trả **một số đơn vị tiền xác định/ có thể xác định**, như công nợ phải thu/phải trả bằng ngoại tệ, tiền gửi ngân hàng ngoại tệ, khoản vay bằng ngoại tệ. Nhưng **có giá trị hiển thị bằng ngoại tệ chưa đủ để kết luận phải đánh giá lại**; phạm vi còn phụ thuộc chuẩn kế toán và cách đo lường.

Ví dụ, hàng tồn kho, tài sản cố định theo nguyên giá hay khoản ứng trước cho hàng hóa/dịch vụ **có thể được phân loại không phải khoản mục tiền tệ** theo chính sách áp dụng; không chạy FCV cho mọi dòng có document currency khác local currency. Tư vấn SAP Functional cần đối chiếu **accounting policy → G/L master/open-item management → valuation configuration** và quyết định của người phụ trách FI.

### 2.3. Vì sao AP/AR và G/L có thể hiển thị số khác nhau?

Một hóa đơn nhà cung cấp **USD 10.000** có thể còn mở ở tài khoản AP theo **số VND ban đầu**, trong khi FI-GL đã có bút toán **balance sheet adjustment** để trình bày nghĩa vụ theo tỷ giá cuối kỳ. Tổng giá trị trình bày ở báo cáo tài chính phải xét **công nợ gốc cộng/trừ khoản điều chỉnh có liên quan**, theo cấu hình.

Do đó, **không tùy ý chỉnh sửa invoice gốc hoặc đối chiếu chỉ một G/L adjustment account với toàn bộ AP**. Cần biết valuation method ghi thẳng vào tài khoản nào hay dùng tài khoản điều chỉnh, tác động từng ledger, và liệu báo cáo AP đã bao gồm lớp đánh giá chưa.

## 3. Luồng xử lý cuối kỳ và các điểm kiểm soát

```mermaid
flowchart TD
    A["F0: Chốt phạm vi và kế hoạch khóa sổ"] --> B["F1: Đối chiếu chứng từ nguồn AP/AR/Bank/GL"]
    B --> C["F2: Kiểm tra master, tỷ giá, valuation method, ledger"]
    C --> D{"Loại nghiệp vụ cần xử lý?"}
    D -->|FCV| E["F3A: Simulation đánh giá ngoại tệ"]
    D -->|Điều chỉnh| G["F3B: Lập journal proposal và chứng từ hỗ trợ"]
    E --> H["Phân tích log, ngoại lệ, số tiền Nợ/Có"]
    G --> I["Phê duyệt nội dung, tài khoản, kỳ và đảo bút toán"]
    H --> J["F4: Post kết quả được duyệt"]
    I --> J
    J --> K["F5: Readback journal, nguồn, ledger và tỷ giá"]
    K --> L{"Đối chiếu khớp?"}
    L -->|Không| M["Phân loại sai lệch và xử lý theo quyền"]
    M --> K
    L -->|Có| N["F6: Reversal theo quy tắc; lưu bằng chứng; khóa sổ"]
```

Đây là quy trình quản trị tham khảo. **Simulation** phải chạy trước khi post nếu tác vụ/ứng dụng hỗ trợ; nhưng **phê duyệt không mặc nhiên được tạo ra bởi việc nhấn nút chạy simulation**. Phân tách người chuẩn bị, người phê duyệt và người post theo phân quyền nội bộ, đồng thời quy định ai được chạy lại/tạo reversal khi phát hiện sai.

| Checkpoint | Câu hỏi bắt buộc | Bằng chứng |
|---|---|---|
| **F0 – Scope** | Company code, valuation date, fiscal period, ledger, currency và danh sách account đã chốt? | Lịch close, scope approval, số kỳ |
| **F1 – Nguồn** | Hóa đơn, thanh toán, clearing, bank statement, open items đã post đủ? | AP/AR aging, bank reconciliation, G/L line items, document flow |
| **F2 – Quy tắc** | Exchange rate type/date, quotation, valuation method/area, tài khoản điều chỉnh, ledger group đúng? | Cấu hình, bảng tỷ giá, master data, accounting policy |
| **F3 – Dự tính** | Số dòng/tổng debit-credit, được phép hạch toán, có lỗi/dấu hiệu bất thường? | Simulation result, application log, phiếu đề xuất điều chỉnh |
| **F4 – Ghi sổ** | Journal đã post chưa, đúng reference, period và account? | Journal ID, run ID, posting date, debit-credit balance |
| **F5 – Đối chiếu** | Bút toán có khớp theo từng open item/account/currency và không bị post trùng? | FI-GL, AP/AR, valuation log, reconciliation |
| **F6 – Hoàn tất** | Có cần reverse, đến kỳ nào, người phê duyệt và lưu vết? | Reversal link, close checklist, signed approval |

## 4. Chuẩn bị dữ liệu và cấu hình đánh giá ngoại tệ

### 4.1. Thông tin cơ bản cần khóa trước khi chạy

| Trường | Ví dụ | Điểm dễ nhầm |
|---|---|---|
| Company code | **C001** | Không chạy nhầm company hoặc gộp số dư khác chính sách |
| Valuation date | **31/12/2026** | Khác posting date, document date và clearing date |
| Fiscal year/period | **2026/12** | Kỳ đánh giá phải được phép post theo closing schedule |
| Ledger / accounting principle | **0L** hoặc nhóm ledger được duyệt | Song song chuẩn kế toán có thể dùng phương pháp và tài khoản khác |
| Transaction / local currency | **USD / VND** | Không đồng nhất tỷ giá kế toán với tỷ giá thanh toán ngân hàng |
| Exchange rate type | Ví dụ **M** nếu được chọn trong cấu hình | Không mặc định mọi doanh nghiệp dùng M cho close |
| Valuation method | Chính sách được duyệt: cách tính và bút toán điều chỉnh | Có thể khác cho open item và balance account |
| Valuation area | Phạm vi xác định phương pháp/accounting principle | Không phải plant hoặc storage location |
| Valuation scope | Open items AR/AP, tài khoản G/L đủ điều kiện | Không tính mọi document currency có ngoại tệ |
| Reversal rule | Đảo ngày đầu kỳ sau hoặc phương pháp khác theo thiết kế | Không áp đặt auto-reversal trong mọi phương pháp |
| Posting parameters | Posting date, document type, reversal date/reason nếu có | Sai kỳ hoặc run lặp gây số dư sai |

**Đơn vị tỷ giá:** Cặp **1 USD = 25.000 VND** trong bài là cách báo giá trực tiếp VND/USD. Hệ thống SAP có thể lưu direct/indirect quotation, exchange rate factors hoặc rate theo currency type. Trước khi nhân/chia, phải xác nhận quy ước tỷ giá **sau quy đổi** và độ chính xác/rounding của company code.

### 4.2. Kiểm tra trước khi chạy

1. **Đóng các phần việc nguồn theo cut-off:** Hóa đơn phải thu/phải trả, payment, clearing, bank postings và các adjustment quan trọng đã được ghi nhận đến ngày đánh giá theo lịch close.
2. **Đối chiếu công nợ và số dư GL:** Tổng open items phù hợp với sổ cái trong phạm vi đã xác định; giải thích các khoản treo và chứng từ đã đảo.
3. **Kiểm tra master:** G/L account được phân loại đúng; open-item management/foreign currency balance phù hợp; BP, company code, currency, account determination và revaluation accounts đã được duy trì.
4. **Kiểm tra tỷ giá:** Tỷ giá ngày 31/12/2026, rate type được phê duyệt, hệ số quy đổi, đơn vị, ngày hiệu lực, tình trạng missing rate và quy tắc tìm ngày gần nhất.
5. **Kiểm tra phương pháp:** Method/area đã được map với ledger/accounting principle, gain/loss GL account, adjustment account và quy tắc reversal/valuation difference phù hợp.
6. **Kiểm tra vận hành:** Posting period mở đúng, job schedule không chồng, không còn valuation run trước chưa được xử lý theo thiết kế; quyền thực thi và phê duyệt rõ ràng.
7. **Ghi baseline:** Số dư gốc, số item, document reference, currency, snapshot timestamp. Đây là cơ sở so với simulation và kết quả.

Tại SAP S/4HANA on-premise/Private Edition có thể dùng **FAGL_FCV** trong những môi trường hỗ trợ; hệ thống Fiori có các ứng dụng/công việc **Foreign Currency Valuation / Schedule General Ledger Jobs** tùy bản phát hành. Việc quản trị exchange rate có thể thông qua **OB08** hoặc ứng dụng quản lý tỷ giá được phép truy cập. Chỉ dùng transaction/app có trong deployment thực tế, không tự sửa rate table trong môi trường sản xuất để vượt qua một lỗi valuation.

### 4.3. Phân biệt hai kiểu đối tượng đánh giá

**A — Open items (AP/AR và tài khoản có quản lý khoản mục mở):** Xác định hóa đơn/chứng từ **còn mở tại valuation date** và đủ điều kiện theo rule. Truy từng item: document currency amount, local currency carrying value, partial clearing, due date, posting/clearing date và account assignment. Một khoản đã **cleared sau ngày 31/12** có thể vẫn còn mở tại **31/12**; tránh lấy chỉ danh sách đang mở tại ngày chạy báo cáo tháng 01 làm danh sách ở ngày 31/12.

**B — Foreign currency G/L balances:** Một số tài khoản như ngân hàng ngoại tệ, khoản vay, các G/L khác theo phạm vi chính sách được đánh giá theo **số dư ngoại tệ** tại valuation date. Không lấy tổng phát sinh debit/credit ngoại tệ trong kỳ làm balance cuối kỳ; phải tính opening + net movements và xét loại tài khoản, clearing và valuation history.

Nếu cùng một khoản đã được xử lý theo phương pháp đánh giá open item, **không đánh giá lặp khoản đó như một G/L balance độc lập** trừ khi quy tắc hệ thống đã phân định đúng phạm vi. Khác biệt giữa open-item valuation và balance valuation ảnh hưởng cách chọn account, phản ánh điều chỉnh và reversal.

## 5. Công thức và cách đọc chênh lệch tỷ giá

Giả định đơn giản **một ngoại tệ USD, một bản giá VND, không có partial clearing, charge hay rounding**:

\[
\text{Giá trị quy đổi cuối kỳ (VND)}
=\text{Số dư USD}\times\text{Tỷ giá cuối kỳ (VND/USD)}.
\]

\[
\Delta_{\text{valuation}}
=\text{Giá trị quy đổi cuối kỳ}
-\text{Giá trị đang ghi nhận trên cơ sở so sánh tương ứng}.
\]

Với **tài sản tiền tệ** (ví dụ phải thu), \(\Delta>0\) thường thể hiện **tăng giá trị tài sản** và lãi tỷ giá chưa thực hiện; \(\Delta<0\) thể hiện giảm tài sản và lỗ. Với **nợ tiền tệ** (ví dụ phải trả), chiều tác động lợi nhuận **đảo ngược**: nợ USD tăng giá VND gây lỗ.

**Lưu ý phương pháp:** Giá trị “đang ghi nhận” dùng để tính delta phải nhất quán với kiểu valuation run: so với giá trị gốc hay giá trị đã đánh giá ở kỳ trước, có reversal hay không, có nhiều ledger/currency type hay không. Vì vậy **delta trong ví dụ là minh họa về kinh tế**; số journal mới cần post thực tế chỉ được xác định sau khi xem valuation method và lịch sử chạy.

### 5.1. Ma trận dấu chênh lệch

| Đối tượng | USD tăng giá so VND | USD giảm giá so VND |
|---|---|---|
| **Khoản phải thu USD (AR asset)** | Giá trị quy đổi tăng → **lãi chưa thực hiện** | Giá trị quy đổi giảm → **lỗ chưa thực hiện** |
| **Khoản phải trả USD (AP liability)** | Nghĩa vụ quy đổi tăng → **lỗ chưa thực hiện** | Nghĩa vụ quy đổi giảm → **lãi chưa thực hiện** |
| **Tiền USD tại ngân hàng (asset)** | Tăng giá trị quy đổi → **lãi chưa thực hiện** | Giảm giá trị quy đổi → **lỗ chưa thực hiện** |
| **Khoản vay USD (liability)** | Tăng nợ quy đổi → **lỗ chưa thực hiện** | Giảm nợ quy đổi → **lãi chưa thực hiện** |

Không xác định lãi/lỗ chỉ từ dấu delta mà thiếu **bản chất Nợ/Có và trạng thái số dư**. Đối với tài khoản có số dư âm hoặc tài khoản đối ứng đặc biệt, cần tính đúng theo dấu hạch toán và valuation rule của SAP.

## 6. Ví dụ A: đánh giá công nợ phải trả USD cuối kỳ

### 6.1. Dữ kiện và phép tính

Giả định company code **C001** dùng VND làm currency ghi sổ chính cho ví dụ, còn **AP invoice INV-USD-01** có giá trị **10.000 USD**. Hóa đơn được post ngày **10/12/2026** ở tỷ giá giả định **25.000 VND/USD** và **chưa thanh toán tại 31/12/2026**. Tỷ giá đã được FI phê duyệt cho ngày 31/12/2026 là **25.500 VND/USD**. Không có thuế, discount, partial payment, khác biệt định giá ban đầu hoặc các chứng từ ngoại tệ khác trong phạm vi ví dụ.

| Thành phần | Phép tính | Số tiền |
|---|---|---:|
| AP ban đầu | 10.000 USD × 25.000 | **250.000.000 VND** |
| Nghĩa vụ quy đổi cuối kỳ | 10.000 USD × 25.500 | **255.000.000 VND** |
| Chênh lệch phải ghi nhận về mặt kinh tế | 255.000.000 − 250.000.000 | **5.000.000 VND lỗ chưa thực hiện** |

### 6.2. Mô hình bút toán minh họa

Giả định cấu hình sử dụng **tài khoản điều chỉnh công nợ phải trả** (balance sheet adjustment account) riêng:

| Ngày / chứng từ | Nợ | Có | Số tiền |
|---|---|---|---:|
| 10/12/2026 – AP invoice (giản lược) | Chi phí/hàng mua phù hợp | AP nhà cung cấp | **250.000.000 VND** |
| 31/12/2026 – FCV adjustment | **Lỗ tỷ giá chưa thực hiện** | **Tài khoản điều chỉnh AP** | **5.000.000 VND** |

Ngay sau FCV, AP open item gốc vẫn có thể thể hiện **10.000 USD / 250.000.000 VND** trong sổ chi tiết, trong khi nghĩa vụ trình bày **AP 250 triệu + điều chỉnh 5 triệu = 255 triệu VND** trong cấu hình minh họa. Không tự gán tài khoản số hiệu hay posting key cho ví dụ này; chúng phụ thuộc chart of accounts và setup.

**Đối chiếu tối thiểu:** Một invoice USD 10.000 còn mở; run đã chọn item đó; bút toán FCV **Nợ lỗ 5.000.000/Có AP adjustment 5.000.000**; tổng Nợ = tổng Có; adjustment account được kết nối chính xác với phạm vi báo cáo công nợ, không có dòng đánh giá trùng.

### 6.3. Reversal đầu kỳ sau và thanh toán: không tính lỗ hai lần

Giả định doanh nghiệp cấu hình **đảo bút toán FCV ngày 01/01/2027**, và thanh toán đủ **10.000 USD ngày 10/01/2027** ở tỷ giá giả định **25.300 VND/USD**, không có phí/nghiệp vụ ngân hàng khác. Với giả định clearing ghi lỗ tỷ giá thực hiện so với giá gốc:

| Ngày | Nợ | Có | Số tiền |
|---|---|---|---:|
| 01/01 – Reversal FCV | Tài khoản điều chỉnh AP | Lỗ tỷ giá chưa thực hiện (đảo khoản đã ghi) | **5.000.000 VND** |
| 10/01 – Thanh toán | AP nhà cung cấp | Ngân hàng | **250.000.000 VND** phần công nợ gốc |
| 10/01 – Phần chênh lệch trong thanh toán | Lỗ tỷ giá đã thực hiện | Ngân hàng | **3.000.000 VND** |

Hai dòng ngày thanh toán biểu diễn một **bút toán cân bằng**: Nợ AP **250.000.000** + Nợ lỗ đã thực hiện **3.000.000** = Có ngân hàng **253.000.000 VND**. Sau reversal, tài khoản điều chỉnh AP của ví dụ trở về **0**.

Theo logic đơn giản hóa: tháng 12 ghi **lỗ chưa thực hiện 5 triệu**; tháng 01 đảo lỗ 5 triệu rồi ghi **lỗ thực hiện 3 triệu**, tạo **tác động lãi ròng 2 triệu trong tháng 01**. Xét cả hai kỳ, tổng tác động tỷ giá của nghĩa vụ từ khi ghi nhận đến lúc thanh toán là **lỗ 3 triệu**, nhất quán với \(253-250=3\) triệu. Không cộng **5 + 3 = 8 triệu** thành lỗ cuối cùng.

**Điều kiện để ví dụ đúng:** Doanh nghiệp dùng reversal method được mô tả; settlement phát sinh realized difference như giả định; không có valuation retained/delta approach khác. Một số cấu hình SAP và chuẩn kế toán sử dụng cách ghi đánh giá khác, nên phải lấy journal posting thực tế làm bằng chứng, không sao chép bút toán từ bài học vào production.

### 6.4. Nếu hóa đơn đã được clearing tại valuation date

Nếu invoice **được thanh toán đầy đủ trước 31/12/2026**, nó không còn là **open item** cần đánh giá tại ngày cuối kỳ theo phương pháp open-item valuation thông thường. Khi đó phải đối chiếu **clearing date, payment document, realized FX difference**; không đánh giá lại một khoản đã tất toán rồi ghi thêm unrealized gain/loss.

Nếu invoice được **partial clearing** trước ngày đánh giá, cần xác định **số dư ngoại tệ còn mở tại ngày 31/12** theo cơ chế open item/partial payment/residual item thực tế, không nhân toàn bộ 10.000 USD nếu chỉ còn nghĩa vụ 6.000 USD.

## 7. Ví dụ B: khoản phải thu và số dư ngân hàng ngoại tệ

Các tình huống dưới đây **độc lập với ví dụ AP ở mục 6**; không cộng USD hoặc VND giữa các ví dụ khi tính kết quả cho một chứng từ.

### 7.1. Đánh giá khoản phải thu USD

Company code **C001** có hóa đơn phải thu **AR-USD-02** còn mở **8.000 USD**, ghi nhận ban đầu ở **25.000 VND/USD** vào sổ. Tỷ giá được duyệt ngày **31/12/2026** là **25.500 VND/USD**.

| Chỉ tiêu | Phép tính | VND |
|---|---|---:|
| AR ban đầu | 8.000 × 25.000 | **200.000.000** |
| AR quy đổi cuối kỳ | 8.000 × 25.500 | **204.000.000** |
| Chênh lệch valuation | 204.000.000 − 200.000.000 | **+4.000.000** |

Vì **AR là tài sản tiền tệ**, tăng giá trị quy đổi tạo **lãi tỷ giá chưa thực hiện 4.000.000 VND** trong giả định. Nếu dùng tài khoản điều chỉnh AR riêng, bút toán minh họa là **Nợ tài khoản điều chỉnh AR 4 triệu / Có lãi tỷ giá chưa thực hiện 4 triệu**. Kết quả phù hợp khi **giá trị AR trình bày 200 + 4 = 204 triệu VND**, mỗi item được tính một lần và tài khoản điều chỉnh được phản ánh đúng trong báo cáo tài chính.

Nếu tỷ giá cuối kỳ **giảm xuống 24.500 VND/USD** thay vì tăng, giá trị quy đổi là **196.000.000 VND**, delta **−4.000.000 VND**, phản ánh **lỗ chưa thực hiện** đối với AR. Không giữ nguyên chiều Nợ/Có của trường hợp tỷ giá tăng.

### 7.2. Đánh giá tài khoản ngân hàng ngoại tệ

Một tài khoản ngân hàng USD đủ điều kiện đánh giá có **số dư cuối kỳ 20.000 USD**, giá trị ghi sổ trước valuation **500.000.000 VND**. Tỷ giá cuối kỳ được FI phê duyệt **25.400 VND/USD**:

\[
Q_{\text{bank, closing}}=20.000\times25.400=508.000.000\ \text{VND}.
\]

\[
\Delta=508.000.000-500.000.000=+8.000.000\ \text{VND}.
\]

Vì ngân hàng ngoại tệ là **tài sản tiền tệ**, trường hợp đơn giản này có **lãi tỷ giá chưa thực hiện 8.000.000 VND**. Cách post có thể **Nợ tài khoản ngân hàng hoặc tài khoản điều chỉnh liên quan / Có lãi tỷ giá** tùy valuation method và thiết kế tài khoản. Phải phân biệt **balance valuation** với **open-item valuation** của AP/AR, kiểm tra giá trị quy đổi theo currency type và ledger, và không tự post thêm một journal 8 triệu nếu tác vụ FCV đã ghi nhận thành công.

**Không dùng ví dụ định khoản để quyết định số tài khoản**: ví dụ AR 4 triệu, ngân hàng 8 triệu chỉ mô tả kinh tế. Account assignment cụ thể, việc ghi thẳng vào balance sheet account, cách đảo và cách hạch toán song song do customizing và accounting principle quyết định.

## 8. Thực hiện foreign currency valuation trong SAP theo quy trình được duyệt

### 8.1. Lựa chọn tác vụ và đối tượng

Trước khi mở chương trình/app, lập **phiếu tác vụ FCV**: company code **C001**, valuation date **31/12/2026**, fiscal period **2026/12**, area/method, ledger/accounting principle, exchange rate type, scope **open items và/hoặc G/L balances**, posting date và reversal behavior. Các bước chỉ thực hiện trên môi trường/ứng dụng được phân quyền.

Ở hệ thống SAP GUI phù hợp, **FAGL_FCV** là một điểm vào có thể sử dụng cho foreign currency valuation. Trong các phiên bản S/4HANA và giao diện Fiori, tác vụ có thể nằm trong ứng dụng **Perform Foreign Currency Valuation**, **Schedule General Ledger Jobs** hoặc giải pháp closing tương ứng. **Không kết luận chính xác tên giao dịch từ bài học** nếu chưa kiểm tra phiên bản hệ thống; không áp dụng cùng cấu hình song song cho cả hai ứng dụng khi có nguy cơ chạy trùng.

### 8.2. Chạy test/simulation

1. **Xác định tập chọn:** company code, valuation date, valuation area, exchange rate type, account/customer/vendor scope và ledger phù hợp.
2. **Bật chế độ kiểm thử** (*test run/simulation*) nếu tác vụ có hỗ trợ; không phát sinh journal chính thức tại bước này.
3. **Đọc kết quả theo đối tượng**: số open item hoặc tài khoản đã chọn, document currency, local/group currency, historical carrying amount, valuation amount, delta và dự kiến G/L postings.
4. **Kiểm tra log lỗi**: thiếu rate, thiếu account determination, không tìm được ledger/valuation area, currency không được phép, document đã cleared hoặc thiếu dữ liệu.
5. **Đối chiếu với bảng tính kiểm soát**: ít nhất vài dòng material nhất về số dư, ngoại tệ, đơn vị, tỷ giá và dấu gain/loss, không chỉ tổng chạy.
6. **Lấy phê duyệt**: lưu test run ID, log, thống kê tổng Nợ/Có, exceptions và người duyệt theo chính sách.

Một simulation thành công về mặt kỹ thuật có thể vẫn sai **vì chọn nhầm kỳ, tài khoản hoặc rate type**. Duyệt số liệu trên chính selection criteria và dữ liệu nguồn, không chỉ xem không có error.

### 8.3. Post valuation và giữ dấu vết

Sau phê duyệt:

1. Giữ nguyên hoặc ghi rõ các thay đổi cần thiết từ **selection parameters** ở simulation; nếu nguồn/rate đã đổi, simulation lại theo dữ liệu mới.
2. Chạy tác vụ **update/posting** đúng company code, valuation area và ledger theo lịch close; không chạy đồng thời một lần khác cùng phạm vi.
3. Ghi **run ID/job ID**, ngày giờ, user/service user, số đối tượng thành công, lỗi và tổng debit-credit theo currency.
4. Tra **journal documents** được tạo, thông tin reference/valuation run, currency, G/L, posting period, ledger và reversal reference nếu cấu hình phát sinh.
5. Kiểm tra **AP/AR open item** vẫn đúng foreign currency; chênh lệch đánh giá được trình bày theo adjustment account/ledger; kiểm tra G/L bank balances riêng.
6. Nếu có **lỗi partial posting hoặc message retry**, xác minh đã post gì trước khi chạy lại; ưu tiên xử lý theo cơ chế run/reversal chính thức và change control.

**Nguyên tắc chống trùng:** Không chạy lặp cùng ngày, cùng area/ledger/scope như một *new valuation run* mà chưa xem trạng thái kỳ trước và chính sách định giá. Một số phương pháp dùng **delta valuation** hoặc ghi chênh lệch bổ sung; một số dùng **full valuation with reversal**. Kết quả chạy lại có thể phụ thuộc logic hệ thống, nên không thể khẳng định mọi lần chạy sẽ tự động chống trùng hoặc mọi lần chạy sẽ nhân đôi số tiền.

### 8.4. Reversal và đánh giá kỳ tiếp theo

Nếu phương pháp được duyệt yêu cầu **reverse vào ngày đầu kỳ kế tiếp**, phải xác nhận:

- Reversal document **tham chiếu đúng journal định giá gốc**, đúng company code, ledger, posting date, reversal reason, currency.
- Tổng đảo bằng đúng lượng cần đảo; nếu có điều chỉnh valuation lần sau, không đảo nhầm chứng từ mới hoặc chứng từ gốc.
- Những hóa đơn đã thanh toán sau ngày cuối kỳ được ghi nhận **realized exchange difference** theo clearing/payment, độc lập với reversal của unrealized valuation.
- Cuối kỳ sau, tác vụ valuation chọn đúng **open items và balance tại valuation date mới**, không sử dụng danh sách chụp sai thời điểm.

**Không phải mọi valuation đều đảo tự động**. Có cấu hình/dạng đánh giá giữ giá trị valuation hoặc tính delta giữa các kỳ; vì vậy phải kiểm tra tài liệu phương pháp và document flow. Việc hủy/đảo kết quả đã post cần được phê duyệt tương ứng vì ảnh hưởng số dư đóng kỳ.

## 9. Bút toán điều chỉnh theo quy trình được duyệt

### 9.1. Khi nào cần điều chỉnh bằng journal?

Đánh giá ngoại tệ là một loại bút toán điều chỉnh có thể được **hệ thống sinh tự động** từ rules và số dư. Bên cạnh đó, bộ phận tài chính có thể cần **manual or controlled journal adjustment** cho các trường hợp:

| Nhu cầu điều chỉnh | Ví dụ | Kiểm soát trọng yếu |
|---|---|---|
| **Accrual** – chi phí đã phát sinh nhưng chưa có chứng từ cuối cùng | Dịch vụ tháng 12 đã sử dụng, hóa đơn đến tháng 01 | Hợp đồng, biên bản nghiệm thu, phép tính, reversal/true-up |
| **Reclassification** – phân loại lại | Nợ ngắn hạn và dài hạn theo chính sách | Hai tài khoản đúng bản chất, không tạo P&L giả |
| **Provision/estimate** – khoản ước tính theo chính sách | Dự phòng được duyệt với căn cứ định lượng | Cơ sở ước tính, phạm vi, owner, lịch rà soát |
| **Correction** – sửa bút toán sai | G/L account hoặc cost center bị post sai | Ưu tiên sửa/reverse chứng từ nguồn khi quy trình yêu cầu |
| **Deferral/prepayment allocation** | Phân bổ khoản trả trước cho các kỳ hưởng lợi | Lịch phân bổ, kỳ hiệu lực, số còn lại |
| **Late posting/true-up** | Chi phí thực tế khác accrual kỳ trước | Đối chiếu accrual–invoice và tránh ghi chi phí trùng |

Một **sai lệch stock MM** hoặc **AP invoice sai số tiền** không mặc định được phép sửa bằng journal trực tiếp vào reconciliation account. Nếu nguồn nghiệp vụ có chức năng reversal/correction, phải xử lý bằng quy trình tương ứng để giữ **FI-GL khớp subledger và document flow**. Manual journal không nên thay thế hóa đơn, credit memo, payment, MM goods movement hay settlement khi các nghiệp vụ đó còn cần thực hiện.

### 9.2. Hồ sơ chuẩn bị journal

Một **journal adjustment proposal** cần tối thiểu:

| Trường | Mục đích |
|---|---|
| Reference / adjustment ID | Nhận diện duy nhất yêu cầu, ngăn post trùng |
| Business reason | Giải thích bản chất nghiệp vụ, tại sao phải ghi kỳ này |
| Supporting evidence | Hợp đồng, invoice, reconciliation, tính toán, số chứng từ nguồn |
| Company code, ledger & currency | Xác định sổ chịu ảnh hưởng và đơn vị tiền hạch toán |
| Posting date / fiscal period | Đảm bảo đúng cut-off và kỳ đang cho phép |
| Document type / G/L accounts | Đúng loại journal và tài khoản Nợ/Có |
| Account assignment | Cost center, profit center, segment, internal order, WBS... nếu bắt buộc |
| Amount & currency | Đủ nguyên tệ/quy đổi, rate khi cần, cân bằng Nợ/Có |
| Tax treatment | Có/không có thuế, tax code và chứng từ hợp lệ theo chính sách |
| Reversal / follow-up | Ngày, nguyên nhân, bút toán đảo hoặc lịch true-up |
| Maker, checker, approver | Người lập, người kiểm soát và người phê duyệt, segregation of duties |
| Posting evidence | Journal ID, timestamp, document status, linked reversal ID |

Với journal phát sinh từ chi phí liên quan **CO**, cần xem **cost element và CO object**; một chứng từ cân bằng FI nhưng thiếu cost center hoặc ghi vào **sai profit center** có thể khiến báo cáo quản trị sai.

### 9.3. Chu trình thực hiện

1. **Nêu sai lệch và tiêu chí điều chỉnh:** So sánh số hiện tại với bằng chứng kinh tế, xác định chênh lệch cần post và kỳ cần ghi.
2. **Chọn phương pháp đúng:** FCV standard run, accrual/reclassification, reversal tài liệu sai, credit/debit memo, hoặc điều chỉnh subledger. Xác minh có được phép dùng manual G/L journal không.
3. **Lập tài liệu tính toán:** công thức, tỷ giá/giá, số lượng, tiền tệ, tài khoản, cost center, reference và chứng cứ.
4. **Kiểm tra chính sách và account mapping:** đúng G/L, document type, ledger, profit center, tax/CO fields, posting period, tương tác với FI-GL/AP/AR/MM.
5. **Tạo đề xuất và trình phê duyệt:** reviewer độc lập đối chiếu cơ sở tính, hạn mức, chữ ký và tránh yêu cầu trùng.
6. **Post trên app được cấp quyền:** có thể dùng chức năng **Post General Journal Entries**, **Verify General Journal Entries** hoặc nghiệp vụ SAP GUI tương đương (ví dụ **FB50/FB01**) tùy release; không giả định tất cả đều có.
7. **Readback và đối chiếu:** tìm journal theo reference, xác nhận trạng thái posted, tổng Nợ = tổng Có, giá trị ở G/L đúng ledger/kỳ, CO object được gán đúng, có đủ attachments/approval.
8. **Reverse/true-up nếu được duyệt:** theo ngày và loại bút toán dự kiến; kiểm tra tác động kỳ sau.
9. **Lưu hồ sơ close:** adjustment register, chứng từ nguồn, run log, journal/reversal IDs, người kiểm tra và người ký.

Để tránh xung đột kiểm soát, **người đề nghị không nên tự phê duyệt rồi post khoản trọng yếu** nếu chính sách phân tách nhiệm vụ (SoD) yêu cầu độc lập. Quy trình phê duyệt có thể được cấu hình trong workflow hoặc quản lý ngoài SAP; bài học không khẳng định nhấn nút Post đồng nghĩa đã được duyệt.

## 10. Ví dụ C: accrual chi phí tháng 12 và điều chỉnh khi có hóa đơn

### 10.1. Dữ kiện giả định độc lập

Company code **C001** đã sử dụng dịch vụ logistics trong **tháng 12/2026**. Nhà cung cấp chưa phát hành hóa đơn trước ngày khóa sổ; biên bản nghiệm thu và hợp đồng cho phép **ước tính hợp lệ 12.000.000 VND chưa bao gồm thuế**. Doanh nghiệp phê duyệt ghi accrual cho tháng 12; journal được cấu hình **reversal ngày 01/01/2027**. Ngày **10/01/2027**, nhà cung cấp gửi hóa đơn thực tế **12.400.000 VND chưa thuế** và hóa đơn được xử lý bình thường trong MM/FI; ví dụ bỏ qua thuế, chiết khấu và chênh lệch tiền tệ.

### 10.2. Bút toán theo từng mốc

| Ngày | Nợ | Có | VND | Chứng từ kiểm tra |
|---|---|---|---:|---|
| **31/12/2026** – accrual | Chi phí dịch vụ logistics | Chi phí phải trả/accrued liability | **12.000.000** | Journal được duyệt, căn cứ tính |
| **01/01/2027** – reversal | Chi phí phải trả/accrued liability | Chi phí dịch vụ logistics | **12.000.000** | Reversal reference tới journal tháng 12 |
| **10/01/2027** – hóa đơn thực | Chi phí logistics theo nghiệp vụ mua | AP nhà cung cấp | **12.400.000** | Invoice, PO/GR/SES nếu áp dụng, FI document |

Đánh giá:

- **Tháng 12/2026:** Có chi phí **12.000.000 VND** theo nguyên tắc cut-off của ví dụ, cùng nghĩa vụ accrual.
- **Tháng 01/2027:** Reversal ghi **giảm chi phí 12.000.000**, hóa đơn ghi **tăng chi phí 12.400.000**, nên tác động chi phí ròng của tháng 01 với hai sự kiện này là **+400.000 VND**.
- **Cộng hai kỳ:** Chi phí ròng **12.000.000 + 400.000 = 12.400.000 VND**, nhất quán hóa đơn thực; accrued liability về **0** nếu reversal đúng, AP còn mở đến khi thanh toán.

Nếu doanh nghiệp sử dụng **phương pháp không auto-reversal**, cần có **true-up** bằng journal khác tương ứng; **không post thêm nguyên 12,4 triệu vào một khoản accrual 12 triệu đang còn và gọi kết quả là đúng**.

### 10.3. Vì sao không thay invoice bằng một bút toán G/L?

Nếu chỉ Nợ chi phí/Có một tài khoản công nợ thủ công mà không có **vendor invoice** trong quy trình bắt buộc, AP aging không có open item đúng, payment run và thuế có thể sai. Do đó accrual tháng 12 phục vụ **cut-off**, nhưng hóa đơn tháng 01 vẫn phải đi qua nghiệp vụ AP/MIRO hoặc Fiori theo cấu hình, với kiểm soát PO/GR/SES. Đối chiếu **accrual → reversal → invoice → AP** mới chứng minh hoàn tất.

### 10.4. Mở rộng: reclassification không tạo chi phí mới

Giả sử doanh nghiệp cần chuyển **30.000.000 VND** trong ví dụ độc lập từ tài khoản nợ dài hạn sang nợ ngắn hạn theo hồ sơ đã duyệt. Journal có thể là **Nợ nợ dài hạn 30 triệu / Có nợ ngắn hạn 30 triệu**, theo số dư có và chính sách phân loại; **không ảnh hưởng tổng nợ hoặc P&L**. Trước khi post, kiểm tra khoản nào đến hạn, có mở theo từng đối tượng hay không và liệu cần dùng quy trình subledger thay vì journal GL để giữ đối chiếu.

## 11. Khi nào phải sửa chứng từ nguồn thay vì journal điều chỉnh?

| Tình huống | Hướng xử lý mặc định cần kiểm tra | Nguy cơ nếu journal trực tiếp |
|---|---|---|
| PO/GR sai số lượng hoặc hạch toán tồn | Quy trình MM: sửa delivery, reverse goods movement, GR bổ sung có hàng thật | IM stock và FI G/L không khớp; xuất hiện stock/value ảo |
| Vendor invoice sai giá, chưa được clearing | Credit memo, cancel/repost hoặc sửa invoice theo phân quyền | AP aging và tài khoản G/L lệch |
| Customer billing sai doanh thu | SD billing cancel/correction và accounting transfer tương ứng | AR và FI revenue khác document flow |
| Production order thiếu GI/confirmation | PP/MM: xác nhận, backflush/COGI, reversal đúng chứng từ | Actual CO cost không phản ánh thực tế lệnh |
| Open item đã thanh toán nhưng còn trong báo cáo FCV | Kiểm tra clearing status, selection date và reconciliation | Đánh giá trùng khoản đã tất toán |
| G/L sai do manual journal được phép sửa | Reverse và repost journal theo chính sách | Tăng nguy cơ làm mất nguồn gốc nếu sửa trực tiếp số dư |
| Chỉ thiếu chi phí chưa có invoice trước cut-off | Accrual đã duyệt, có reversal/true-up | Không phản ánh chi phí kỳ phát sinh |

**Nguyên tắc:** Điều chỉnh kết quả cuối kỳ phải giữ được **dấu vết kinh tế và dòng chứng từ gốc**. Không dùng một journal tự do để bù tổng số dư sai khi nguồn thực tế là thiếu inventory posting, AP/AR item hoặc chưa chạy settlement.

## 12. Đối chiếu cuối kỳ giữa FI-GL, AP, AR, MM, SD và CO

### 12.1. Các đường nối dữ liệu cần theo dõi

```mermaid
flowchart LR
    A["MM: PO / GR / Invoice"] --> B["AP: Vendor open items"]
    A --> C["FI-GL: Inventory / GR-IR / Expense"]
    D["SD: Delivery / Billing"] --> E["AR: Customer open items"]
    D --> F["FI-GL: COGS / Revenue"]
    G["PP: GI / Confirmation / Settlement"] --> H["CO: Production cost object"]
    H --> I["FI-GL: Cost / WIP / Variance"]
    B --> J["FCV: Open-item valuation"]
    E --> J
    K["Bank / Loan foreign currency balances"] --> L["FCV: G/L balance valuation"]
    J --> M["FI-GL: FX gain/loss + B/S adjustment"]
    L --> M
    N["Approved manual journal adjustments"] --> O["FI-GL: Accrual / Reclass / Correction"]
    C --> P["Reconcile close balances"]
    F --> P
    I --> P
    M --> P
    O --> P
```

**FI-GL** là nơi tổng hợp các giá trị kế toán, nhưng việc một journal có trong Universal Journal chưa tự động chứng minh quy trình AP, AR, MM hoặc CO hoàn tất. Với ví dụ khoản AP cần đánh giá ngoại tệ, **phải đối chiếu cả open item, adjustment account, lãi/lỗ, reversal và clearing**; với accrual, kiểm tra invoice đến sau và khoản đã đảo.

### 12.2. Cơ sở so sánh thống nhất

| Trục đối chiếu | Lựa chọn cần ghi rõ | Tác động nếu so sai |
|---|---|---|
| **Company code** | C001 hoặc tập company hợp lệ | Gộp số dư khác thực thể pháp lý |
| **Ledger/accounting principle** | 0L, ledger khác hoặc ledger group được duyệt | Chênh do chính sách định giá khác |
| **Currency type** | Document currency, company code currency, group currency... | So USD với VND hoặc group currency sai |
| **Fiscal period và posting date** | 2026/12, tới 31/12/2026 | Đưa bút toán sau cut-off vào tháng 12 |
| **Reversal treatment** | Bao gồm/loại trừ bút toán đảo ở ngày phù hợp | Tính trùng hoặc thiếu tác động FX/accrual |
| **Reference/correlation** | Invoice ID, customer/vendor, valuation run, journal ID | Không nối được nguồn và bút toán kết quả |
| **Status** | Open/cleared, posted/parked, reversed, in progress | Đếm item không còn hiệu lực |
| **Rate source** | Rate type, ngày, quotation và yếu tố quy đổi | Khác giá trị do rate đầu vào |
| **Sign convention** | Debit positive/credit negative hoặc quy ước báo cáo | Báo gain thành loss hoặc ngược lại |

Với dữ liệu đa tiền tệ hoặc nhiều ledger, nên so **từng bộ company–ledger–currency type–account–valuation area**, sau đó mới tổng hợp. Mọi bảng reconciliation cần ghi rõ **time zone/snapshot** và liệu các job cuối kỳ đã hoàn tất trước khi chụp hay chưa.

### 12.3. Bảng đối chiếu từng luồng

| Luồng | Bằng chứng nguồn | Bằng chứng tại FI-GL | Điều kiện nghiệm thu |
|---|---|---|---|
| **AP foreign currency** | Hóa đơn USD còn mở tại valuation date, vendor, outstanding amount | FX valuation adjustment, unrealized gain/loss, run ID | Giá trị quy đổi hợp lệ, item được chọn đúng, reversal đúng quy tắc |
| **AR foreign currency** | Customer open item, clearing history, rate | B/S adjustment AR và FX gain/loss | Số dư phải thu trình bày đúng, không định giá item đã clearing trước date |
| **Bank G/L ngoại tệ** | Bank G/L, currency balance và bank reconciliation | Journal valuation cho G/L balance | Giá trị quy đổi và account assignment đúng, không trùng với open-item run |
| **MM purchase/accrual** | PO, GR/IR, service entry, invoice status | Expense/accrual journal, GL và AP | Cut-off hợp lệ, không trùng invoice khi tháng sau đến |
| **SD billing** | Billing, accounting transfer status, AR open item | Revenue/tax/AR; FX valuation nếu đủ điều kiện | Ghi nhận đủ, đúng doanh thu và kỳ, không đánh giá billing chưa post |
| **PP/CO** | GI, confirmation, settlement, WIP/variance | Journal chi phí/variance/settlement | Khoản điều chỉnh CO được đối chiếu với cost object và kỳ |

### 12.4. Công thức đối chiếu hiệu quả

Đối với một tập item đã xác định:

\[
\text{Delta valuation kiểm soát}
=\sum_i(\text{Closing converted value}_i-\text{Carrying value}_i).
\]

Tổng này cần được so với **journal valuation net** có cùng **scope, ledger, currency, accounting principle, date** và **phương pháp hạch toán**. Nếu hệ thống tính chênh lệch theo valuation history hoặc dùng differential delta method, số journal kỳ này có thể **không bằng** delta tổng so với gốc như ví dụ. Khi đó giải thích bằng **opening valuation balance + current movement + reversal**.

Đối với accrual có reversal:

\[
\text{Accrual outstanding}
=\text{Accrual posted}
-\text{Related reversal / adjustment}.
\]

Đây là **logic kiểm soát**, không thay thế định nghĩa bút toán trong phương án kế toán. Nếu reversal có thêm true-up hoặc nhiều kỳ phân bổ, cần đối chiếu theo **reference và tài khoản**, không chỉ lấy tổng debit trừ credit ở một line chưa rõ phân loại.

## 13. Các loại lỗi thường gặp và hướng xử lý

### 13.1. Ma trận xử lý sự cố

| Hiện tượng | Nguyên nhân có thể | Kiểm chứng quyết định | Hướng xử lý |
|---|---|---|---|
| **Không tìm thấy tỷ giá** | Chưa duy trì rate/date/type, sai quotation hoặc conversion factor | Rate được chọn trong log, cặp tiền, ngày và config | Master/treasury owner xác nhận tỷ giá rồi cập nhật theo quy trình |
| **Valuation không chọn invoice** | Cleared trước valuation date, filter sai, tài khoản/ledger ngoài scope | Clearing date, open-item status tại 31/12, selection criteria | Sửa scope hoặc kết luận hợp lệ nếu item không thuộc tập |
| **Đánh giá nhầm invoice đã thanh toán** | Snapshot sai ngày, clearing chưa post, selection hoặc report sai | Payment/clearing document, posting/clearing date | Hoàn thiện clearing hoặc sửa selection rồi rerun theo quyền |
| **Lãi/lỗ bị đảo dấu** | Nhầm asset/liability, debit/credit, direct/indirect quotation | Open item amount, rate, account nature, simulation calculation | Sửa nguyên nhân cấu hình/đầu vào, simulation lại |
| **Thiếu tài khoản valuation adjustment** | Account determination customizing thiếu hoặc sai | Rule key, valuation method/area, account mapping | Functional FI sửa cấu hình theo change control |
| **Số journal khác kiểm soát thủ công** | Delta valuation, history/reversal, parallel ledger, partial clear, rounding | Valuation result per item + prior run/reversal | Tái lập phép tính cùng phương pháp, không post bù vội |
| **Đã chạy nhưng GL không đổi** | Test mode, job chưa post, report lọc nhầm ledger/kỳ, posting error | Run status, actual journal document, log, posting date | Hoàn tất job/khắc phục lỗi, đọc đúng reporting view |
| **Chạy lặp ra kết quả bất thường** | Same scope rerun, phương pháp tính khác kỳ vọng, item thay đổi | Run IDs, source snapshot, reversal, delta method | Điều tra trước khi đảo hoặc chạy lại; kiểm soát duplicate |
| **Accrual bị ghi hai lần** | Hai đề nghị cùng reference hoặc accrual chưa đảo khi invoice đến | Adjustment register, reversal, invoice history | Reverse/true-up đúng chứng từ và đối chiếu expense |
| **Manual journal cân bằng nhưng sai CO** | Thiếu/sai cost center/profit center hoặc account assignment | Journal line items, validation/substitution và cost report | Sửa/reverse đúng nghiệp vụ, retest phân bổ CO |
| **Kỳ đã đóng** | Posting date sai hoặc kỳ đóng theo lịch được duyệt | Company code, fiscal calendar, posting period, FI approval | Chọn kỳ đúng theo chính sách hoặc xin phê duyệt riêng, không tự mở kỳ |
| **Subledger và GL không khớp** | Journal trực tiếp vào reconciliation account, thiếu source posting, filter sai | AP/AR aging, GL journal, account master, document flow | Khôi phục logic subledger, reverse/correct journal sai theo quyền |
| **Bank và GL khác nhau** | Bank statement/chứng từ chưa post, sai currency rate hoặc cutoff | Bank reconciliation, bank G/L, statement date, valuation log | Hoàn thiện reconciliation rồi định giá nếu phù hợp |

**Không kết luận lỗi hệ thống chỉ vì số dư thay đổi sau khóa sổ.** Hãy xác định xem đó là **bút toán valuation hợp lệ, reversal đầu tháng, realized difference khi clearing, manual adjustment, posting muộn hay lỗi lặp**.

### 13.2. Phân loại nguyên nhân phục vụ Functional

- **CONFIG:** Thiếu/mis-map valuation area, accounting principle, exchange rate type, gain/loss account, B/S adjustment account, document/reversal settings hoặc ledger configuration.
- **MASTER_DATA:** G/L chưa đúng phân loại, BP master thiếu dữ liệu, currency/valuation setting ở tài khoản không hợp lệ, tỷ giá chưa được duy trì theo quy trình chủ dữ liệu.
- **TRANSACTION:** Hóa đơn hoặc payment chưa post, wrong posting date, item clearing/reversal sai, journal bị parked chứ chưa post, selecting sai scope, chạy FCV hai lần, accrual thiếu reversal.
- **TECHNICAL/AUTHORIZATION:** Job lỗi, message/queue timeout, user không đủ quyền, lỗi enhancement hoặc reporting lag; tách riêng nếu chưa có bằng chứng nghiệp vụ.

Nhóm nguyên nhân là **kết luận dựa trên bằng chứng**, không phải nhãn có thể xác định chỉ từ text “foreign currency valuation unsuccessful”. Lưu exact message, run log, account key, scope và trạng thái posting.

## 14. Checklist nghiệm thu và mẫu hồ sơ khóa sổ

### 14.1. Tiêu chí nghiệm thu FCV

Một valuation run được coi đạt yêu cầu khi:

1. **Đúng scope:** company code, valuation date, period, ledger, valuation area/method, rate type và account ranges được xác nhận.
2. **Đúng cơ sở:** source open items/GL balances đã được đối chiếu; clearing status và cut-off đúng; rate và quotation đã được phê duyệt.
3. **Đúng tính toán:** ít nhất các mẫu trọng yếu được kiểm tra độc lập; tổng gain/loss và account adjustments hợp lý, giải thích được delta/prior valuation.
4. **Đúng chứng từ:** simulation được phê duyệt; update run tạo journal có thể truy vết, debit = credit, posting period/currency/ledger đúng; không có lỗi run chưa xử lý.
5. **Đúng reversal:** có hoặc không có reversal theo method; nếu có, reference, date, amount và ledger chính xác.
6. **Đúng báo cáo:** AP/AR và G/L reconcile trên cơ sở trình bày thống nhất; bank balances và FI/CO không có sai khác chưa giải thích.
7. **Đúng quản trị:** người lập/duyệt/post rõ ràng, run logs và hồ sơ lưu, có giải thích các exceptions còn mở.

### 14.2. Tiêu chí nghiệm thu journal adjustment

Một adjusting journal đạt yêu cầu khi có **nguyên nhân được phê duyệt**, **supporting document và phép tính**, đúng **company code/ledger/period/G/L/currency/account assignment**, tổng **Nợ = Có**, status **posted**, có **reversal/true-up plan nếu cần**, và **đã đối chiếu với chứng từ nguồn cùng báo cáo cuối kỳ**. Không đánh giá thành công chỉ bằng việc bút toán cân bằng về mặt số học.

### 14.3. Mẫu bảng theo dõi close và exception

| Trường | Ví dụ theo ca AP USD ở mục 6 |
|---|---|
| Close task ID | FCV-C001-202612-01 |
| Company / ledger / period | C001 / 0L / 2026-12 |
| Valuation date | 31/12/2026 |
| Valuation area / method | Theo configuration được phê duyệt (ghi mã thực tế) |
| Exchange rate type / quote | Theo FI policy; 1 USD = 25.500 VND |
| Source reference | INV-USD-01 / AP USD 10.000 còn mở |
| Carrying amount | 250.000.000 VND |
| Closing equivalent | 255.000.000 VND |
| Delta | Lỗ chưa thực hiện 5.000.000 VND |
| Test/simulation ID | Ghi ID từ hệ thống thực tế |
| Actual posting | Journal FI Nợ loss/Có AP adjustment 5.000.000 VND |
| Reversal expected | 01/01/2027 nếu phương pháp quy định |
| Owner / checker / approver | Kế toán công nợ, FI closing owner, người duyệt |
| Supporting evidence | Invoice, rate, valuation run, GL lines, approval |
| Exception | Không có; hoặc mã lỗi, owner, thời hạn xử lý |
| Retest/reconciliation | Xác minh AP gốc + adjustment = 255 triệu VND theo scope |
| Close status | Completed khi đủ dấu vết, không còn sai khác chưa phê duyệt |

Mã ID ở bảng là **định danh ví dụ**, không phải số journal SAP thực tế. Trong hồ sơ chính thức phải thay bằng giá trị được trích từ hệ thống và có thể kiểm tra lại.

### 14.4. Kiểm tra tối thiểu sau khi mở kỳ mới

Với bút toán có reversal, ngoài việc khóa kỳ cũ, kiểm tra **ngày 01 của kỳ mới**: reversal có được tạo/chạy thành công chưa, có bị lỗi vì kỳ đóng không, tài khoản điều chỉnh có trở lại số dư dự kiến, các invoice mới có xử lý accrual cũ đúng, valuation kỳ mới có lấy đúng dữ liệu hay không. Nếu reversal chạy muộn, lưu nguyên nhân và ảnh hưởng báo cáo kỳ mới.

## 15. Bài thực hành tự kiểm tra

Các ca là **tình huống độc lập**, không cộng số liệu giữa các ca. Mỗi bài yêu cầu người học nêu **đối tượng, phép tính, hướng Nợ/Có, chứng cứ và điều kiện nghiệm thu**; đáp án sau đề.

### Ca A — AP USD tăng giá cuối kỳ

Một invoice AP còn mở **USD 6.000**, giá trị ghi nhận ban đầu ở **24.800 VND/USD**. Valuation date được phê duyệt với **25.100 VND/USD**. Không có thanh toán/đảo nào trước valuation date. Hãy tính nghĩa vụ ban đầu, cuối kỳ, gain/loss và bút toán minh họa nếu công ty dùng AP adjustment account.

### Ca B — AR USD giảm giá cuối kỳ

Khoản AR chưa clearing **USD 4.000**, carrying amount **102.000.000 VND**. Tỷ giá cuối kỳ **25.000 VND/USD**. Hãy xác định chênh lệch và chiều tác động lên P&L nếu method được duyệt yêu cầu ghi nhận toàn bộ delta so với carrying amount.

### Ca C — Hóa đơn được clearing trước ngày đánh giá

Invoice AR **USD 2.500** được thanh toán và clearing **28/12/2026**, valuation date **31/12/2026**. Một báo cáo hiện tại vẫn liệt kê invoice do chọn sai điều kiện clearing. Có nên chạy FCV cho open item này tại 31/12 không? Cần kiểm tra nguồn nào?

### Ca D — Accrual và hóa đơn tháng sau

Accrual chi phí thuê thiết bị tháng 12 được phê duyệt **18.000.000 VND**, reverse đầu tháng 01. Hóa đơn tháng 01 thực tế **18.600.000 VND** chưa thuế và được post AP theo quy trình. Hãy tính tác động P&L tháng 12, tháng 01 và cộng hai kỳ; giải thích cách tránh trùng.

### Ca E — Điều chỉnh phân loại tài khoản

FI owner phê duyệt chuyển **45.000.000 VND** từ tài khoản nợ dài hạn sang nợ ngắn hạn theo bằng chứng đến hạn. Không có thuế, chênh lệch tiền tệ hay đối tượng subledger đòi xử lý riêng. Nêu bút toán, ảnh hưởng tổng nợ và P&L.

### Ca F — FCV không khớp bảng tính

Kiểm soát viên lấy **toàn bộ AP open items tại ngày chạy 10/01/2027** để tính valuation **31/12/2026**, thấy delta ít hơn SAP 2.000.000 VND. Trong số đó có một invoice clearing **05/01/2027** nhưng còn mở ngày **31/12/2026**. Hãy giải thích nguyên nhân khả dĩ và cách dựng lại tập dữ liệu chuẩn.

### Ca G — Chạy lại valuation cùng phạm vi

Một run FCV cuối kỳ đã post **loss 5.000.000 VND** và tạo reversal plan. Sau đó nhân viên chạy lại cùng selection criteria vì không nhìn thấy bút toán ở báo cáo. Có thể tự kết luận phải post thêm 5 triệu không? Liệt kê ba kiểm tra ưu tiên.

### Ca H — Manual journal sửa lệch AP

GL account AP control hiển thị nhiều hơn báo cáo subledger **30.000.000 VND**. Có một journal manual Nợ chi phí/Có tài khoản liên quan AP đã post mà không có vendor subledger item. Nhân viên đề xuất ghi một journal bù để tổng bằng nhau. Hãy chỉ ra vấn đề và quy trình điều tra đúng.

## 16. Đáp án tự đối chiếu

**A — AP/USD:** Ban đầu \(6.000\times24.800=\mathbf{148.800.000}\) VND; cuối kỳ \(6.000\times25.100=\mathbf{150.600.000}\) VND. Nghĩa vụ tăng **1.800.000 VND**, là **lỗ tỷ giá chưa thực hiện**. Nếu dùng adjustment account minh họa: **Nợ lỗ tỷ giá 1.800.000 / Có AP valuation adjustment 1.800.000**; kiểm tra run/ledger/rate và item còn mở, không sửa invoice gốc.

**B — AR/USD:** Giá trị cuối kỳ \(4.000\times25.000=\mathbf{100.000.000}\) VND. So với carrying 102.000.000 VND, delta **−2.000.000 VND**; tài sản tiền tệ giảm, ghi **lỗ chưa thực hiện 2.000.000 VND**. Với AR adjustment account: **Nợ lỗ tỷ giá / Có AR adjustment 2.000.000** theo cấu hình giả định.

**C — Clearing trước valuation date:** Không chọn invoice đã **cleared ngày 28/12** cho open-item valuation ngày 31/12 nếu phương pháp chỉ đánh giá open item. Tra clearing document, posting/clearing date, report filter và valuation run selection. Chênh lệch tỷ giá khi clearing có thể đã được ghi là **realized difference**.

**D — Accrual:** Tháng 12 nhận chi phí **18.000.000 VND**. Tháng 01: đảo **−18.000.000** và invoice **+18.600.000**, nên chi phí ròng **+600.000 VND**. Hai kỳ tổng **18.600.000 VND**. Cần reversal link đúng và không ghi khoản 18,6 triệu như một accrual mới chưa có invoice.

**E — Reclassification:** Nếu tài khoản nợ dài hạn đang có dư Có, bút toán minh họa **Nợ nợ dài hạn 45.000.000 / Có nợ ngắn hạn 45.000.000**. Tổng nợ **không đổi**, P&L **không đổi**; cơ cấu ngắn/dài hạn thay đổi. Kiểm tra việc phân loại có phải xử lý theo loan/subledger hoặc ledger-specific reporting không trước khi post.

**F — Sai tập item:** Invoice clearing **05/01** vẫn là open item tại **31/12**; dùng danh sách chỉ “đang mở ở 10/01” sẽ **loại nhầm** nó. Dựng tập **as-of 31/12**, bao gồm item phát sinh trước cut-off và chưa clearing tại date đó, cùng rate, amount, partial clearing, valuation area và ledger, rồi so log theo từng item. Số 2 triệu chỉ là chênh lệch được nêu, **chưa đủ** khẳng định toàn bộ nguyên nhân.

**G — Không tự post thêm:** Kiểm tra **(1) valuation run ID, trạng thái update/test và posting log; (2) journal FI theo đúng ledger/period/company/reference; (3) reversal/valuation method và báo cáo có lọc sai ngày hoặc ledger không**. Nếu đã post, một lần chạy mới có thể tạo delta, bù trừ hoặc lỗi tùy thiết kế; cần đánh giá trước khi rerun.

**H — Không post journal bù mù:** Journal trực tiếp vào tài khoản liên quan AP mà không tạo item vendor đúng có thể làm **subledger–GL không khớp**. Truy journal nguồn, G/L reconciliation account setup, tham chiếu vendor, trạng thái và số dư theo company/currency/kỳ; xác minh nguyên nhân, rồi reverse/correct theo quy trình được phê duyệt. Chỉ sử dụng subledger transaction khi cần tạo/sửa nghĩa vụ nhà cung cấp thật và kiểm tra kết quả đối chiếu.

## 17. Nguồn tham khảo và thuật ngữ

Khi triển khai phải đối chiếu **SAP Help Portal và tài liệu chính sách của hệ thống đúng release**:

- **SAP S/4HANA Financial Accounting – Foreign Currency Valuation:** phương pháp định giá, valuation area, exchange rate type, đánh giá open items và balance accounts, kết quả posting và reversal.
- **SAP S/4HANA General Ledger Accounting – Journal Entry Processing:** tạo, kiểm tra, phê duyệt, post, reverse, các loại journal adjustment.
- **SAP S/4HANA Accounts Payable / Accounts Receivable:** open items, partial payments, clearing, realized exchange rate differences và reconciliation account.
- **SAP S/4HANA Parallel Accounting / Ledger Management:** accounting principles, ledger groups và các currency type, valuation difference theo ledger.
- **SAP S/4HANA Closing Operations:** lịch closing, posting period, job monitoring, logs, controls và period-end reconciliation.
- **SAP S/4HANA Universal Journal / Financial Reporting:** line item evidence, G/L balances, currency, ledger và đối chiếu với MM/SD/CO.

**Thuật ngữ:** **FCV** = Foreign Currency Valuation (đánh giá ngoại tệ); **FX** = Foreign Exchange (ngoại hối/tỷ giá); **AR** = Accounts Receivable (phải thu); **AP** = Accounts Payable (phải trả); **GL/G/L** = General Ledger (sổ cái); **open item** = khoản mục chưa tất toán; **clearing** = đối trừ/tất toán; **valuation area** = phạm vi dùng phương pháp đánh giá; **ledger** = sổ kế toán; **reversal** = bút toán đảo; **accrual** = chi phí/doanh thu phải ghi nhận theo kỳ dù chứng từ cuối cùng chưa có; **true-up** = điều chỉnh theo số thực tế.

**Nguyên tắc quyết định:** Đánh giá ngoại tệ hoặc journal adjustment chỉ hoàn tất về mặt nghiệp vụ khi **đúng phạm vi, tỷ giá/chính sách, chứng từ và kỳ**, có **phê duyệt và log**, bút toán **Nợ/Có cân bằng**, đối chiếu **FI-GL với AP/AR/MM/SD/CO** phù hợp, **reversal hoặc true-up được theo dõi** và **mọi chênh lệch còn mở đều có chủ sở hữu**. Số dư cuối kỳ “khớp” nhờ một journal không có bằng chứng không thể thay thế quy trình close được duyệt.
