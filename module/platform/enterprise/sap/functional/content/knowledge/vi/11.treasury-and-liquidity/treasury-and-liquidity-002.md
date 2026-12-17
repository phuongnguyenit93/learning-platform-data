# Xác định dữ liệu tài khoản ngân hàng, công ty và tiền tệ phục vụ báo cáo tiền

## 1. Mục tiêu và phạm vi

Báo cáo tiền chỉ đáng tin khi biết số tiền thuộc đơn vị nào, nằm ở tài khoản nào, lấy từ nguồn nào và được đo bằng đồng tiền nào. Một tổng lớn nhưng trộn số dư, dòng tiền dự kiến và các giá trị quy đổi có thể dẫn tới hiểu sai khả năng thanh khoản.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào xác định và kiểm chứng dữ liệu nền cho báo cáo tiền trong SAP Cash and Liquidity Management. Nội dung nối dữ liệu tổ chức, bank account master, house bank connectivity, G/L, nguồn số dư/dòng tiền và lựa chọn tiền tệ.

Sau bài học, người học cần:

- Phân biệt company, company code, chủ tài khoản và nhóm báo cáo ngân quỹ.
- Lập danh mục tài khoản thực có đầy đủ định danh, currency, trạng thái, connectivity và phạm vi sử dụng.
- Tách account currency, transaction currency, company code currency và display currency.
- Xác định đúng nguồn số dư, ngày chốt, mức độ chắc chắn và loại báo cáo.
- Tổng hợp nhiều công ty/tiền tệ theo quy tắc rõ, không cộng trực tiếp các đơn vị khác nhau.
- Phát hiện thiếu tài khoản, mapping sai, dữ liệu trùng, tỷ giá thiếu hoặc lựa chọn báo cáo không tương thích.

Bài dùng các khái niệm S/4HANA Cash Management. Khả năng của Basic/Advanced Cash Management, One Exposure, ứng dụng và profile có thể khác theo phiên bản và phạm vi kích hoạt. Các tên trường được dùng để giải thích chức năng; không coi đây là bộ cấu hình có thể nhập nguyên vào mọi hệ thống.

Mọi company code, account ID, số dư và tỷ giá trong ca học là giả định độc lập. Tỷ giá dùng để thực hành số học, không phải tỷ giá thị trường. Không có thông tin tài khoản ngân hàng thật hoặc yêu cầu thực hiện chuyển tiền.

## 2. Bắt đầu từ câu hỏi báo cáo

### 2.1. “Báo cáo tiền” có thể chỉ nhiều đối tượng khác nhau

| Câu hỏi nghiệp vụ | Dữ liệu trọng tâm | Không được mặc định đồng nghĩa |
|---|---|---|
| Ngân hàng báo đang có bao nhiêu? | Balance từ ngân hàng, loại balance và ngày/giờ | G/L balance hoặc forecast |
| Sổ kế toán đang phản ánh bao nhiêu? | G/L theo company code, ledger/currency và kỳ | Available balance tại ngân hàng |
| Hôm nay/dự kiến vài ngày tới ra sao? | Opening balance, actual/forecast flows, thời điểm và certainty | Chỉ số dư statement cuối ngày trước |
| Tổng quy đổi toàn nhóm là bao nhiêu? | Phạm vi account/company và quy tắc conversion | Tiền đã được gom thật vào một tài khoản |
| Phần nào được xem là có thể sử dụng theo chính sách? | Balance cùng restriction, available data và phạm vi được định nghĩa | Tổng mọi account active |
| Tiền vào/ra trong kỳ là bao nhiêu? | Delta flows theo thời gian | Số dư đầu hoặc số dư cuối |

Trước khi lấy dữ liệu, viết một mô tả rõ: “Tổng số dư ngân hàng cuối ngày D của các tài khoản thuộc V910 và S920, tách theo account currency, sau đó quy đổi VND bằng tỷ giá giả định đã chốt.” Mô tả này khác “forecast closing balance ngày D+1 gồm các khoản dự kiến”.

### 2.2. Chốt năm điều kiện tối thiểu

Một yêu cầu báo cáo cần nêu:

1. Phạm vi đơn vị và chủ sở hữu.
2. Tập tài khoản được bao gồm hoặc loại trừ.
3. Loại measure và nguồn dữ liệu.
4. Ngày/giờ chốt hoặc horizon.
5. Currency, conversion và đơn vị hiển thị.

Nếu thiếu một điều kiện, phải làm rõ bằng dữ liệu đã có hoặc ghi giả định. Không tự chọn “tất cả active accounts” rồi gọi đó là tiền khả dụng của toàn nhóm.

## 3. Company, company code và chủ sở hữu tiền

### 3.1. Company code là khóa quan trọng của dữ liệu FI

Company code xác định đơn vị hạch toán trong FI. Bank account và house bank account phải được đặt trong đúng phạm vi để giao dịch, số dư và cash flows được gắn đúng đơn vị.

SAP phân biệt company với company code: company có thể bao gồm một hoặc nhiều company code. Không suy một quan hệ một-một cố định chỉ từ cách gọi “công ty”; xem [Company](https://help.sap.com/docs/SAP_ERP/6a49d1604ffc4b908f9f78fba3824187/4446d953189a424de10000000a174cb4.html?locale=en-US).

Báo cáo ngân quỹ nhóm có thể gom nhiều company code theo một hierarchy quản trị. Hierarchy này không tự thay quyền sở hữu tài khoản hoặc biến tiền của các đơn vị thành một số tiền tự do chuyển qua lại.

### 3.2. Những trường tổ chức cần giữ

| Dữ liệu | Mục đích |
|---|---|
| Source system | Phân biệt mã trùng giữa các hệ thống |
| Company code | Định vị dữ liệu hạch toán và nguồn cash flow |
| Company/legal owner theo mapping đã xác nhận | Nhận diện chủ sở hữu hoặc nhóm pháp nhân cần báo cáo |
| Company code country/region | Phân tích theo đơn vị hạch toán |
| Company code currency | Hiểu giá trị nội tệ và vai trò tiền tệ |
| Nhóm báo cáo/hierarchy | Chọn phạm vi ngân quỹ, không thay company code |
| Account holder | Đối chiếu tài khoản ngân hàng thuộc chủ nào |
| Đơn vị quản lý tài khoản | Owner vận hành và dữ liệu chịu trách nhiệm |

Không gọi company code currency là currency của mọi tài khoản trong company code. V910 có đồng tiền công ty là VND vẫn có thể quản lý tài khoản USD nếu thiết kế và nghiệp vụ phù hợp.

### 3.3. Company country và bank country khác nhau

Một công ty ở quốc gia A có thể có tài khoản tại ngân hàng ở quốc gia B. Tài khoản đó có thể dùng đồng tiền C.

Ba chiều này cần được lưu riêng:

~~~text
Company code country ≠ mặc định bank country
Bank country ≠ mặc định bank account currency
Company code currency ≠ mặc định account currency
~~~

Vì vậy filter “Bank Country = SG” có thể chọn cả tài khoản của V910 lẫn S920 trong ca học. Nó không tự có nghĩa chỉ chọn tiền thuộc công ty Singapore.

### 3.4. Cùng mã nội bộ ở hai company code chưa phải cùng account

V910/HBSG/USD01 và S920/HBSG/USD01 là hai khóa phạm vi khác nhau. Chúng có thể đại diện hai tài khoản thực khác nhau cùng ngân hàng và cùng currency.

Không deduplicate chỉ theo house bank/account ID. Ngược lại, nếu cùng tài khoản thực bị tạo hai hồ sơ trong cùng phạm vi, phải điều tra quan hệ và nguồn để tránh báo trùng; không đơn giản coi mọi ID khác nhau đều là tiền khác nhau.

## 4. Dữ liệu tài khoản ngân hàng cần cho báo cáo

### 4.1. Các tầng nhận diện

| Tầng | Nội dung |
|---|---|
| Bank master | Country/key, tên, BIC/routing khi cần |
| Tài khoản thực | Account number/IBAN khi áp dụng, holder, currency |
| Bank account record | Định danh hồ sơ/technical ID, status và thuộc tính quản lý |
| House bank account connectivity | Source/system category, company code, house bank, account ID |
| G/L assignment | Account main hoặc bank reconciliation account và các account liên quan |
| Report classification | Hierarchy, account type, pool, restriction và phạm vi sử dụng |

Không đưa bank key vào cột số tài khoản thực. Không dùng mô tả “USD account” thay cho currency code. Không lấy G/L account number làm bank account technical ID.

### 4.2. Full key và quan hệ chuẩn

Trong One Exposure, dữ liệu statement có thể được gắn bank account technical ID dựa trên company code, house bank và house bank account. Thiếu hoặc sai một chiều có thể làm cash flows không gắn đúng tài khoản; xem [End-of-Day Bank Statements in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/0bddfa562f4fff7de10000000a441470.html?locale=en-us).

SAP hiện khuyến nghị mỗi bank account chỉ có một connectivity loại Central System: House Bank Account trong cùng company code phù hợp, để đại diện duy nhất cho payment và reporting. Cần kiểm tra thiết kế thực tế và điều kiện phiên bản; xem [Defining House Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/74df02c3c2704efc889bcd0fde2b9558/579e2d551c03bc06e10000000a441470.html).

Không tạo thêm connectivity trùng chỉ để làm một account xuất hiện trong một filter khác. Trường hợp tích hợp remote hoặc ngoại lệ kiến trúc cần thiết kế được xác nhận, không dùng như lý do bỏ qua quan hệ duy nhất của tài khoản.

### 4.3. Danh mục tối thiểu cho mỗi account

| Nhóm | Trường cần có |
|---|---|
| Khóa | Source system, bank account ID/technical ID, số tài khoản được xác minh |
| Ownership | Company code, holder, company mapping |
| Ngân hàng | Bank country, bank key, bank name |
| Currency | Account currency |
| Kết nối | Connectivity category/system, house bank, account ID, G/L khi posting relevant |
| Vòng đời | Opening date, closing date, status và hiệu lực dữ liệu |
| Báo cáo | Account type, hierarchy/pool membership nếu dùng |
| Hạn chế | Restricted amount/mục đích hạn chế theo dữ liệu và chính sách đã chốt |
| Data owner | Bên duy trì và nguồn chứng minh |

Bank account master hỗ trợ các dữ liệu quản lý và connectivity; ứng dụng Manage Bank Accounts là nơi kiểm tra hồ sơ theo phạm vi triển khai. Tham khảo [Manage Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/fd6073c2b5db4e8fa19e4efce7629a96.html).

Không mặc định mọi thuộc tính hạn chế đều là một field chuẩn cùng tên. Có thể cần thuộc tính cấu hình, phân loại hoặc dữ liệu kiểm soát được quản lý theo thiết kế.

### 4.4. Account active không đủ để kết luận tiền sử dụng được

Status cho biết vòng đời hoặc trạng thái quản lý, không tự trả lời:

- Balance lấy ở ngày/giờ nào.
- Có khoản ký quỹ/hạn chế mục đích không.
- Có overdraft hoặc khoản giữ tại ngân hàng không.
- Chủ tài khoản có thuộc phạm vi được huy động của báo cáo không.
- Balance type là ledger, value date hay available.
- Dữ liệu đã được cập nhật từ nguồn đáng tin hay chưa.

Một account đang marked for closing vẫn có thể còn số dư hoặc giao dịch chờ cần báo cáo. Một account active có thể không có balance mới. Quy tắc lựa chọn cần được viết rõ thay vì suy từ status đơn lẻ.

### 4.5. G/L riêng và shared bank reconciliation account

Trong mô hình G/L riêng, bank account thường nối với main và các clearing account riêng theo thiết kế. Trong bank reconciliation account approach của S/4HANA, nhiều house bank account có thể dùng chung bộ G/L phù hợp.

Vì vậy, khi nguồn là G/L, không suy một G/L luôn là một tài khoản thực. Phải giữ account identity hoặc bridge mapping để phân tích đúng bank account; xem [Assigning G/L Accounts to House Bank Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/3247e8093a34431ab7423653835a1d8f.html?locale=en-US).

Số dư từng bank account và tổng G/L của cùng tiền là hai góc nhìn, không cộng cả hai vào tổng ngân quỹ.

## 5. Phân biệt các vai trò tiền tệ

### 5.1. Bốn vai trò thường gặp

| Vai trò | Câu hỏi nó trả lời |
|---|---|
| Bank account currency | Tài khoản được quản lý bằng đồng tiền nào? |
| Transaction/payment currency | Giao dịch gốc hoặc payment được diễn đạt bằng đồng tiền nào? |
| Company code/local currency | Sổ FI của company code ghi giá trị nội tệ nào? |
| Display/reporting currency | Báo cáo muốn trình bày tổng quy đổi bằng đồng tiền nào? |

Group currency hoặc currency role của ledger là chiều bổ sung có thể tồn tại, không tự đồng nghĩa display currency của báo cáo ngân quỹ.

Một flow có thể mang giá trị EUR ở giao dịch, giá trị USD ở tài khoản và giá trị VND trong báo cáo. Đây không phải ba dòng tiền độc lập.

### 5.2. Currency filter và currency conversion khác nhau

Chọn Currency = USD có thể là lọc các khoản USD hoặc chọn cách derive amount, tùy ứng dụng. Nó không tự có nghĩa mọi VND và SGD được quy đổi sang USD.

Cash Flow Analyzer cho phép chọn cơ sở transaction currency hoặc account currency trong user settings, đồng thời nhóm theo Currency → Company Code → Bank Account. Vì vậy cần đọc đúng ý nghĩa setting/filter trước tổng hợp; xem [Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html).

Với ứng dụng/profile có display currency và exchange rate type, cần xác nhận cả hai, ngày conversion và nguồn rate. Không lấy một currency selector có nghĩa filter để thay bước conversion còn thiếu.

### 5.3. Bộ dữ liệu tỷ giá

| Thuộc tính | Cần ghi rõ |
|---|---|
| From/to currency | Chiều quy đổi |
| Exchange rate type | Loại tỷ giá báo cáo chọn |
| Conversion date/time | Ngày hiệu lực hoặc ngày dùng để quy đổi |
| Rate và quotation | 1 đơn vị nguồn bằng bao nhiêu đích, trực tiếp/gián tiếp |
| Translation ratio | Có tỷ lệ như 100 đơn vị nguồn hay không |
| Rounding/scaling | Làm tròn ở account, subtotal hay final total; VND/triệu VND |
| Nguồn | Bảng tỷ giá/nguồn dữ liệu đã được xác nhận |

Trong các profile hỗ trợ currency conversion, display currency, exchange rate type và scaling factor là các tham số cần quản lý; xem [Define Cash Position Profiles](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/14818f57547d4dd8b32302379c2df348.html).

Không mặc định type M luôn là lựa chọn phù hợp chỉ vì ví dụ SAP dùng nó. Cần theo chính sách và báo cáo thực tế.

### 5.4. Giữ số nguyên tệ cùng số quy đổi

Báo cáo nên còn cách truy lại amount và currency gốc, để phân biệt thay đổi số dư thật với thay đổi tỷ giá. Một tổng VND tăng không tự chứng minh có tiền mới vào nếu USD balance không đổi nhưng rate tăng.

Không sửa số dư USD để làm số VND bằng G/L ở tỷ giá khác. Trước hết kiểm tra measurement basis và ngày tỷ giá.

## 6. Nguồn số dư và nguồn dòng tiền

### 6.1. Balance và flow là hai loại dữ liệu

| Loại | Ví dụ | Cách dùng |
|---|---|---|
| Balance | Số dư cuối ngày D của tài khoản | Điểm đầu/cuối tại một mốc |
| Actual flow | Ngân hàng đã ghi thu 100 trong ngày | Biến động đã thực hiện theo nguồn |
| Forecast flow | Dự kiến trả nhà cung cấp 80 ngày mai | Biến động dự kiến theo thời điểm và certainty |
| Memo record | Kế hoạch nhập tay có nguồn/lý do | Dữ liệu dự báo, không tự là giao dịch ngân hàng |
| Limit/headroom | Hạn mức hoặc phần còn được sử dụng | Khả năng tài trợ riêng, không phải tiền đã có |
| Adjustment/reconciling item | Khoản chênh có cơ sở giữa các nguồn | Cầu nối, không tự là balance mới |

Nếu closing balance D đã chứa thu thực tế 100 của ngày D, không cộng lại flow 100 đó vào cùng closing balance. Muốn dựng balance view phải xác định opening date và những flow chưa nằm trong opening.

Cash Flow Analyzer phân biệt balance view với delta view; balance view có quan hệ opening, inflow/outflow và closing, còn delta view chỉ xem biến động. Kịch bản SAP minh họa tại [Cash Flow Analyzer – Basic Cash Operations](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-cash-operations-bfb-cl/cash-flow-analyzer?locale=en-US).

### 6.2. Bank ledger balance không tự là G/L ledger balance

Trong ngữ cảnh bank account balance, “ledger balance” có thể là số dư closing do ngân hàng báo. Thuật ngữ này không tự đồng nghĩa số dư của ledger FI như 0L.

Cần phân biệt balance type như ledger, value date và available; đồng thời biết nguồn nhập/import và thời gian. SAP mô tả các loại và nguồn trong [Manage Bank Account Balances](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/c0efe436b251410e845329449db6e73e.html).

Không đổi tên một số bank ledger balance thành available balance để dùng cho quyết định chi. Nếu available data được hệ thống tạo theo phương pháp suy dẫn hoặc sao chép trong điều kiện nhất định, cần biết phương pháp đó trước khi diễn giải.

### 6.3. Statement balance, G/L và One Exposure

Đây là ba nguồn/cách nhìn có quan hệ nhưng không được cộng như ba lần tiền:

- Statement balance: ngân hàng báo theo tài khoản và balance type.
- G/L: giá trị đã hạch toán theo company code, ledger, currency và kỳ.
- One Exposure: dữ liệu cash flows từ các source application được kích hoạt, tích hợp và phân loại.

Cash Flow Analyzer dùng nguồn One Exposure; để xem balance theo bank statements cần chọn công cụ và phạm vi phù hợp như Short-Term Cash Positioning theo tài liệu phiên bản. Không mặc định mọi số cash position được lấy trực tiếp từ closing statement; xem [Cash Flow Analyzer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/cd6705281eef4230b81ef5a7b1ec54ee.html).

Tạo đúng master chưa bảo đảm nguồn đã có dữ liệu. Kiểm tra source application, transfer mode, thời gian load và phạm vi company code.

### 6.4. Dữ liệu statement có thể được chuyển theo chế độ khác nhau

Bank statements có thể được cấu hình chuyển balance, line items, cả hai hoặc không cập nhật Cash Management theo phạm vi và phiên bản. FI posting và việc chuyển sang báo cáo tiền cũng là các điều khiển cần xem riêng.

Một file đã import nhưng không xuất hiện ở báo cáo có thể do transfer mode hoặc phạm vi source, không nhất thiết do sai số tài khoản. SAP mô tả các chế độ trong [Define Bank Account Settings - Bank Statements](https://help.sap.com/docs/PRODUCT_ID/ac319d8fa4ea4624b40a58d23e3c4627/6d1891233a614b948ea6dcc8dc1d5562.html?locale=en-US&state=PRODUCTION&version=2023.latest). Cần đối chiếu lựa chọn thực tế của release, không dùng nguyên danh sách cũ cho mọi hệ thống mới.

### 6.5. Tính chắc chắn và nguồn của forecast

| Trường của flow | Mục đích |
|---|---|
| Source application/system | Biết dòng đến từ đâu |
| Source reference | Theo tới chứng từ/nghiệp vụ gốc |
| Company code | Đơn vị chịu nghĩa vụ hoặc nhận tiền |
| Bank account/planning group | Đích dự kiến hoặc nhóm chưa phân bổ |
| Amount/currency | Giá trị và đơn vị thực của dòng |
| Transaction/value/planning date | Thời điểm dùng trong báo cáo |
| Certainty/planning level | Phân biệt actual, khoản đang chuyển, receivable/payable hoặc kế hoạch khác |
| Lifecycle/reconciliation/release status | Tránh giữ những đại diện đã được thay thế hoặc chưa được chọn |
| Liquidity classification nếu dùng | Nhóm mục đích thu/chi |

Không gọi tất cả dòng trong One Exposure là tiền thực có. SAP phân biệt các certainty như actual, self-initiated cash in transit, receivable và payable trong [Integration of Accounting Documents](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/87d0fa56cf3a495ce10000000a4450e5.html).

Memo records cũng có source và certainty riêng, không tự là journal hoặc statement; xem [Manually Created Memo Records](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/095440df66294129bf044b8016039bec.html).

### 6.6. Flow chưa có bank account không tự bằng 0

Một khoản dự kiến đã biết company code, currency và ngày nhưng chưa chọn ngân hàng có thể vẫn là nghĩa vụ thu/chi đáng theo dõi. Giữ nhóm chưa phân bổ theo cách ứng dụng và thiết kế hỗ trợ; không gán đoán vào một account chỉ để hết ô trống.

Ví dụ forecast phải trả 50 triệu của V910 chưa có bank assignment không thuộc một báo cáo giới hạn riêng BA-V1 cho tới khi có phân bổ phù hợp. Nhưng nó có thể cần có trong báo cáo forecast toàn company code theo phạm vi đã chốt.

Các nguồn như TRM có logic bank account/planning group và điều kiện source activation riêng; xem [Treasury and Risk Management in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e5ec5859d8e54df98492d80564a734c0/eb383c57e236d820e10000000a44147b.html).

## 7. Ca thực hành: hai company code, năm tài khoản và ba currency

### 7.1. Yêu cầu báo cáo

Tình huống giả định có nhóm quản trị ngân quỹ TREAS_G, gồm V910 và S920. Đây là nhóm báo cáo của ca, không tự là một company code hoặc một tài khoản ngân hàng.

Cần lập ba kết quả riêng:

| Mã kết quả | Nội dung |
|---|---|
| R1 | Tổng bank balance cuối ngày D, giữ nguyên tệ và quy đổi VND |
| R2 | Chỉ tiêu quản trị lấy R1 trừ phần balance bị hạn chế theo dữ kiện |
| R3 | Forecast closing ngày D+1 từ opening R1 và những flow dự kiến được chọn |

R2 được đặt tên rõ là chỉ tiêu loại phần hạn chế, không gọi là available balance do ngân hàng xác nhận. Bài chưa có đủ dữ kiện available balance, nghĩa vụ khác hoặc điều kiện chuyển tiền để kết luận số tiền lập tức dùng chi.

### 7.2. Dữ liệu tổ chức

| Company code | Company mapping giả định | Country của company code | Company code currency |
|---|---|---|---|
| V910 | CMPVN1 | VN | VND |
| S920 | CMPSG1 | SG | SGD |

Cả hai thuộc phạm vi TREAS_G. Báo cáo phải giữ ownership theo company code, kể cả sau khi đã quy đổi về VND.

### 7.3. Danh mục tài khoản

Các ID BA/AC bên dưới là nhãn hồ sơ học tập, không mô tả định dạng technical ID bắt buộc của SAP.

| Bank account | Nhãn ID hồ sơ | Company code | House bank/account ID | Bank country | Account currency | Tình trạng trong ca |
|---|---|---|---|---|---|---|
| BA-V1 | AC01 | V910 | HBVN/VND01 | VN | VND | Active, không có hạn chế được nêu |
| BA-V2 | AC02 | V910 | HBSG/USD01 | SG | USD | Active, tài khoản của V910 tại bank ở SG |
| BA-V3 | AC03 | V910 | HBVN/VND02 | VN | VND | Active, toàn bộ balance bị hạn chế theo chính sách ca |
| BA-S1 | AC04 | S920 | HBSG/SGD01 | SG | SGD | Active, không có hạn chế được nêu |
| BA-S2 | AC05 | S920 | HBSG/USD01 | SG | USD | Active, đang có balance âm |

Mỗi account là một tài khoản thực riêng đã xác minh; không có cash pool simulation hoặc record duplicate trong ca. Số tài khoản thật, bank key và BIC không được trình bày.

V910/HBSG/USD01 khác S920/HBSG/USD01. Chỉ dùng hai field HBSG/USD01 để deduplicate sẽ làm mất một tài khoản hợp lệ.

### 7.4. Nguồn balance và thời điểm

R1 dùng bank ledger/closing balance cuối ngày D của từng account, cùng mốc báo cáo đã thống nhất. Các số được giả định đã kiểm chứng đúng tài khoản, currency và nguồn; không có balance ngày cũ bị trộn vào.

| Account | Balance nguyên tệ ngày D | Currency |
|---|---:|---|
| BA-V1 | 1.200.000.000 | VND |
| BA-V2 | 20.000 | USD |
| BA-V3 | 300.000.000 | VND |
| BA-S1 | 50.000 | SGD |
| BA-S2 | -5.000 | USD |

Dấu âm của BA-S2 là số dư âm được đưa vào chỉ tiêu net quản trị của ca. Không tự biến nó thành số dương hoặc bỏ khỏi báo cáo vì “tiền phải dương”. Việc phân loại tài sản/nợ trên báo cáo tài chính là bài toán riêng, không được suy từ phép net quản trị này.

### 7.5. Tổng theo nguyên tệ

| Currency | Tính toán | Subtotal |
|---|---|---:|
| VND | 1.200.000.000 + 300.000.000 | 1.500.000.000 VND |
| USD | 20.000 - 5.000 | 15.000 USD |
| SGD | 50.000 | 50.000 SGD |

Không cộng 1.500.000.000 + 15.000 + 50.000 rồi gắn nhãn VND. Ba subtotal có ba đơn vị khác nhau.

Nếu cần phân tích gross, USD có phần dương 20.000 và phần âm 5.000; net 15.000 không thay bằng chứng riêng từng account.

### 7.6. Giả định conversion cho bài

| From currency | To currency | Rate giả định |
|---|---|---:|
| VND | VND | 1 |
| USD | VND | 25.000 VND cho 1 USD |
| SGD | VND | 18.000 VND cho 1 SGD |

Dùng cùng bộ rate cho R1/R2 và forecast minh họa để tách ảnh hưởng flow khỏi FX. Đơn vị hiển thị kết quả quy đổi là **triệu VND**. Không có tỷ lệ 100 đơn vị nguồn hoặc cách quote gián tiếp trong ca.

### 7.7. R1 theo account và company code

| Account | Balance nguyên tệ | Quy đổi, triệu VND |
|---|---:|---:|
| BA-V1 | 1.200.000.000 VND | 1.200 |
| BA-V2 | 20.000 USD | 500 |
| BA-V3 | 300.000.000 VND | 300 |
| BA-S1 | 50.000 SGD | 900 |
| BA-S2 | -5.000 USD | -125 |
| Tổng R1 | Không cộng trực tiếp nguyên tệ | 2.775 |

Theo company code:

~~~text
V910 = 1.200 + 500 + 300 = 2.000 triệu VND
S920 = 900 - 125 = 775 triệu VND
TREAS_G = 2.000 + 775 = 2.775 triệu VND
~~~

Hai cách cộng phải gặp nhau:

~~~text
Theo currency: 1.500 + (15.000 × 25.000 / 1.000.000)
                    + (50.000 × 18.000 / 1.000.000)
             = 1.500 + 375 + 900
             = 2.775 triệu VND
~~~

Bảng theo account giữ đúng ownership. Một tổng display VND không chuyển USD/SGD thành VND thật tại ngân hàng.

### 7.8. Gross dương, số âm và R2 loại phần hạn chế

Tổng các account dương sau conversion:

~~~text
1.200 + 500 + 300 + 900 = 2.900 triệu VND
~~~

Phần âm là -125; net R1 = 2.900 - 125 = 2.775.

BA-V3 hạn chế toàn bộ 300 triệu theo dữ kiện:

~~~text
R2 = R1 - Phần hạn chế
   = 2.775 - 300
   = 2.475 triệu VND
~~~

Không trừ BA-V3 hai lần bằng cách vừa loại account khỏi R1 vừa trừ tiếp restricted amount 300. Phải chốt công thức R2 xuất phát từ R1 nào.

R2 vẫn là chỉ tiêu quy đổi theo định nghĩa ca. Nó không cộng hạn mức tín dụng chưa sử dụng vào cash, không chứng minh tiền có thể chuyển giữa hai company code ngay và không thay balance type available của ngân hàng.

### 7.9. Kiểm tra filter bằng kết quả kỳ vọng

| Filter | Account kỳ vọng |
|---|---|
| Company code V910 | BA-V1, BA-V2, BA-V3 |
| Company code S920 | BA-S1, BA-S2 |
| Bank country SG | BA-V2, BA-S1, BA-S2 |
| Account currency USD | BA-V2, BA-S2 |
| Active | Cả năm account trong ca |
| Chính sách loại hạn chế | R2 loại phần balance BA-V3 theo công thức đã chọn |

Filter Bank Country SG không thể dùng thay Company Code S920. Filter Active không loại được restricted balance của ca.

Kiểm tra số lượng account unique và các amount sau filter trước khi tin tổng. Kết quả “2.775” không đủ nếu thiếu một account và có account khác bị lặp cùng số tiền bù lại.

## 8. Thêm flow cho forecast ngày D+1

### 8.1. Bộ flow được chọn

Các flow dưới đây chưa nằm trong balance D và được giả định là những đại diện đúng, không trùng của nghiệp vụ. Không có source khác cho cùng một khoản được cộng thêm.

| Flow | Account | Amount | Currency | Nội dung |
|---|---|---:|---|---|
| F01 | BA-V1 | -200.000.000 | VND | Dự kiến trả lương |
| F02 | BA-V1 | +100.000.000 | VND | Dự kiến thu khách hàng |
| F03 | BA-V2 | -8.000 | USD | Dự kiến trả nhà cung cấp |
| F04 | BA-S1 | +5.000 | SGD | Dự kiến thu khách hàng |
| F05 | BA-V2 | -2.000 | USD | Chuyển nội bộ trong phạm vi TREAS_G |
| F06 | BA-S2 | +2.000 | USD | Đối ứng nhận nội bộ của F05 |

F05/F06 được giả định có cùng value date và đều nằm trong scope của báo cáo. Đây là dữ liệu forecast của ca, không phải chỉ thị thực hiện intercompany transfer.

### 8.2. Tính forecast theo account

| Account | Opening D | Delta D+1 | Forecast closing |
|---|---:|---:|---:|
| BA-V1 | 1.200.000.000 VND | -100.000.000 VND | 1.100.000.000 VND |
| BA-V2 | 20.000 USD | -10.000 USD | 10.000 USD |
| BA-V3 | 300.000.000 VND | 0 | 300.000.000 VND |
| BA-S1 | 50.000 SGD | +5.000 SGD | 55.000 SGD |
| BA-S2 | -5.000 USD | +2.000 USD | -3.000 USD |

Không cộng opening và closing để ra tổng tiền. Chúng là hai mốc của cùng account.

### 8.3. R3 quy đổi và cầu nối

| Account | Forecast closing, triệu VND |
|---|---:|
| BA-V1 | 1.100 |
| BA-V2 | 250 |
| BA-V3 | 300 |
| BA-S1 | 990 |
| BA-S2 | -75 |
| Tổng R3 | 2.565 |

Cầu nối từ R1:

~~~text
Delta ngoài nhóm:
Trả lương/thu VND net = -100 triệu VND
Trả supplier USD = -8.000 × 25.000 = -200 triệu VND
Thu SGD = +5.000 × 18.000 = +90 triệu VND

Delta nội bộ trong scope = -2.000 USD + 2.000 USD = 0

R3 = 2.775 - 100 - 200 + 90 = 2.565 triệu VND
~~~

V910 forecast 1.650 triệu; S920 forecast 915 triệu; tổng 2.565. Nội bộ làm phân bổ giữa company code thay đổi nhưng không tự tạo thêm cash cho tổng scope khi hai phía cùng ngày/currency như dữ kiện.

Nếu một phía có value date khác hoặc bị filter loại, delta trong một ngày hoặc một scope hẹp có thể không bằng 0. Cần trình bày đúng timing, không ép hai phía triệt nhau ngoài phạm vi.

### 8.4. Chính sách hạn chế trong forecast

Nếu BA-V3 vẫn bị hạn chế 300 và không có thay đổi khác theo dữ kiện, chỉ tiêu forecast loại phần đó là:

~~~text
2.565 - 300 = 2.265 triệu VND
~~~

Đặt tên rõ “forecast theo chính sách loại hạn chế”. Không gọi 2.265 là cash actual ngày D+1 khi mọi flow còn là dự kiến.

### 8.5. Khi forecast được thay bằng actual

F03 trả supplier -8.000 USD có thể xuất hiện ở các giai đoạn như payable, payment/cash in transit và bank-confirmed actual theo tích hợp. Cần kiểm tra lifecycle và reconciliation để chọn đúng đại diện, tránh trừ -8.000 ba lần.

Trong chiến lược tích hợp statement mới được SAP mô tả, bank statement flows chưa post và accounting flows sau post có quan hệ thay thế theo cơ chế hệ thống. Hành vi phụ thuộc release/feature; xem [End-of-Day Bank Statements in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_CLOUD/186460fdc35a4b64a713da9bb00deb1e/0bddfa562f4fff7de10000000a441470.html?locale=en-us).

Không xóa các dòng cùng amount bằng tay chỉ để tránh trùng. Chúng có thể là hai giao dịch khác nhau; cần source reference, trạng thái và đúng logic report.

## 9. Profile, hierarchy và thời gian báo cáo

### 9.1. Profile là một phần của định nghĩa báo cáo

Cùng một bộ dữ liệu có thể cho kết quả khác khi đổi:

| Lựa chọn | Tác động cần hiểu |
|---|---|
| Balance view/delta view | Xem stock tại mốc hay biến động trong kỳ |
| Opening/closing balance | Hai thời điểm khác nhau của cùng kỳ |
| Balance type | Ledger, value date hoặc available theo nguồn |
| Date indicator | Flow được đặt theo ngày nào |
| Horizon/period unit | Ngày, tuần, tháng hoặc khoảng khác |
| Calendar/shift option | Flow ngày nghỉ có thể được trình bày sang bucket khác |
| Include overdue | Có hoặc không đưa overdue vào phép tính theo profile |
| Certainty/source/reconciliation status | Những flow nào được chọn |
| Display currency/rate type | Cách quy đổi và tổng hợp |
| Hierarchy/filter | Đơn vị và account nào được bao gồm |

SAP mô tả các setting của cash position profile và các lựa chọn động của Short-Term Cash Positioning trong [Enhancements for the Define Cash Position Profiles and Short-Term Cash Positioning Apps](https://help.sap.com/docs/SAP_S4HANA_CLOUD/ee9ee0ca4c3942068ea584d2f929b5b1/9a4ee4682e57491386b63aad27aba0ba.html).

Không gắn nhãn mọi kết quả là “cash today” mà thiếu profile/date/source. Hai người dùng có personal settings khác nhau có thể đang xem khác basis.

### 9.2. Không đổi ngày trình bày thành ngày tiền đã thực hiện

Một flow chuyển sang working day tiếp theo theo calendar của báo cáo không chứng minh ngân hàng đã thực hiện vào ngày đó. Cần phân biệt transaction date, value date, posting date và ngày được trình bày trong bucket.

Khi so hai báo cáo, chốt cùng date indicator và calendar hoặc lập cầu nối. Không sửa ngày nguồn chỉ vì dashboard đang thể hiện ở bucket khác.

### 9.3. Data freshness và múi giờ

Mỗi balance nên có as-of date/time và nguồn. Nếu BA-S1 mới có số D-1 còn các tài khoản khác đã có D, không tự coi cả nhóm là snapshot D cùng độ mới.

Có thể trình bày last known balance theo chính sách, nhưng cần cột ngày nguồn và đánh dấu dữ liệu chưa cập nhật. Không điền 0 cho missing balance: 0 là một giá trị có nghĩa, khác với chưa có dữ liệu.

Với tài khoản ở nhiều quốc gia, thời điểm cắt ngày và múi giờ có thể khác. Chốt mốc báo cáo và cách sử dụng nguồn; không chỉ đối chiếu hai chuỗi ngày giống nhau mà bỏ qua thời gian.

### 9.4. Hierarchy không phải các hàng độc lập để cộng

Nếu một hierarchy có:

~~~text
TREAS_G: 2.775 triệu VND
  V910:  2.000
  S920:    775
~~~

Tổng nhóm đã gồm hai company code. Không cộng cả parent và child thành 5.550.

Ở view mô phỏng cash concentration, header account có thể là số tổng hợp từ subaccounts. Cần xác định đang xem số thực từng account hay số mô phỏng; không cộng lại header và các subaccount nếu cùng phạm vi. SAP nêu đặc điểm này trong [Displaying Cash Positions](https://help.sap.com/docs/joule/capabilities-guide/displaying-cash-positions?version=CLOUD).

Không suy mọi tài khoản có vai trò header đều luôn chứa sẵn số dư của con trong tất cả nguồn. Phải đọc measure và view của báo cáo đang dùng.

### 9.5. Smart currency vẫn cần nhãn đơn vị

Một hierarchy có thể dùng bank account currency ở cấp chi tiết, company currency ở cấp công ty hoặc display currency ở cấp nhóm theo tính năng/profile. Trước cộng hoặc xuất bảng, đọc currency của từng measure tại cấp đó.

Không lấy số 20.000 USD ở cấp account cộng với subtotal 2.000 triệu VND ở cấp company chỉ vì cùng một cột trên màn hình. Khi xuất dữ liệu, giữ currency và scaling tương ứng từng row.

## 10. Quy trình xác định và kiểm chứng dữ liệu

### 10.1. Bước 1 — Viết data contract cho báo cáo

Một mô tả học tập đủ rõ có thể là:

~~~text
Report: R1 bank balance cuối D
Scope: TREAS_G gồm V910 và S920
Grain: Một dòng cho mỗi bank account thực, balance type, as-of time và currency
Source: Balance ngân hàng đã được xác minh theo từng account
Native amounts: Giữ account currency
Conversion: VND, rate giả định đã chốt cho D
Scaling: Triệu VND
Restriction: Vẫn có trong R1; tách để tính R2
Forecast: Chưa bao gồm
Hierarchy total: Chỉ cộng các leaf account không trùng
~~~

Đây là mẫu xác định dữ liệu, không phải lệnh nhập một profile thực.

### 10.2. Bước 2 — Kiểm tra inventory và ownership

Bắt đầu từ danh mục tài khoản được kỳ vọng, không chỉ từ những account đang có giao dịch. Một account số dư 0 vẫn có thể cần trong phạm vi; một account không có dữ liệu mới không được tự bỏ mà không giải thích.

Đối chiếu account holder, company code và company mapping. Giữ bank country và company country riêng. Khi có source system khác, thêm mapping company code/source và connectivity đúng loại.

Không suy company code nguồn và mã trung tâm luôn giống nhau. Các kịch bản remote có mapping riêng; SAP mô tả ví dụ trong [Classic Cash Management in One Exposure from Operations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ac319d8fa4ea4624b40a58d23e3c4627/5ebf73570a380222e10000000a44147b.html?locale=en-US).

### 10.3. Bước 3 — Kiểm tra uniqueness và connectivity

Với mỗi balance, phải xác định account thực duy nhất. Kiểm tra technical ID, company code/house bank/account ID, nguồn, số tài khoản/IBAN được xác minh và currency.

Một nguồn local và một bản sao replicated của cùng tài khoản không tự là hai nguồn tiền. Ngược lại, cùng house bank/account ID ở hai company code không đủ để loại một bản ghi.

Nếu một balance có nhiều connectivity, không join amount sang từng connectivity rồi cộng lại. Cần xác định kết nối có hiệu lực và grain dữ liệu trước tổng hợp.

### 10.4. Bước 4 — Kiểm tra measure, source và lifecycle

Phân loại từng row là balance hay flow; actual hay forecast; source nào và reference nào. Xác nhận flow có nằm trong opening balance hay đã được thay bằng đại diện mới.

Không xử lý trùng bằng quy tắc “cùng ngày và cùng amount thì xóa một dòng”. Hai khách có thể trả cùng số tiền, trong khi cùng một payment có thể thay đổi source/status qua nhiều giai đoạn.

Nếu nguồn chưa được kích hoạt hoặc chưa load, báo thiếu dữ liệu. Không tạo memo hoặc số dư tay để lấp chỗ trống khi chưa có căn cứ nghiệp vụ.

### 10.5. Bước 5 — Kiểm tra currency và conversion

Kiểm tra từng currency pair, rate type, ngày, quotation và ratio. Dùng ví dụ nhỏ tính tay để xác nhận chiều nhân/chia đúng.

Thiếu rate cho SGD/VND không được xử lý bằng 1 hoặc 0. Có thể trình bày subtotal đã quy đổi của phần có dữ liệu cùng một dòng “chưa quy đổi”, nhưng chưa gọi đó là tổng hoàn chỉnh toàn nhóm.

Làm tròn theo quy tắc đã chọn và giữ precision đủ cho bước đối chiếu. Không so một subtotal triệu VND đã làm tròn với raw VND rồi coi chênh làm tròn là giao dịch thiếu.

### 10.6. Bước 6 — Đối chiếu theo các chiều độc lập

Đối với R1 của ca:

| Kiểm tra | Kỳ vọng |
|---|---|
| Số account unique | 5 |
| V910/S920 | 3 account và 2 account |
| Account currency | VND 2, USD 2, SGD 1 |
| Account bank country SG | 3 account |
| Native subtotal | VND 1,5 tỷ; USD 15.000; SGD 50.000 |
| Converted by account | 2.775 triệu VND |
| Converted by company | 2.000 + 775 = 2.775 |
| Converted by currency | 1.500 + 375 + 900 = 2.775 |
| R2 theo policy | 2.475 |
| R3 theo opening + selected flows | 2.565 |

Số lượng account và bộ tổng theo nhiều chiều giúp phát hiện thiếu/trùng. Tuy nhiên các phép khớp vẫn cần nguồn và định danh; một account sai có thể bù một account khác.

### 10.7. Bước 7 — So các nguồn theo cùng basis

Để giải thích khác biệt giữa bank balance, G/L và One Exposure, khóa account, company code, currency, ngày chốt, loại balance/flow và kỳ posting.

SAP có kịch bản Bank Account Balance Reconciliation để so các nguồn này với display currency, rate type và conversion date xác định; xem [Bank Account Balance Reconciliation](https://help.sap.com/docs/s4hana-cloud-best-practices/basic-cash-operations-bfb-br/bank-account-balance-reconciliation).

Một tổng One Exposure có forecast ngày mai không thể so trực tiếp với bank statement actual cuối hôm nay. Trước điều chỉnh dữ liệu, hãy loại khác biệt phạm vi và thời điểm.

## 11. Các tình huống cần hiểu

### 11.1. Thay đổi tổng quy đổi chỉ do tỷ giá

Dùng R1 của ca chính, giữ nguyên mọi balance. Nếu rate USD/VND giả định đổi từ 25.000 thành 25.500, còn SGD/VND giữ nguyên:

~~~text
USD net = 15.000
Ảnh hưởng quy đổi = 15.000 × (25.500 - 25.000)
                  = 7.500.000 VND = 7,5 triệu VND

R1 mới = 2.775 + 7,5 = 2.782,5 triệu VND
~~~

V910 tăng quy đổi 10 triệu do 20.000 USD dương; S920 giảm quy đổi 2,5 triệu do -5.000 USD âm. Net tăng 7,5 triệu.

Không có USD mới vào trong dữ kiện. Sự khác biệt này là thay đổi thước đo quy đổi của báo cáo, không tự là cash flow thực hoặc bút toán tỷ giá đã post trong G/L.

### 11.2. Currency giao dịch khác currency tài khoản

Nhánh độc lập: một khoản giao dịch gốc 500 EUR dự kiến thanh toán từ tài khoản USD. Theo dữ kiện giả định đã xác nhận, amount dự kiến trên account là 550 USD.

Để báo cáo theo account currency, dùng 550 USD. Để phân tích nghĩa vụ gốc, giữ 500 EUR. Nếu quy đổi VND theo 25.000 VND/USD của ví dụ:

~~~text
550 × 25.000 = 13.750.000 VND
~~~

Không cộng 500 EUR, 550 USD và 13,75 triệu VND như ba dòng tiền. Phải xác định measure và rate bridge. Phí hoặc tỷ giá thực khi settlement có thể làm kết quả khác; bài chỉ dùng dữ kiện dự kiến đã cho.

### 11.3. Tổng dương không chứng minh mọi account đủ tiền

R1 net nhóm 2.775 triệu nhưng BA-S2 vẫn -5.000 USD. Một subtotal dương ở công ty khác không tự giải quyết số âm tại account này.

Báo cáo cần giữ dòng âm, currency và ownership để người quản lý thấy vị trí cần xem xét. Không đổi tất cả thành một số net rồi mất thông tin có ý nghĩa.

### 11.4. Account chưa có balance mới

Nếu BA-S1 thiếu balance D, dữ kiện “50.000 SGD ngày D-1” phải giữ đúng ngày. Có thể:

- Báo last known theo chính sách, kèm ngày và trạng thái stale.
- Báo phần D chưa đủ, tách khỏi total hoàn chỉnh.
- Yêu cầu xử lý nguồn hoặc cập nhật balance hợp lệ.

Không mặc định 50.000 vẫn là số D; không dùng 0 thay missing; không tự sinh forecast để bù độ thiếu của nguồn.

### 11.5. Hạn mức và tiền hiện có

Một account có balance -5.000 USD và hạn mức chưa dùng riêng không làm balance tự tăng bằng phần hạn mức. Nếu báo cáo có headroom, trình bày nó thành chỉ tiêu riêng với loại limit, thời gian hiệu lực và nguồn.

Không cộng hạn mức vào R1 bank balances của ca. Việc sử dụng hạn mức hoặc chuyển tiền là quyết định nghiệp vụ khác với xác định dữ liệu báo cáo.

### 11.6. Tài khoản đóng hiện tại nhưng cần trong lịch sử

Một account đã đóng sau ngày D có thể từng có balance tại D. Filter “Active hiện tại” có thể làm mất phạm vi lịch sử.

Cần status/effective date phù hợp câu hỏi. Nếu account thuộc R1 tại D, không loại chỉ vì hôm nay status khác; kiểm tra dữ liệu nguồn và ngày đóng theo thiết kế.

## 12. Chẩn đoán sai dữ liệu và sai báo cáo

| Hiện tượng | Bằng chứng cần xem | Hướng kiểm tra |
|---|---|---|
| Thiếu account của một công ty | Inventory, profile, quyền và source activation | Không suy do balance bằng 0 |
| Có account nhưng flow không gắn | Connectivity, company code/house bank/account ID | Mapping hoặc dữ liệu nguồn chưa đủ |
| Country filter cho kết quả “lạ” | Bank country và company country | Hai chiều khác nhau |
| Tổng nguyên tệ bị cộng lẫn | Currency column và aggregation | Tách currency hoặc quy đổi đúng |
| Tổng VND khác dù balance gốc giống | Rate type/date/quotation và rounding | Không sửa balance nguyên tệ |
| Tổng thiếu một ngoại tệ | Rate coverage và filter | Có thể bị loại/không conversion chứ không phải số 0 |
| Cùng account xuất hiện hai lần | Source/technical ID/connectivity/physical identity | Tìm replication hoặc join một-nhiều |
| Account ID trùng làm mất account | Company code và source system | Khóa dedup chưa đủ |
| Active total gồm restricted cash | Policy/restriction data | Status không thay điều kiện sử dụng |
| Forecast lớn bất thường | Source reference, certainty và lifecycle | Cộng payable/payment/actual trùng cùng khoản |
| Delta bị cộng với closing | Report view và measure | Stock/flow bị trộn |
| Pool/header total gấp đôi | Hierarchy và simulation view | Parent đã gồm child |
| G/L khớp nhưng báo cáo cash thiếu | Transfer mode, load time, source/profile | Kế toán và báo cáo có bước tích hợp riêng |
| Hai người dùng khác total | User settings, profile, filters và quyền | Chưa so cùng report basis |
| Số D thay đổi sau refresh | As-of time, nguồn mới hoặc correction | Giữ snapshot/version và giải thích |
| Account âm biến mất | Filter positive-only hoặc xử lý dấu | Không bỏ phần âm khỏi net ngoài định nghĩa |

Bảng chẩn đoán chỉ định hướng kiểm tra. Không chọn một nguyên nhân chỉ vì amount trùng với phần lệch.

## 13. Hồ sơ bàn giao dữ liệu báo cáo tiền

Một hồ sơ có thể kiểm chứng nên có:

| Thành phần | Nội dung |
|---|---|
| Report definition | Câu hỏi, measure, scope, thời gian và currency |
| Organization map | Company code, company/owner và nhóm báo cáo |
| Bank account inventory | Định danh, holder, currency, status/effective dates |
| Connectivity map | System/category, house bank/account ID, G/L khi cần |
| Source map | Balance/flow, application, reference, thời gian cập nhật |
| Currency rule | Pair, type, date, ratio, precision và scaling |
| Selection/profile | Calendar, view, hierarchy, certainty và reconciliation filters |
| Data issues | Thiếu/trùng/stale/unassigned và owner |
| Reconciliation | Tổng theo account/company/currency và cầu nối với nguồn |
| Kết luận | Hoàn chỉnh theo scope hay còn thiếu phần nào |

Không cần chép toàn bộ thông tin tài khoản nhạy cảm vào báo cáo quản trị. Dùng định danh đủ theo dõi và quyền truy cập phù hợp; giữ dữ liệu nguồn cần thiết ở nơi được quản lý.

## 14. Bài tập thực hành

Mỗi bài độc lập. Các tỷ giá là giả định và không phải tỷ giá thực tế.

### Bài 1 — Phân biệt khái niệm

Đánh giá đúng/sai:

1. Company code currency VND nghĩa là mọi tài khoản của company code phải là VND.
2. Filter Bank Country SG luôn đồng nghĩa company code thuộc Singapore.
3. Hai dòng cùng HBSG/USD01 nhưng khác company code chắc chắn là duplicate.
4. Account active luôn có balance mới và dùng được toàn bộ.
5. Currency filter USD luôn quy đổi mọi currency sang USD.
6. Tổng bank accounts và tổng G/L cùng tiền có thể cộng thêm với nhau.
7. Opening + delta = closing khi scope và thời gian phù hợp.
8. Display currency thay đổi có thể làm total đổi dù native balance không đổi.

### Bài 2 — Tổng nguyên tệ và quy đổi

Ba account đã xác minh cùng ngày:

| Account | Company code | Balance |
|---|---|---:|
| A1 | V110 | 800.000.000 VND |
| A2 | V110 | 12.000 USD |
| A3 | S120 | -2.000 USD |

Rate giả định 1 USD = 25.000 VND. Trong 800 triệu A1 có 100 triệu bị hạn chế theo chính sách báo cáo. Không có dữ kiện available balance ngân hàng.

Yêu cầu:

- Tính subtotal nguyên tệ.
- Tính tổng quy đổi VND và subtotal từng company code.
- Tính chỉ tiêu loại restricted amount.
- Nêu vì sao không gọi chỉ tiêu đó là available balance đã xác nhận.
- Nếu chọn filter account currency USD, kỳ vọng những account nào?

### Bài 3 — Tỷ giá thay đổi

Một tài khoản có 10.000 USD, không có flow. Rate báo cáo lần đầu 30.000 VND/USD, lần sau 31.000 VND/USD.

Tính amount VND mỗi lần và chênh. Có được báo “thu thêm 10 triệu tiền mặt” chỉ từ hai total đó không? Nêu những trường phải giữ để giải thích.

### Bài 4 — Balance, delta và chuyển nội bộ

Đầu ngày, account A có 600 triệu và B có 400 triệu, cùng VND và cùng scope. Dự kiến trong ngày: A thu ngoài nhóm 200, A trả lương 150, A chuyển nội bộ 100 sang B. Hai phía nội bộ cùng ngày, không phí.

Tính closing từng account và tổng, net delta toàn scope. Nếu hierarchy có parent bằng tổng A+B, có cộng parent với A và B để ra total không?

### Bài 5 — Ba nguồn không phải ba lần tiền

Cùng một account tại D có bank statement balance 400 triệu và G/L main 400 triệu theo scope đã đối chiếu. Báo cáo forecast closing D+1 là 430 vì có flow dự kiến +30 chưa nằm trong balance D.

Một bảng tổng hợp cộng 400 + 400 + 430 = 1.230 triệu và gọi đó là tổng tiền.

Chỉ ra lỗi và nêu các kết quả cần trình bày riêng. Phần lệch 30 giữa forecast và actual có tự là lỗi G/L không?

### Bài 6 — Thiếu tỷ giá

Ba account trong scope có 600 triệu VND, 4.000 USD và 10.000 SGD. Có rate USD/VND 25.000 nhưng chưa có rate SGD/VND theo rule được yêu cầu.

Tính phần quy đổi đã biết. Có được dùng rate SGD/VND = 1, bỏ dòng SGD hoặc gọi subtotal đã biết là total toàn scope không? Nêu cách trình bày dữ liệu thiếu.

### Bài 7 — Ngày nguồn và trạng thái lịch sử

Tại ngày D, account A có 200 triệu theo balance D và bị đóng ngày D+1. Account B có balance D là 300 triệu. Người dùng lập báo cáo lịch sử ngày D nhưng filter chỉ account Active hiện tại, nên chỉ thấy B.

Tính số bị bỏ khỏi scope ngày D theo dữ kiện. Nêu dữ liệu status/effective date, balance date và filter cần kiểm tra. Có sửa bank balance của B để bù 200 không?

### Bài 8 — Cùng khoản chi qua nhiều source

Một khoản phải trả 100 triệu có source reference đã xác minh qua ba giai đoạn: open payable forecast, payment/cash in transit và bank-confirmed actual. Tại mốc báo cáo hiện tại, dữ kiện cho biết payment đã được ngân hàng thực hiện đủ 100; không có khoản chi độc lập nào khác.

Một extract lấy cả ba đại diện rồi cộng thành outflow 300.

Nêu mức chi thực theo dữ kiện, rủi ro của cách cộng và các field cần kiểm tra để report chọn đúng lifecycle. Có được xóa mọi dòng cùng amount 100 mà không xem reference/status không?

## 15. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do |
|---|---|---|
| 1 | Sai | Account currency và company code currency là hai vai trò |
| 2 | Sai | Bank location khác ownership/company country |
| 3 | Sai | Cần đủ company code/source và định danh tài khoản thực |
| 4 | Sai | Status không thay balance freshness hoặc restriction |
| 5 | Sai | Filter/derive currency khác conversion |
| 6 | Sai | Hai cách nhìn cùng tiền, cộng sẽ trùng |
| 7 | Đúng | Phải cùng grain, thời gian và flow chưa nằm trong opening |
| 8 | Đúng | Thay thước đo quy đổi không tự là flow mới |

### Đối chiếu Bài 2

Native subtotal: 800.000.000 VND và USD net 12.000 - 2.000 = 10.000 USD.

~~~text
A2 = 12.000 × 25.000 = 300 triệu VND
A3 = -2.000 × 25.000 = -50 triệu VND

V110 = 800 + 300 = 1.100 triệu VND
S120 = -50 triệu VND
Tổng = 1.100 - 50 = 1.050 triệu VND

Chỉ tiêu loại hạn chế = 1.050 - 100 = 950 triệu VND
~~~

950 chỉ đúng định nghĩa quản trị đã cho; đề chưa có available balance bank, điều kiện sử dụng hoặc dữ liệu khác để khẳng định tiền khả dụng được ngân hàng xác nhận.

Filter account currency USD chọn A2/A3. Nó không tự chọn A1 rồi quy đổi A1 sang USD.

### Đối chiếu Bài 3

~~~text
Lần đầu = 10.000 × 30.000 = 300 triệu VND
Lần sau = 10.000 × 31.000 = 310 triệu VND
Chênh = 10 triệu VND
~~~

USD không đổi và không có flow, nên không có cơ sở gọi là thu thêm 10 triệu tiền mặt. Giữ balance gốc/currency, source/as-of time, display currency, rate type/date/rate/quotation và precision để giải thích.

### Đối chiếu Bài 4

~~~text
A closing = 600 + 200 - 150 - 100 = 550
B closing = 400 + 100 = 500
Tổng closing = 1.050
Net delta = 200 - 150 - 100 + 100 = +50
~~~

Parent hierarchy 1.050 đã gồm A/B; không cộng thành 2.100. Chuyển nội bộ đổi vị trí tiền, không tạo net inflow cho scope theo dữ kiện cùng ngày/currency.

### Đối chiếu Bài 5

Bank statement và G/L là hai nguồn nhìn cùng actual 400. Forecast closing 430 là số ở mốc/basis khác, gồm thêm dự kiến 30. Cộng cả ba thành 1.230 là trùng nguồn và trộn stock theo thời gian.

Trình bày actual D 400, selected forecast delta +30 và forecast closing D+1 430. Phần 30 không tự là lỗi G/L vì chưa phải actual đã phát sinh theo đề.

### Đối chiếu Bài 6

~~~text
Phần VND đã biết = 600 triệu
USD quy đổi = 4.000 × 25.000 = 100 triệu
Subtotal đã quy đổi = 700 triệu VND
Phần chưa quy đổi = 10.000 SGD
~~~

Không dùng rate 1 hoặc bỏ dòng mà không báo. Chưa có total VND hoàn chỉnh toàn scope. Trình bày subtotal 700 cùng phần SGD chưa quy đổi, currency/rate rule còn thiếu và owner xử lý nguồn.

### Đối chiếu Bài 7

Scope ngày D theo dữ kiện là 200 + 300 = 500 triệu. Active hiện tại chỉ thấy 300 và bỏ 200.

Cần dùng status/effectivity phù hợp ngày D hoặc lựa chọn account inventory lịch sử, cùng balance source D và closing date D+1. Không sửa balance B để bù một lỗi filter; làm vậy sẽ sai tài khoản thực.

### Đối chiếu Bài 8

Chi thực là 100 triệu. Ba row đang là các đại diện lifecycle của cùng nghiệp vụ theo reference đã xác minh, không phải ba khoản độc lập.

Cần source system/application, source document/reference, company code, bank account, amount/currency, dates, certainty, reconciliation/release và trạng thái lifecycle để chọn/giải thích đúng. Kiểm tra cơ chế tích hợp của phiên bản thay vì tự cộng toàn extract.

Không xóa mọi dòng cùng amount: các giao dịch khác nhau có thể trùng 100. Cũng không sửa actual bank balance để triệt outflow bị cộng trùng trong báo cáo.

## 16. Tiêu chí hoàn thành xác định dữ liệu

Một bộ dữ liệu đủ cho báo cáo tiền phải truy được từng amount về account, company code/owner, currency, nguồn và thời điểm. Phải biết đang xem balance hay flow, actual hay forecast, và total được tạo theo quy tắc conversion/hierarchy nào.

Trong ca chính, R1 là 2.775 triệu VND, R2 theo chính sách loại hạn chế là 2.475 và R3 forecast D+1 là 2.565. Các con số có ý nghĩa khác nhau và cần giữ tên, scope, nguồn cùng bằng chứng. Không dùng một tổng quy đổi để thay mọi câu hỏi về tiền thực, quyền sở hữu và khả năng sử dụng.

