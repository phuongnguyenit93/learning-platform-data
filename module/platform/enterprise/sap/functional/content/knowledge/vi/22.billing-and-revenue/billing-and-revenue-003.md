# Xác định tài khoản doanh thu theo các yếu tố cấu hình SD và FI

## 1. Mục tiêu và phạm vi

Khi một billing document có giá trị đúng nhưng doanh thu vào sai G/L account, việc kiểm tra tổng tiền chưa đủ. Cần tìm được dữ liệu đã đi vào phép xác định tài khoản, quy tắc nào khớp trước và tài khoản đó có phù hợp với thiết kế FI hay không.

Bài học thuộc SAP_FUNCTIONAL, tập trung vào cấu hình và kiểm chứng quy trình giữa SD và FI. Người học sẽ nối dữ liệu chủ, pricing, billing và chứng từ kế toán để trả lời ba câu hỏi:

1. Vì sao hệ thống chọn một tài khoản doanh thu hoặc giảm trừ cụ thể?
2. Vì sao hệ thống không tìm được tài khoản, hoặc đã tìm được nhưng chưa hạch toán được?
3. Bằng chứng nào cho thấy thay đổi cấu hình đã tạo kết quả đúng ở cả SD và FI?

Sau bài học, người học có thể lập ma trận xác định tài khoản, đọc account determination analysis, chẩn đoán lỗi theo từng lớp và đối chiếu bút toán sau billing.

**Toàn bộ mã tổ chức, vật tư, chứng từ, tài khoản và số tiền trong các tình huống là giả định. Chưa có cấu hình hay giao dịch nào được thực hiện trên hệ thống SAP.** Các số G/L trong bài không đại diện cho hệ thống tài khoản kế toán của một quốc gia và không phải bộ số SAP bắt buộc.

Phạm vi chính là billing SD thông thường chuyển sang FI-AR, không gồm FI-CA, xử lý payment card, cash sales, intercompany, revenue recognition nâng cao hoặc thiết kế thuế theo từng quốc gia. Những phạm vi này có thể dùng cơ chế và đối tượng khác; không áp dụng ma trận minh họa một cách máy móc.

Tên màn hình, transaction và configuration activity phụ thuộc edition, phiên bản và quyền. Với hệ thống có SAP GUI, có thể gặp VF03 và VKOA; với S/4HANA Cloud Public Edition, cần dùng môi trường cấu hình và ứng dụng được cung cấp cho phạm vi đó.

## 2. Phân biệt các quyết định trước khi đi vào cấu hình

### 2.1. Giá đúng và tài khoản đúng là hai phép kiểm tra

Pricing trả lời giá trị được tính như thế nào: quantity, đơn giá, chiết khấu, phụ phí và các điều kiện khác. Revenue account determination trả lời các khoản liên quan sẽ được phân loại vào G/L account nào khi chuyển sang kế toán.

Ví dụ, cùng 5.000.000 VND có thể là doanh thu hàng hóa, doanh thu dịch vụ hoặc một khoản giảm trừ cần trình bày riêng. Nếu tổng tiền phải thu đúng nhưng toàn bộ doanh thu dịch vụ bị đưa vào doanh thu hàng hóa, bút toán vẫn có thể cân bằng và vẫn sai phân loại.

Vì vậy, cần kiểm tra cả hai chiều:

| Chiều kiểm tra | Câu hỏi |
|---|---|
| Giá trị | Lượng, đơn giá, điều kiện, tiền tệ và tổng tiền có đúng không? |
| Phân loại | Mỗi khoản được hạch toán vào đúng tài khoản đã duyệt chưa? |
| Khả năng posting | Tài khoản và dữ liệu có đáp ứng kiểm tra FI/CO không? |
| Kết quả thực tế | Đã có journal entry đúng, hay mới chỉ phân tích/simulate? |

SAP mô tả revenue account determination là cơ chế tìm tài khoản doanh thu và sales deduction khi billing được chuyển sang FI. Các yếu tố cốt lõi gồm chart of accounts, sales organization, account assignment group của payer, nhóm của material và account key trong pricing procedure. Việc tìm kiếm dùng condition technique. [SAP Help – Revenue Account Determination](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html)

### 2.2. Những tài khoản thường cùng xuất hiện trên một chứng từ

| Loại dòng | Nguồn quyết định cần kiểm tra | Không được nhầm với |
|---|---|---|
| Doanh thu hàng hóa/dịch vụ | Revenue account determination của SD | Tài khoản tồn kho |
| Giảm trừ hoặc phụ phí hạch toán riêng | Pricing và account key, quy tắc tìm tài khoản tương ứng | Mọi dòng discount đều có một bút toán riêng |
| Phải thu khách hàng | Dữ liệu FI của khách/payer và thiết kế reconciliation account | G/L doanh thu tìm bằng cùng một record |
| Thuế đầu ra | Cấu hình thuế và tài khoản thuế trong FI | Chỉ thêm account key vào record doanh thu là đủ |
| Tồn kho/giá vốn của xuất hàng | Chứng từ goods movement và account determination liên quan | Doanh thu phát sinh từ billing |
| Tiền thanh toán/clearing | Quy trình AR và ngân hàng | Billing đã posted nghĩa là đã thu tiền |

SAP Learning lưu ý tài khoản VAT không được xác định bằng revenue account determination trong SD; việc gán nằm trong cấu hình FI về thuế. Tài liệu cũng mô tả reconciliation account có thể được xác định khác với tài khoản trong payer master khi có thiết kế tương ứng. [SAP Learning – Setting Up Account Determination](https://learning.sap.com/courses/configuring-billing-in-sap-s-4hana-sales/setting-up-account-determination_c14cb9c0-c4a9-402e-a02b-9617f02acb9b)

Trong ca cơ bản của bài, phải thu dùng tài khoản đối chiếu giả định từ thiết kế FI; không cấu hình thay thế reconciliation account. Không coi tài khoản này là một G/L doanh thu và không post tay trực tiếp vào nó để mô phỏng việc ghi sổ khách hàng.

### 2.3. Tìm được G/L không đồng nghĩa đã ghi nhận doanh thu hợp lệ

Có bốn kết quả cần tách:

- Hệ thống chưa có dữ liệu đủ để tìm tài khoản.
- Hệ thống đã tra quy tắc nhưng không tìm thấy record phù hợp.
- Hệ thống tìm thấy tài khoản nhưng kiểm tra FI/CO hoặc trạng thái chứng từ chưa cho phép posting.
- Hệ thống đã posting thành công và tài khoản thực tế đúng thiết kế.

Ngoài ra còn trường hợp nguy hiểm: posting thành công nhưng chọn sai tài khoản do dữ liệu sai hoặc quy tắc quá rộng. Chỉ đếm số lỗi posting sẽ không phát hiện hết sai lệch.

Bài học không dùng account determination để kết luận thời điểm ghi nhận doanh thu theo chuẩn mực kế toán. Với hợp đồng có nghĩa vụ thực hiện, doanh thu hoãn lại hoặc revenue recognition riêng, cần đối chiếu thiết kế nghiệp vụ và kế toán tương ứng.

## 3. Dữ liệu đầu vào của phép xác định tài khoản

### 3.1. Company code và chart of accounts

Company code xác định phạm vi kế toán pháp nhân trong chứng từ; chart of accounts cung cấp tập tài khoản vận hành để tra cứu. Khi xem record, không chỉ nhìn số G/L cuối cùng mà phải giữ ngữ cảnh chart of accounts.

Trong ví dụ giả định, company code A100 sử dụng chart of accounts ZCOA. Một record gắn ZCOA không được coi là record đúng cho một company code đang dùng chart khác, dù sales organization hoặc mô tả tài khoản giống nhau.

Cũng cần phân biệt hai việc:

1. Tài khoản đã tồn tại trong chart of accounts.
2. Tài khoản đã có dữ liệu và được phép sử dụng trong company code cần posting.

Đừng dùng ảnh chụp “tìm thấy số tài khoản trong danh mục” để kết luận bước 2 đã đạt.

### 3.2. Sales organization

Sales organization là một tiêu chí tổ chức có thể có trong key combination. Khi có hai sales organization, cùng khách và vật tư có thể đi vào hai record khác nhau.

Điều này không có nghĩa sales organization luôn ánh xạ trực tiếp một-một tới doanh thu G/L. Nó là một phần khóa của quy tắc đang được dùng. Nếu một access không chứa một trường, trường đó không tạo ra sự phân biệt trong chính access đó.

Trước khi sửa record, kiểm tra dữ liệu sales organization trên billing và quan hệ tổ chức thực tế. Không lấy sales organization của một đơn hàng khác hoặc của màn hình cấu hình đang mở để thay cho dữ liệu chứng từ lỗi.

### 3.3. Account assignment group của payer

Account assignment group phục vụ phân loại khi tìm tài khoản; ví dụ doanh nghiệp có thể thiết kế nhóm khách nội địa, xuất khẩu hoặc loại quan hệ thương mại khác.

Nguồn cần kiểm tra là payer và dữ liệu liên quan được mang vào billing, không mặc định là sold-to hoặc ship-to. Trong một giao dịch, các partner này có thể khác nhau.

Cần phân biệt:

| Thuật ngữ | Ý nghĩa trong việc kiểm tra |
|---|---|
| Payer | Đối tác thanh toán của chứng từ |
| Account assignment group của customer/payer | Tiêu chí phục vụ account determination trong SD |
| BP/customer account group | Phân loại và kiểm soát dữ liệu chủ; không tự đồng nhất với account assignment group |
| Reconciliation account | Tài khoản FI dùng liên kết sổ phụ khách hàng với G/L theo thiết kế |
| Customer number | Định danh khách; không mặc định có trong mọi key combination |

Tên rút gọn trên màn hình có thể dễ gây nhầm “account group”. Hãy mở trợ giúp trường hoặc xem dữ liệu trong phân tích để xác nhận đúng nghĩa, thay vì chỉ đọc nhãn.

### 3.4. Account assignment group của material/product

Nhóm này phục vụ phân loại doanh thu theo vật tư/sản phẩm, chẳng hạn hàng thương mại và dịch vụ. Nó khác material group dùng cho các mục đích phân nhóm khác và khác valuation class trong định giá tồn kho.

| Trường | Câu hỏi chính |
|---|---|
| Material account assignment group | Khoản doanh thu của vật tư được phân loại thế nào trong phép tìm tài khoản đang xét? |
| Material group | Vật tư thuộc nhóm phân loại nghiệp vụ nào theo mục đích của trường? |
| Valuation class | Giá trị tồn kho/biến động vật tư liên quan đến tài khoản nào trong account determination của MM? |
| Profit center | Dòng giá trị thuộc chiều trách nhiệm/lợi nhuận nào theo quy tắc derivation? |

Một material thuộc nhóm dịch vụ vẫn có thể bị hạch toán vào G/L hàng hóa nếu account assignment group trên billing sai hoặc access đã rơi về record chung. Mô tả vật tư có chữ “dịch vụ” không tự sửa kết quả này.

### 3.5. Account key từ pricing procedure

Account key là cầu nối giữa loại khoản tiền trong pricing và phép tìm tài khoản. Không nhầm nó với G/L account, condition type hoặc tax code.

Trong một hệ thống có thể gặp ERL cho khoản doanh thu. Các key khác và cách sử dụng phải xem trong cấu hình đang triển khai. Bài dùng thêm các key giả định ZDS cho giảm trừ và ZFR cho phụ phí vận chuyển; chúng không phải mã chuẩn bắt buộc.

Điểm cần kiểm tra là pricing procedure thực tế của chứng từ, dòng condition liên quan và account key được gán cho dòng đó. Chỉ thấy một record ERL đúng chưa chứng minh phần giảm trừ cũng có tài khoản đúng.

Tài liệu hỗ trợ ERP SD của SAP chỉ ra liên hệ giữa pricing procedure, account key và cấu hình account determination; đồng thời nêu các công cụ cấu hình classic cho procedure, condition type, access sequence và account key. Khi làm thực tế, đọc cấu hình đang hoạt động thay vì suy ra từ tên chuẩn. [SAP Help – ERP SD Account Document Determination](https://help.sap.com/docs/SUPPORT_CONTENT/sd/3362915195.html)

### 3.6. Dữ liệu chủ hiện tại không phải toàn bộ lịch sử chứng từ

Khi điều tra một billing đã tạo, cần lập ba cột:

| Nguồn | Mục đích |
|---|---|
| Master data hiện tại | Cho biết giá trị đang được bảo trì và cần sửa cho tương lai nếu sai |
| Dữ liệu trên billing đang xét | Cho biết giá trị chứng từ đang dùng hoặc đã mang theo |
| Dữ liệu trong analysis và journal entry | Cho biết khóa thực tế khi phân tích và kết quả đã posting |

Không kết luận “master hiện tại đúng nên billing cũ phải đúng”. Thời điểm tạo chứng từ, thay đổi master, copying control và cơ chế xác định lại có thể ảnh hưởng giá trị được dùng. Kiểm tra trực tiếp billing và phân tích, sau đó mới quyết định cần sửa master, chứng từ chưa posted hay cấu hình.

Ngược lại, nếu một chứng từ đã hạch toán sai, sửa master không có nghĩa các journal entry lịch sử tự chuyển tài khoản. Phải xác định riêng phạm vi sửa tương lai và phạm vi điều chỉnh các giao dịch đã phát sinh.

## 4. Condition technique trong revenue account determination

### 4.1. Các thành phần và quan hệ

Có thể đọc cấu trúc ở mức khái niệm như sau:

~~~text
Billing type / cấu hình áp dụng
        ↓
Account determination procedure
        ↓
Account determination type
        ↓
Access sequence
        ↓
Condition tables theo thứ tự
        ↓
Condition record khớp dữ liệu billing
        ↓
G/L account tìm được
        ↓
Kiểm tra FI/CO và posting
~~~

Trong tài liệu S/4HANA được dẫn, SAP mô tả KOFI là account determination type gắn với access sequence KOFI. Các access thử những condition table và tìm record phù hợp. Khi tìm được tài khoản theo quy tắc đó, tài khoản được dùng cho journal entry. [SAP Help – Revenue Account Determination, phần condition technique](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/a270b6535fe6b74ce10000000a174cb4.html)

Không áp tên KOFI cho mọi trường hợp. Nếu trace của một hệ thống cho thấy type khác, như một type riêng hoặc KOFK, phải kiểm tra procedure và điều kiện thực tế của nó. Không tạo record dưới KOFI chỉ vì thường gặp tên này nếu luồng lỗi đang dùng type khác.

### 4.2. Condition table không phải condition record

Condition table quy định những trường tham gia khóa. Condition record là một tổ hợp giá trị cụ thể cùng tài khoản đã bảo trì.

Ví dụ mô hình giả định:

| Thành phần | Ví dụ |
|---|---|
| Cấu trúc table | Chart + Sales org + Customer group + Material group + Account key |
| Giá trị record | ZCOA + S100 + ZD + ZT + ERL |
| Kết quả record | G/L 410100 |

Việc table có chứa một trường không có nghĩa mọi giá trị của trường đã có record. Có cấu hình table đầy đủ nhưng thiếu đúng tổ hợp đang phát sinh vẫn có thể không tìm được tài khoản.

### 4.3. Thứ tự access và record chung

Một access chi tiết có thể phân biệt cả nhóm khách và nhóm vật tư. Access tiếp theo có thể ít trường hơn. Khi quy tắc cho phép rơi về access chung, một record chung có thể làm posting thành công ngay cả khi thiếu record chi tiết mong muốn.

Trong bài, mỗi ca sẽ nêu rõ thứ tự và giả định dừng ở record đầu tiên khớp. Không coi đó là lý do bỏ qua việc đọc requirement, cách xử lý giá trị khởi tạo và logic của access sequence thực tế.

Hai tình huống cần phân biệt:

- **Không tìm thấy tài khoản:** các access phù hợp không tìm được record hợp lệ.
- **Tìm thấy sai tài khoản theo nghiệp vụ:** một access đã khớp, nhưng dữ liệu hoặc thiết kế record không phản ánh ma trận đã duyệt.

Thêm một record tổng quát để “hết lỗi” có thể chuyển tình huống thứ nhất thành tình huống thứ hai.

### 4.4. Giá trị trống không mặc định là wildcard

Một ô trống trong dữ liệu, một trường không có trong table và một cấu hình cho phép initial value là những thứ khác nhau. Khi gặp trường trống, cần đọc chính sách của access đó: nó có được thực hiện không, field có được phép initial không và record nào có thể khớp?

SAP mô tả trường hợp mở rộng account determination bằng custom field và lưu ý cấu hình cho phép initial values ở access khi cần. Đây là lý do phải kiểm tra field assignment và trace, không tự hiểu ô trống là “áp dụng cho tất cả”. [SAP Help – Extensibility for Revenue Account Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/b2ab113731bc4f57b86c5c6fd31a35af.html?locale=en-US&state=PRODUCTION&version=2025.001)

## 5. Điều kiện FI và pricing cần đi cùng record SD

### 5.1. Tài khoản đích phải dùng được trong đúng phạm vi

Record SD tìm ra số G/L mới hoàn tất bước tìm tài khoản. Sau đó vẫn cần dữ liệu tài khoản và chứng từ phù hợp để posting.

| Hạng mục kiểm tra | Câu hỏi |
|---|---|
| Chart of accounts | G/L có thuộc chart đang dùng không? |
| Company code | G/L có được gán/bảo trì cho company code này không? |
| Bản chất tài khoản | Có đúng loại tài khoản và mục đích kế toán đã phê duyệt không? |
| Posting block/trạng thái sử dụng | Tài khoản có đang bị chặn hoặc chưa sẵn sàng trong hệ thống đích không? |
| Currency và thuế | Điều kiện tài khoản có tương thích với giao dịch không? |
| Field status | Dữ liệu cần thiết có được cung cấp và được phép đi vào dòng kế toán không? |
| Account assignment/CO | Profit center, profitability segment hoặc đối tượng khác có đạt yêu cầu của thiết kế không? |
| Ngày và kỳ hạch toán | Posting date và kỳ tương ứng có được phép không? |
| Validation, substitution và quyền | Có kiểm tra hoặc quy tắc bổ sung ảnh hưởng đến kết quả không? |

Danh sách là khung điều tra; không phải khẳng định mọi tài khoản doanh thu đều yêu cầu tất cả các trường như nhau.

SAP cung cấp dữ liệu G/L theo chart, company code, P&L/balance sheet, posting block và các thuộc tính liên quan. Khi kiểm tra tài khoản, cần xác định cả ngữ cảnh chart và company code. [SAP Help – General Ledger Account](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5bfeb287931b4529b53f53d685216648.html?locale=en-USExtension+Ledger)

Field status cần được đọc theo G/L và thiết lập FI liên quan, không sửa record doanh thu để né một lỗi trường bắt buộc. Tài liệu hỗ trợ FI của SAP chỉ ra việc kiểm tra field status qua posting key và dữ liệu G/L/company code trong môi trường classic. [SAP Help – Field Status Configuration](https://help.sap.com/docs/SUPPORT_CONTENT/fiaccounting/3361878346.html)

Không tự thêm cost center tùy ý để thông báo lỗi biến mất. Một account assignment có thể làm posting chạy nhưng phân loại quản trị sai; cần chủ sở hữu FI/CO xác nhận nguồn và quy tắc.

### 5.2. Giá trị condition nào thực sự cần hạch toán?

Trước khi dự đoán tài khoản, xem condition có đang hoạt động và có liên quan đến kế toán trong thiết kế này không. Chỉ liệt kê tên condition trên màn hình chưa đủ.

| Quan sát pricing | Điều phải làm rõ |
|---|---|
| Condition bị inactive | Vì sao không hoạt động và có tham gia giá trị cần hạch toán không? |
| Condition statistical | Có chỉ mang tính thông tin hay được thiết kế posting theo cơ chế riêng? |
| Có account key | Key nào, gắn ở dòng nào của procedure đang áp dụng? |
| Có accrual liên quan | Có khoản đối ứng/accrual và tài khoản riêng cần kiểm tra không? |
| Discount được tính đúng | Có được tách thành dòng giảm trừ hay gộp theo thiết kế? |
| Header condition được phân bổ | Lượng/giá trị đã phân bổ cho item thế nào trước khi đối chiếu? |

Không phát biểu “mọi statistical condition đều không tạo posting”. SAP có phạm vi Statistical Sales Conditions cho Margin Analysis, trong đó một statistical condition có thể được thiết lập liên quan account determination và posting vào extension ledger. Đây là cơ chế riêng cần kiểm tra nếu triển khai có dùng. [SAP Learning – Getting into Statistical Sales Conditions for Margin Analysis](https://learning.sap.com/courses/detailing-margin-analysis/getting-into-statistical-sales-conditions-for-margin-analysis_df3aa754-d55a-42e8-8d95-5a5ba618b08d)

Bài tập chính bên dưới loại trừ cơ chế statistical/extension ledger và accrual. Các condition được nêu đều active, không statistical và có cách posting riêng đã được giả định rõ. Cách đơn giản hóa này giúp người học tách logic tài khoản khỏi các cơ chế bổ sung.

### 5.3. Phân tích thành công và posting thành công

Account determination analysis có thể cho biết G/L mà logic hiện tại tìm được. Kết quả đó không thay thế bằng chứng journal entry.

Để chốt thành công, cần liên kết:

~~~text
Billing item / condition
        ↔ account key và dữ liệu khóa
        ↔ access / record đã khớp
        ↔ G/L dự kiến theo ma trận
        ↔ G/L và amount thực tế trong journal entry
~~~

Nếu analysis chạy sau một thay đổi cấu hình, ghi rõ thời điểm. Kết quả phân tích hiện tại có thể không phản ánh chính xác môi trường tại thời điểm một chứng từ lịch sử đã posting. Khi điều tra lịch sử, giữ cả chứng từ kế toán gốc và bằng chứng cấu hình/thay đổi liên quan.

## 6. Xây cấu hình và kiểm tra theo thứ tự

### 6.1. Bắt đầu bằng ma trận kế toán đã được duyệt

Trước khi mở công cụ bảo trì, mô tả các kết hợp cần phân biệt:

- Công ty/chart nào và sales organization nào.
- Nhóm payer nào.
- Nhóm material nào.
- Khoản tiền thuộc doanh thu, giảm trừ hoặc phụ phí nào.
- G/L đích và ý nghĩa kế toán.
- Khi không có record chi tiết, có được dùng record chung không.
- Các account assignment và phạm vi báo cáo nào cần giữ.

Ví dụ yêu cầu “doanh thu dịch vụ phải tách khỏi hàng thương mại” chưa đủ nếu payer xuất khẩu được xử lý theo quy tắc khác. Cần nêu các chiều ưu tiên và cách xử lý trường hợp mới.

Bảng thiết kế nên được FI xác nhận về tài khoản và trình bày, SD xác nhận về dữ liệu/condition và chủ master data xác nhận về nhóm. Nếu chỉ một người tự đổi cả master, record và kỳ vọng kiểm thử, việc kiểm chứng dễ trở thành tự xác nhận.

### 6.2. Trình tự cấu hình khái niệm

| Bước | Nội dung | Sản phẩm kiểm tra được |
|---|---|---|
| 1 | Xác nhận G/L và dữ liệu company code trong FI | Danh mục tài khoản đích dùng được |
| 2 | Định nghĩa/kiểm tra các account assignment group | Ý nghĩa từng nhóm, người quản lý |
| 3 | Bảo trì nhóm trên dữ liệu chủ phù hợp | Payer/material có dữ liệu đúng phạm vi |
| 4 | Xác nhận pricing procedure và account key | Mỗi khoản có key đúng thiết kế |
| 5 | Kiểm tra procedure/type/access/table | Thứ tự và trường khóa đã được duyệt |
| 6 | Bảo trì record ánh xạ đến G/L | Đủ tổ hợp mục tiêu, không ghi đè ngoài phạm vi |
| 7 | Kiểm tra dữ liệu được mang vào billing | Khóa thực tế đúng |
| 8 | Chạy analysis, rồi test posting trong môi trường phù hợp | Trace và journal entry đối chiếu |
| 9 | Kiểm tra trường hợp không được khớp và hồi quy | Thay đổi không làm sai các luồng khác |

Với môi trường classic có thể gặp đường dẫn SD → Basic Functions → Account Assignment/Costing → Revenue Account Determination → Assign G/L Accounts, thường truy cập qua VKOA. Đây là công cụ bảo trì record trong phạm vi được cung cấp; không thay thế toàn bộ cấu hình procedure, access hoặc FI. [SAP Help – Configuration Guide for Domestic Outbound Transportation, phần Assigning General Ledger Accounts](https://help.sap.com/doc/bce95ecd0a884f109f151ad587c38516/9.1/en-US/SCG_91_CG_TM_DOT_FINAL.pdf#page=58)

Không sao chép chart, sales organization hay G/L từ tài liệu ví dụ vào hệ thống thực tế. Với Public Edition, tìm configuration activity phù hợp trong configuration environment và dùng quy trình thay đổi của landscape. Không mặc định transaction GUI sẵn có.

### 6.3. Không coi một lần lưu là triển khai hoàn tất

Cấu hình và tài khoản có thể chưa đồng bộ giữa môi trường nguồn, test và production. Khi một ca chạy ở test nhưng lỗi ở hệ thống khác, đối chiếu:

1. Phiên bản record, procedure và access.
2. Master data và dữ liệu trên billing.
3. G/L ở chart/company code.
4. Các transport/change và trạng thái áp dụng.
5. Ngày, kỳ, quyền và quy tắc FI/CO tại hệ thống đích.

SAP mô tả việc bảo trì chart of accounts trong Cloud có quá trình transport; tài khoản có thể bị chặn trong production cho đến khi thay đổi đến nơi theo cơ chế được nêu. Vì vậy, phải kiểm tra tình trạng đích thay vì chỉ thấy thay đổi đã lưu ở nguồn. [SAP Help – Maintaining Your Chart of Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/2ed5cc0ae5a643f7a23aa0158fdd22f5.html)

### 6.4. Dấu vết kiểm tra cần giữ

Mỗi kết quả nên nối được đến: mã billing thật, item, amount/currency, account key, bộ khóa tra cứu, access được chọn, record và G/L thực tế.

Không cần đưa mọi chi tiết kỹ thuật vào báo cáo kinh doanh hằng ngày, nhưng hồ sơ kiểm thử phải đủ cho một người khác tái hiện cách chọn tài khoản. “VKOA đã đủ” hoặc “FI nói đúng” là kết luận chưa có dấu vết.

## 7. Tình huống A: phân biệt hàng hóa và dịch vụ

### 7.1. Dữ kiện giả định

Công ty A100 dùng chart ZCOA và sales organization S100. Cả hai billing item đều có cùng payer P100 và billing date. Giả định pricing procedure đã xác định account key ERL cho khoản doanh thu chính; không có thuế, discount, freight, accrual hoặc ngoại tệ để bài tập trung vào việc chọn tài khoản.

| Thành phần | Dòng 10 | Dòng 20 |
|---|---|---|
| Billing | INV-A | INV-A |
| Material | MAT-G | MAT-S |
| Mô tả | Hàng thương mại | Dịch vụ triển khai |
| Quantity | 10 EA | 5 H |
| Net value | 12.000.000 VND | 8.000.000 VND |
| Payer | P100 | P100 |
| Customer account assignment group | ZD | ZD |
| Material account assignment group | ZT | ZS |
| Account key | ERL | ERL |
| Record thiết kế | ZCOA/S100/ZD/ZT/ERL → 410100 | ZCOA/S100/ZD/ZS/ERL → 420100 |
| Journal entry giả định | Credit 410100: 12.000.000 | Credit 420100: 8.000.000 |

Tài khoản 410100 được phê duyệt cho doanh thu hàng thương mại; 420100 cho dịch vụ triển khai. Dòng phải thu của INV-A dùng tài khoản đối chiếu khách hàng theo thiết kế FI, không cộng vào hai tài khoản doanh thu.

### 7.2. Cách truy vết

1. Mở từng billing item và ghi material, quantity, net value, currency.
2. Xác nhận payer là P100 và account assignment group trên billing là ZD.
3. Xác nhận nhóm material của MAT-G là ZT và MAT-S là ZS trên billing, không chỉ nhìn master hiện tại.
4. Xác nhận dòng pricing doanh thu dùng ERL.
5. Đọc record theo chart, sales organization, payer group, material group và key.
6. So sánh G/L trong analysis với journal entry.
7. Kiểm tra tổng credit doanh thu là 20.000.000 VND và phải thu debit cùng tổng, chưa kết luận payment đã xảy ra.

Nếu MAT-S bị gán nhầm ZT trên billing, account determination có thể tìm thấy 410100 và posting vẫn thành công. Khi đó lỗi là “khớp kỹ thuật nhưng sai phân loại”, không phải “không tìm thấy tài khoản”. Sửa record ZS không tự sửa INV-A đã posted; cần quy trình điều chỉnh phù hợp.

### 7.3. Kiểm tra FI

Để chốt ca, cần thấy:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Billing status | Đã chuyển/posted theo quy trình |
| Analysis dòng 10 | G/L 410100 |
| Analysis dòng 20 | G/L 420100 |
| Journal entry dòng doanh thu | Credit đúng hai G/L và amount |
| Journal entry dòng khách hàng | Debit phải thu theo payer |
| Tổng debits/credits | Cân bằng 20.000.000 VND trong giả định không thuế |
| Payment/clearing | Chưa có; AR vẫn mở |

Không lấy tổng cân bằng để bỏ qua phân loại sai. Một chứng từ có thể debit AR 20 triệu và credit nhầm 410100 toàn bộ nhưng vẫn cân bằng.

## 8. Tình huống B: không có record chi tiết, access chung khớp sai kỳ vọng

### 8.1. Dữ kiện

Công ty B200 dùng ZCOA và sales organization S200. Thiết kế đã duyệt:

- Payer group ZD và material group ZT phải vào 430100.
- Payer group ZE và material group ZT phải vào 430200.
- Access 1: chart + sales org + customer group + material group + account key.
- Access 2: chart + sales org + material group + account key.
- Access 2 có record chung ZCOA/S200/ZT/ERL → 439900, dùng cho trường hợp thực sự không phân biệt payer.

Billing INV-B có payer group ZE, material group ZT, account key ERL, amount 15.000.000 VND. Không có record access 1 cho tổ hợp ZE/ZT. Access 2 khớp 439900 và posting thành công.

### 8.2. Kết luận

Theo logic condition technique, việc access 2 khớp giải thích vì sao billing không bị lỗi. Nhưng theo requirement, ZE/ZT phải vào 430200. Vì vậy, kết quả 439900 là sai nghiệp vụ dù hệ thống đã posted.

Hành động đúng:

1. Lưu analysis cho INV-B để chứng minh access 1 không khớp và access 2 đã chọn record chung.
2. Xác nhận requirement 430200 với FI và chủ quy trình.
3. Bảo trì record access 1 cho ZE/ZT ở môi trường thay đổi được phê duyệt.
4. Kiểm thử lại một billing mới có cùng khóa.
5. Đánh giá các INV-B đã posted vào 439900 và lập phạm vi điều chỉnh hoặc tái phân loại được duyệt.
6. Kiểm tra các payer/material group khác để tránh sửa record làm đổi luồng ngoài phạm vi.

Không xóa access 2 chỉ để làm INV-B lỗi nếu access 2 cần cho các nhóm còn lại. Cũng không tạo hàng loạt record chi tiết mà không xác nhận ma trận ưu tiên.

## 9. Tình huống C: thiếu nhóm trên billing

Billing INV-C có amount 9.000.000 VND. Khi xem header, account assignment group của payer trống; item có material group ZT. Không thể hoàn tất revenue account determination.

Kết luận không phải “G/L doanh thu bị thiếu trong chart” ngay lập tức. Trình tự kiểm tra:

1. Xác nhận payer và xem master data có group được duy trì không.
2. Kiểm tra vì sao group không truyền vào billing: master thiếu, dữ liệu cũ, copying, interface hay lỗi mapping.
3. Nếu group là bắt buộc và được duy trì đúng, xác định cách cập nhật chứng từ chưa posted theo quyền và quy trình.
4. Chạy lại analysis sau khi dữ liệu đầy đủ.
5. Nếu cả group đã đúng nhưng vẫn không có record, kiểm tra procedure, access sequence, condition table và record.
6. Chỉ sau khi tìm được account, kiểm tra FI/CO và release to accounting.

SAP nêu account assignment group của payer hoặc material bị thiếu là nguyên nhân thường gặp của lỗi account determination; Display Billing Documents có thể hiển thị các nhóm này, và account determination analysis cho biết tài khoản được tìm ra khi dữ liệu đã đủ. [SAP Help – Analyzing Errors in Account Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ed84b70c199d4470ae2e5ccb93b2e45b/a570b6535fe6b74ce10000000a174cb4.html?form=MG0AV3)

Trong một triển khai, không được tự gõ group vào billing nếu đó là trường được kiểm soát từ master hoặc interface. Ghi nhận lỗi nguồn và giao chủ sở hữu dữ liệu sửa theo quy trình. Nếu billing đã posted, xử lý lịch sử là một vấn đề khác với sửa master.

## 10. Tình huống D: tìm đúng G/L nhưng FI không cho posting

INV-D có đầy đủ nhóm, access 1 khớp 440100 và analysis hiển thị 440100. Tuy nhiên, journal entry chưa được tạo vì:

- 440100 chưa được gán cho company code A100 trong môi trường đích; hoặc
- account đang bị chặn posting; hoặc
- posting period đóng; hoặc
- validation/field status/CO assignment không đạt.

Không sửa condition record để thay thế các lỗi này. Tách hồ sơ:

| Lớp | Câu hỏi |
|---|---|
| SD determination | Access nào khớp, G/L nào được chọn? |
| G/L master | Tài khoản có tồn tại và sẵn sàng cho chart/company code không? |
| FI period | Ngày hạch toán có thuộc kỳ mở không? |
| FI/CO validation | Assignment và trường bắt buộc có hợp lệ không? |
| Billing status | Đang tạo, blocked, to be posted hay lỗi? |
| Journal entry | Có được tạo, bị hủy hoặc chưa tạo? |

Sau khi FI sửa account master hoặc kỳ, chỉ release/repost theo hướng dẫn được phê duyệt. Không tạo journal entry thủ công vào tài khoản doanh thu để “đánh dấu đã hạch toán” trong khi billing chưa được xử lý đúng.

## 11. Tình huống E: credit memo, account key và phạm vi điều chỉnh

Credit memo CM-E tham chiếu invoice INV-E. Amount 2.000.000 VND, account key giả định ZCR. Requirement yêu cầu khoản giảm trừ phải vào 450100, không làm giảm trực tiếp doanh thu hàng hóa 410100 trong báo cáo quản trị.

Các bước:

1. Kiểm tra billing type và dòng pricing của credit memo.
2. Xác nhận ZCR được gán cho condition phù hợp, không nhầm với ERL của invoice.
3. Kiểm tra access record cho chart/sales org/payer/material group/ZCR.
4. Xác nhận credit memo có reference và dấu âm/đối ứng theo billing type, kỳ và quy tắc triển khai.
5. Đọc journal entry, xác định dòng doanh thu/giảm trừ và phải thu.
6. Đánh giá báo cáo doanh thu ròng dùng tài khoản nào và có cần điều chỉnh theo kỳ không.

Không lấy quy tắc của invoice F2 áp cho credit memo nếu billing type, account key hoặc record khác. SAP mô tả billing data của invoice, credit memo và debit memo đều có thể được chuyển sang FI, nhưng tài khoản và dấu phụ thuộc cấu hình/account determination. [SAP Help – Forwarding Billing Data to Financial Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9da51938e0a54f708ebda0b1f44aff05/9c70b6535fe6b74ce10000000a174cb4.html)

## 12. Quy trình kiểm chứng thực tế

### 12.1. Chuẩn bị phạm vi

Ghi rõ:

- System/client và release.
- Company code, chart of accounts và sales organization.
- Billing number/item, billing type, posting date và currency.
- Payer, material và các nhóm được thấy trên chứng từ.
- Account key và condition line cần kiểm tra.
- G/L expected theo ma trận đã phê duyệt.
- Người kiểm tra SD, FI và chủ master data.

Không dùng một invoice đã có giá trị đúng nhưng nhóm khác để thay cho ca lỗi. Tập kiểm thử tối thiểu nên có ca khớp chi tiết, ca fallback, ca thiếu group, ca account bị chặn và ca credit memo nếu phạm vi yêu cầu.

### 12.2. Đọc chứng từ billing

1. Mở billing trong ứng dụng có quyền.
2. Đọc header: payer, company code, sales organization, billing type, billing date, currency và status.
3. Đọc item: material, quantity, net value, material account assignment group, item category và dữ liệu tham chiếu.
4. Đọc pricing conditions: condition type, active/statistical, account key, amount và dấu.
5. Ghi từng item riêng; không suy group của item 20 từ item 10.
6. Ghi phiên bản, thời điểm đọc và số liệu trích xuất.

### 12.3. Chạy account determination analysis

Theo nguồn SAP, Display Billing Documents có thể mở More → Environment → Acct. Determ. Analysis → Revenue Accounts trong phạm vi hỗ trợ. Dùng analysis để ghi:

- Procedure/type và access sequence được sử dụng nếu hiển thị.
- Mỗi access đã thử table/key nào.
- Record nào khớp hoặc vì sao không khớp.
- G/L account được tìm thấy.
- Các group hoặc field trống.
- Cảnh báo về dữ liệu không được truyền.

Analysis là bằng chứng của logic xác định tại thời điểm đọc. Nếu không có quyền hoặc app không hỗ trợ, ghi rõ giới hạn và chuyển sang nguồn trace được cấp quyền; không tự dựng record từ ảnh màn hình khác.

### 12.4. Đọc FI journal entry

Sau khi analysis có kết quả, mở journal entry liên quan và đối chiếu:

| Mục | Cần thấy |
|---|---|
| Tham chiếu | Billing và company code đúng |
| Ngày/kỳ | Phù hợp quy tắc ca và posting |
| Currency/amount | Cùng ngữ cảnh khi so sánh |
| Customer line | Payer và reconciliation account đúng thiết kế |
| Revenue line | G/L, amount, credit/debit đúng |
| Tax line | Nếu có, tài khoản thuế từ cấu hình FI |
| CO/profitability | Segment/assignment theo thiết kế nếu thuộc phạm vi |
| Status | Journal entry thực sự posted, không chỉ billing saved |

Đối chiếu tổng debit và credit, nhưng không dùng cân bằng để bỏ qua sai G/L. Nếu billing status hiển thị “created” hoặc “to be posted”, chưa ghi nhận đã có journal entry.

### 12.5. Tạo và xử lý ngoại lệ

Mỗi ngoại lệ nên có cấu trúc:

~~~text
Đối tượng:
Kết quả quan sát:
Kỳ vọng theo ma trận:
Khóa dữ liệu thực tế:
Access/record/G/L:
Journal entry:
Nguyên nhân tạm thời:
Chủ sở hữu:
Hành động được phép:
Bằng chứng cần đọc lại:
Tiêu chí đóng:
~~~

Phân loại nguyên nhân trước khi sửa:

- Dữ liệu chủ thiếu/sai.
- Dữ liệu không được truyền vào billing.
- Procedure/access/table/record sai hoặc thiếu.
- G/L master/company code/trạng thái FI không phù hợp.
- Kỳ, quyền, validation hoặc CO assignment lỗi.
- Billing type/account key không thuộc luồng đã giả định.
- Chứng từ lịch sử cần điều chỉnh, không chỉ sửa cấu hình tương lai.

### 12.6. Kiểm thử hồi quy

Sau một thay đổi, chạy ít nhất:

1. Tổ hợp cần sửa, xác nhận account expected.
2. Tổ hợp trước đó đã đúng, bảo đảm không đổi.
3. Payer/material group khác, kiểm tra access ưu tiên.
4. Credit/debit memo nếu cùng procedure.
5. Trường hợp không có record, xác nhận phản ứng là lỗi hoặc fallback theo requirement.
6. Posting/release trong môi trường kiểm thử và đọc journal entry.

Không chỉ kiểm tra invoice đầu tiên. Một access quá rộng có thể làm nhiều nhóm khác đổi tài khoản mà không phát hiện nếu chỉ test một case.

## 13. Ca kiểm chứng đầy đủ: doanh thu, giảm trừ và phụ phí

### 13.1. Dữ kiện độc lập

Ca F độc lập với tất cả tình huống trước. Dùng các nhãn sau để tính và dự đoán; không coi là giao dịch đã chạy.

| Thành phần | Giả định |
|---|---|
| Company code | C300 |
| Chart of accounts | ZC03 |
| Sales organization | S300 |
| Payer | PAY-F; khác sold-to SOLD-F |
| Account assignment group payer trên billing | ZD |
| Billing | INV-F |
| Currency | VND; không xét chuyển đổi tiền tệ |
| Thuế | Không xét trong bài; không phải kết luận về thuế thực tế |
| Payment/clearing | Chưa có |
| Conditions | Active, không statistical, không accrual |
| Posting | Giảm trừ được hạch toán riêng theo giả định ca |
| G/L/CO/FI | Tài khoản đã được FI duyệt và dùng được; kỳ mở, quyền/assignment hợp lệ |

INV-F có hai item:

| Dữ kiện | Item 10 | Item 20 |
|---|---|---|
| Material | GOOD-F | SERV-F |
| Material account assignment group | ZT | ZS |
| Quantity/đơn vị | 20 EA | 4 H |
| Đơn giá | 300.000 VND/EA | 750.000 VND/H |
| Khoản doanh thu trước giảm trừ | 6.000.000 | 3.000.000 |
| Giảm trừ | 600.000 | 150.000 |
| Phụ phí tính cho khách | 300.000 | 0 |
| Net value phải tính | Chưa cho; người học tự tính | Chưa cho; người học tự tính |

Condition type doanh thu giả định ZPR0 dùng account key ERL. Condition giảm trừ ZD01 dùng key ZDS. Condition phụ phí ZF01 dùng key ZFR. Key được gán cho dòng trong pricing procedure giả định ZP-F. Các tên Z chỉ là lựa chọn của bài.

### 13.2. Quy tắc tra cứu giả định

Procedure và type của ca đã được thiết lập để dùng access sequence ZAF. Mỗi khoản dùng dữ liệu billing tương ứng; tìm tuần tự và dừng tại record đầu tiên khớp.

| Access | Trường khóa của ca | Mục đích |
|---|---|---|
| A1 | Chart + sales org + payer group + material group + account key | Phân biệt đầy đủ hai nhóm |
| A2 | Chart + sales org + material group + account key | Cho phép quy tắc không phân biệt payer trong trường hợp được duyệt |
| A3 | Chart + sales org + account key | Chỉ dùng khoản được phê duyệt áp dụng chung |

Bảng record đầy đủ cho ca:

| Record | Access | Chart | Sales org | Payer group | Material group | Key | G/L |
|---|---|---|---|---|---|---|---|
| R1 | A1 | ZC03 | S300 | ZD | ZT | ERL | 410100 |
| R2 | A1 | ZC03 | S300 | ZD | ZS | ERL | 420100 |
| R3 | A1 | ZC03 | S300 | ZD | ZT | ZDS | 419100 |
| R4 | A1 | ZC03 | S300 | ZD | ZS | ZDS | 429100 |
| R5 | A3 | ZC03 | S300 | Không thuộc khóa | Không thuộc khóa | ZFR | 430500 |

Không có record A2 trong ca. “Không thuộc khóa” không phải một giá trị trống để wildcard; hai trường đó không tham gia A3. Không có record ERL hoặc ZDS chung ở A3.

Ý nghĩa G/L giả định:

| G/L | Ý nghĩa đã duyệt |
|---|---|
| 410100 | Doanh thu hàng thương mại trước giảm trừ |
| 420100 | Doanh thu dịch vụ trước giảm trừ |
| 419100 | Giảm trừ hàng thương mại |
| 429100 | Giảm trừ dịch vụ |
| 430500 | Doanh thu phụ phí vận chuyển tính cho khách |
| 131000 | Reconciliation account phải thu của PAY-F theo thiết kế FI |

430500 là doanh thu phụ phí trong ca, không phải chi phí hóa đơn carrier. Không bù trực tiếp hai khoản đó khi chưa có quy trình và chứng từ khác.

### 13.3. Tự dự đoán trước khi nhìn kết quả

Với từng item và khoản:

1. Ghi bộ khóa A1.
2. Tìm R1–R4 và xem có khớp đủ không.
3. Nếu không có, đi tiếp A2 rồi A3 theo đúng trường của access.
4. Ghi G/L, amount và chiều debit/credit dự kiến.
5. Tính phải thu, tổng debit và tổng credit.
6. Kiểm tra cả tài khoản và số tiền, không chỉ cân bằng.

Dừng ở đây nếu muốn dùng ca làm bài thực hành. Các kết quả ngay bên dưới là phần tự đối chiếu.

### 13.4. Kết quả tra cứu mong đợi

| Khoản | Khóa phân biệt | Access/record | G/L | Amount | Chiều theo ca invoice |
|---|---|---|---|---|---|
| Item 10, doanh thu | ZD/ZT/ERL | A1/R1 | 410100 | 6.000.000 | Credit |
| Item 20, doanh thu | ZD/ZS/ERL | A1/R2 | 420100 | 3.000.000 | Credit |
| Item 10, giảm trừ | ZD/ZT/ZDS | A1/R3 | 419100 | 600.000 | Debit |
| Item 20, giảm trừ | ZD/ZS/ZDS | A1/R4 | 429100 | 150.000 | Debit |
| Item 10, phụ phí | ZFR; chart/sales org đúng | A3/R5 | 430500 | 300.000 | Credit |

Phụ phí đi qua A1 không có record, A2 không có record, A3 khớp R5. Không cần tạo thêm record ZFR cho từng nhóm chỉ vì doanh thu chính đang dùng A1, nếu requirement đã duyệt cho phép phụ phí chung.

Giảm trừ không dùng R1/R2 vì account key khác. Dù cùng payer và material, record ERL không thay thế record ZDS.

### 13.5. Tính giá trị và journal entry dự kiến

~~~text
Item 10 net = 6.000.000 – 600.000 + 300.000
            = 5.700.000 VND

Item 20 net = 3.000.000 – 150.000
            = 2.850.000 VND

Tổng phải thu = 5.700.000 + 2.850.000
              = 8.550.000 VND

Doanh thu trước giảm trừ và phụ phí
  = 6.000.000 + 3.000.000
  = 9.000.000 VND

Giảm trừ tổng = 600.000 + 150.000
              = 750.000 VND

Giá trị ròng theo phạm vi ca
  = 9.000.000 – 750.000 + 300.000
  = 8.550.000 VND
~~~

Bút toán ở mức tổng hợp để đối chiếu:

| Dòng | Debit | Credit |
|---|---:|---:|
| Customer PAY-F; phản ánh qua reconciliation 131000 | 8.550.000 | 0 |
| 419100 – giảm trừ hàng thương mại | 600.000 | 0 |
| 429100 – giảm trừ dịch vụ | 150.000 | 0 |
| 410100 – doanh thu hàng thương mại | 0 | 6.000.000 |
| 420100 – doanh thu dịch vụ | 0 | 3.000.000 |
| 430500 – phụ phí vận chuyển | 0 | 300.000 |
| Tổng | 9.300.000 | 9.300.000 |

Số dòng hiển thị thực tế có thể khác do tách/gộp và các chiều account assignment. Bảng không khẳng định journal entry phải có đúng sáu dòng. Khi đọc FI, tổng hợp theo G/L, currency và phạm vi phù hợp, đồng thời vẫn giữ khả năng truy về item.

Không post trực tiếp 8.550.000 vào 131000 để thay billing. Trong ca, đây là dòng khách hàng của giao dịch, có quan hệ sổ phụ và chứng từ gốc.

### 13.6. Tiêm lỗi độc lập để hiểu khả năng phát hiện

Mỗi biến thể dưới đây bắt đầu lại từ dữ kiện gốc; không cộng dồn lỗi.

**Biến thể F1 — R2 bị thiếu.** Với item 20 doanh thu ERL, A1 không có record, A2/A3 cũng không có record ERL. Theo logic ca, không tìm được G/L cho khoản đó; cần sửa record đúng phạm vi sau khi xác nhận ma trận. Không thêm ERL chung cho mọi material group chỉ để giải quyết nhanh.

**Biến thể F2 — nhóm vật tư item 20 sai thành ZT.** A1/R1 khớp, doanh thu dịch vụ 3.000.000 đi vào 410100; A1/R3 cũng có thể khiến giảm trừ dịch vụ 150.000 đi vào 419100 theo dữ liệu sai đó. Posting có thể không lỗi nhưng cả phân loại doanh thu và giảm trừ sai.

**Biến thể F3 — R4 trỏ nhầm 420100.** Group và key đúng, nhưng debit giảm trừ dịch vụ 150.000 đi vào tài khoản doanh thu dịch vụ. Tổng journal entry vẫn cân bằng 9.300.000 mỗi bên, net phải thu vẫn 8.550.000, nhưng doanh thu trước giảm trừ và báo cáo phân loại sai. Đây là lý do cần kiểm tra G/L từng khoản.

**Biến thể F4 — R5 đúng nhưng 430500 bị chặn.** Analysis tìm được G/L, còn posting FI thất bại. Cần FI xác định lý do chặn; không đổi R5 sang một tài khoản khác chưa được duyệt.

**Biến thể F5 — sold-to group là ZE còn payer group là ZD.** Ca dùng payer group trên billing. Không thay ZD bằng ZE trong phép dự đoán chỉ vì người kiểm tra biết sold-to. Đọc đúng partner và khóa thực tế.

### 13.7. Báo cáo kết quả ca

Mẫu kết luận khi ca thực sự được chạy và đạt:

> INV-F đã được đối chiếu theo ZC03/S300 và payer group ZD. Doanh thu hàng hóa/dịch vụ dùng R1/R2, giảm trừ dùng R3/R4, phụ phí dùng A3/R5. Journal entry phản ánh phải thu 8.550.000 VND, các G/L và amount đúng ma trận; tổng debit/credit 9.300.000 VND. Chưa có thanh toán hoặc clearing.

Trong bài hiện tại, chỉ ghi “kết quả dự kiến” vì chưa thực hiện trên SAP. Không biến một bảng tính giả định thành bằng chứng đã posting.

## 14. Phạm vi đặc biệt và những điều không nên suy diễn

### 14.1. Billing type ảnh hưởng luồng nhưng không tự là mọi khóa

Billing type có thể ảnh hưởng procedure, tính chất chứng từ và các thiết lập chuyển FI. Tuy nhiên, yêu cầu “F2 vào tài khoản này, L2 vào tài khoản kia” cần kiểm tra liệu billing type có nằm trong key combination đang dùng hoặc có được đưa vào logic mở rộng hay không.

Không tự tạo hai record giống hệt khóa rồi mong hệ thống phân biệt theo billing type ngoài khóa. Nếu cần thêm chiều, thiết kế phải thay table/access/field propagation tương ứng và có test.

SAP đưa ví dụ dùng custom field để phân biệt billing type trong revenue account determination của phạm vi được dẫn. Các bước cần đưa field vào field catalog/table, access sequence và dữ liệu billing đúng cách. Vì vậy, chỉ thêm một cột vào bảng thiết kế không đủ để hệ thống thực sự phân biệt. [SAP Help – Extensibility for Revenue Account Determination](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/7b24a64d9d0941bda1afa753263d9e39/b2ab113731bc4f57b86c5c6fd31a35af.html?locale=en-US&state=PRODUCTION&version=2025.001)

### 14.2. Profit center và profitability segment

Hai billing item có thể cùng revenue G/L nhưng khác profit center hoặc profitability segment. Hai dòng có thể khác revenue G/L nhưng cùng profit center. Đây là các chiều kiểm tra khác nhau.

Không giải quyết mọi yêu cầu báo cáo bằng cách tạo thêm G/L. Trước hết xác định nhu cầu là phân loại kế toán hay phân tích theo chiều quản trị và xem mô hình FI/CO được thiết kế thế nào.

Nếu amount/G/L đúng nhưng assignment sai, ghi lỗi assignment. Không sửa account assignment group của material chỉ để ép profit center khi field đó không phải nguồn derivation đúng của hệ thống.

### 14.3. Pro forma và billing chưa liên quan kế toán

Một billing có trạng thái hoàn tất có thể không cần posting FI, ví dụ pro forma theo phạm vi ứng dụng được SAP mô tả. Không coi thiếu journal entry là lỗi revenue account determination trước khi kiểm tra accounting relevance. [SAP Help – Functional Details: Manage Billing Documents – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html?locale=en-US&q=Change+Billing+documents)

Cũng không dự đoán doanh thu từ PDF invoice preview. Phải đọc billing type/relevance, status và journal entry theo phạm vi thực tế.

### 14.4. Hủy và sửa chứng từ đã posted

Khi đã hạch toán sai tài khoản, có thể cần billing cancellation/rebilling hoặc phương án FI điều chỉnh theo quyết định nghiệp vụ và thiết kế. Chọn cách nào phải xem trạng thái, kỳ, chứng từ tiếp theo và tác động đến thuế, customer open item, doanh thu và báo cáo.

SAP mô tả việc hủy billing có thể tạo chứng từ hủy và bút toán đối ứng khi được posted; chứng từ nguồn có thể mở lại cho billing. Không áp một thao tác sửa tài khoản đơn lẻ cho mọi trường hợp đã hạch toán. [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output)

Trước một lần release/retry sau lỗi hoặc timeout, đọc trạng thái đích để chắc chưa có kết quả thành công. Tránh tạo billing mới hoặc journal entry thủ công vì thiếu thông báo phản hồi.

## 15. Bài tập độc lập

Mỗi bài có dữ liệu riêng. Không cộng số tiền hoặc dùng record của bài khác nếu đề không nói rõ. Viết lời giải trước khi đọc phần tự đối chiếu.

### Bài 1 — Nhận diện trường và nguồn dữ liệu

Billing INV-G có sold-to SOL-G và payer PAY-G. Account assignment group của sold-to là ZE, của payer trên billing là ZD. Item dùng material MAT-G, material group thương mại là MG10, material account assignment group trên billing là ZS; valuation class là 3100.

Record revenue cần customer account assignment group và material account assignment group.

Yêu cầu:

1. Chọn hai giá trị group dùng trong phép dự đoán của ca.
2. Giải thích vì sao không lấy ZE/MG10 hoặc ZE/3100.
3. Nếu master hiện tại của MAT-G đã đổi sang ZT sau khi billing được tạo, người kiểm tra cần đọc thêm gì?

### Bài 2 — Chọn record theo thứ tự access

Giả định sequence ZB1 dừng ở record đầu tiên khớp:

| Access | Trường |
|---|---|
| A1 | Chart + sales org + customer group + material group + key |
| A2 | Chart + sales org + material group + key |
| A3 | Chart + sales org + key |

Record:

| Record | Access | Chart | Sales org | Customer group | Material group | Key | G/L |
|---|---|---|---|---|---|---|---|
| R1 | A1 | ZH01 | H100 | ZD | ZT | ERL | 510100 |
| R2 | A2 | ZH01 | H100 | Không thuộc khóa | ZT | ERL | 519000 |
| R3 | A3 | ZH01 | H100 | Không thuộc khóa | Không thuộc khóa | ZFR | 530100 |

Các khoản billing:

- Item 10: ZH01/H100/ZD/ZT/ERL, 4.000.000 VND.
- Item 20: ZH01/H100/ZE/ZT/ERL, 2.000.000 VND.
- Phụ phí item 10: ZH01/H100/ZD/ZT/ZFR, 200.000 VND.

Yêu cầu:

1. Xác định access, record và G/L của từng khoản.
2. Requirement nói doanh thu ZE/ZT phải vào 510200. Item 20 có đúng requirement không?
3. Nêu thay đổi hẹp nhất cần xem xét để sửa tương lai và một việc phải làm với chứng từ đã posted.

### Bài 3 — Tính bút toán và phân loại

Ca J dùng một invoice không thuế, không ngoại tệ và posting giảm trừ riêng theo thiết kế:

- Doanh thu hàng hóa 7.500.000 VND → 610100.
- Doanh thu dịch vụ 2.400.000 VND → 620100.
- Giảm trừ hàng hóa 500.000 VND → 619100.
- Giảm trừ dịch vụ 120.000 VND → 629100.
- Phụ phí tính cho khách 220.000 VND → 630100.
- Chưa có thanh toán.

Yêu cầu:

1. Tính phải thu.
2. Lập bảng debit/credit tổng hợp.
3. Tổng debit và credit bằng bao nhiêu?
4. Nếu 120.000 VND được debit nhầm vào 620100, phải thu và tính cân bằng có phát hiện được lỗi không?
5. Cần đối chiếu gì để phát hiện lỗi đó?

### Bài 4 — Phân biệt account determination và posting

Bốn trạng thái độc lập:

| Ca | Quan sát |
|---|---|
| K1 | Payer group trống trên billing; analysis chưa tìm được account |
| K2 | Nhóm đúng, không access nào tìm được record |
| K3 | Analysis tìm được 710100; journal entry chưa tạo vì G/L bị chặn |
| K4 | Journal entry đã posted vào 719900 nhưng ma trận yêu cầu 710200 |

Yêu cầu:

1. Phân loại vấn đề của từng ca.
2. Nêu chủ sở hữu cần phối hợp và bước đọc lại sau sửa.
3. Có nên thêm record G/L tổng quát cho cả bốn ca để tránh lỗi không?

### Bài 5 — Thay đổi master và chứng từ lịch sử

Ngày 10/01, INV-L đã posted doanh thu 5.000.000 VND vào 810100 dựa trên material group ZT trên billing. Ngày 12/01, master data được sửa thành ZS; ma trận đúng yêu cầu ZS vào 820100. Ngày 13/01, người kiểm tra thấy master đã đúng và muốn đóng lỗi INV-L.

Giả định không có cancellation, rebilling hoặc FI adjustment nào được tạo.

Yêu cầu:

1. G/L đã posted của INV-L có tự đổi thành 820100 từ dữ kiện trên không?
2. Cần tách hai phạm vi sửa nào?
3. Cần những chứng từ/bằng chứng nào trước khi đóng lỗi lịch sử?

### Bài 6 — Các giới hạn của một kết luận

Với từng phát biểu, chỉ ra thông tin cần bổ sung:

1. “Pricing net value đúng nên revenue G/L chắc chắn đúng.”
2. “Account key ERL có record nên mọi discount cũng sẽ post được.”
3. “POD confirmed nên revenue recognition đúng kỳ.”
4. “Account determination analysis có 910100 nên billing đã hạch toán.”
5. “Statistical condition luôn không tạo posting.”
6. “Billing Completed mà không có journal entry chắc là lỗi.”
7. “Cùng G/L nghĩa là cùng profit center.”
8. “Đã sửa record ở test nên production chắc đã dùng record mới.”

## 16. Hướng dẫn tự đối chiếu

### Đáp án bài 1

Theo dữ kiện ca, dùng **ZD** của payer trên billing và **ZS** của material account assignment group trên billing.

ZE thuộc sold-to, không phải payer group được yêu cầu. MG10 là material group theo phân loại khác; 3100 là valuation class, không phải material account assignment group của phép tìm doanh thu.

Nếu master hiện tại đã đổi, cần xem dữ liệu trên billing, analysis ở thời điểm kiểm tra, journal entry và lịch sử thay đổi liên quan. Không giả định billing cũ đã tự dùng giá trị mới.

### Đáp án bài 2

| Khoản | Kết quả |
|---|---|
| Item 10 ERL | A1/R1 → 510100 |
| Item 20 ERL | A1 không có record cho ZE; A2/R2 → 519000 |
| Phụ phí ZFR | A1/A2 không có record ZFR; A3/R3 → 530100 |

Item 20 khớp kỹ thuật nhưng sai requirement 510200.

Thay đổi cần xem xét là record A1 cho ZH01/H100/ZE/ZT/ERL → 510200, sau khi FI/SD xác nhận và test. Không sửa R2 thành 510200 nếu R2 đang được dùng hợp lệ cho các nhóm khác.

Với chứng từ đã posted, xác định tập ảnh hưởng, G/L/amount/kỳ thực tế và phương án điều chỉnh được phê duyệt. Record mới không tự thay journal entry cũ.

### Đáp án bài 3

~~~text
Doanh thu trước giảm trừ = 7.500.000 + 2.400.000
                         = 9.900.000

Giảm trừ = 500.000 + 120.000 = 620.000

Phải thu = 9.900.000 – 620.000 + 220.000
         = 9.500.000 VND

Tổng credit = 7.500.000 + 2.400.000 + 220.000
             = 10.120.000 VND

Tổng debit = 9.500.000 + 500.000 + 120.000
            = 10.120.000 VND
~~~

| Dòng | Debit | Credit |
|---|---:|---:|
| Customer AR theo thiết kế ca | 9.500.000 | 0 |
| 619100 | 500.000 | 0 |
| 629100 | 120.000 | 0 |
| 610100 | 0 | 7.500.000 |
| 620100 | 0 | 2.400.000 |
| 630100 | 0 | 220.000 |
| Tổng | 10.120.000 | 10.120.000 |

Nếu debit 120.000 nhầm vào 620100, amount phải thu vẫn 9.500.000 và tổng vẫn cân bằng. Cần đối chiếu account key/record của giảm trừ dịch vụ và G/L thực tế. Khi đó 629100 thiếu debit 120.000, còn 620100 bị giảm trực tiếp. Sai phân loại không được phát hiện chỉ bằng tổng net.

### Đáp án bài 4

| Ca | Phân loại | Chủ sở hữu và xác minh tiếp |
|---|---|---|
| K1 | Thiếu dữ liệu khóa trên billing | Chủ master/interface và SD; kiểm tra nguồn, cập nhật đúng quy trình, đọc lại group/analysis |
| K2 | Không tìm thấy record với khóa đúng | SD configuration phối hợp FI; kiểm tra sequence/table/record, chạy analysis và posting test |
| K3 | Đã xác định account, lỗi điều kiện FI | FI kiểm tra account block; sau xử lý đọc billing status và journal entry |
| K4 | Posting thành công nhưng sai tài khoản theo requirement | SD/FI kiểm tra dữ liệu và record đã chọn; sửa tương lai và xử lý lịch sử |

Không thêm record chung cho cả bốn. Nó có thể che dữ liệu thiếu, không giải quyết account block và làm tăng số giao dịch vào tài khoản không phù hợp.

### Đáp án bài 5

Không có bằng chứng INV-L tự đổi. Theo dữ kiện, journal entry vẫn ở 810100 vì chưa có chứng từ điều chỉnh.

Tách:

1. **Tương lai:** master và record đúng; test billing mới dùng ZS và 820100.
2. **Lịch sử:** xác định INV-L và các chứng từ ảnh hưởng; đánh giá điều chỉnh theo quy trình.

Trước khi đóng lỗi lịch sử, cần journal entry gốc, quyết định phương án điều chỉnh, chứng từ hủy/tạo lại hoặc FI adjustment thực sự được phép, cùng đối chiếu amount/G/L/kỳ và quan hệ chứng từ. Nếu quyết định không điều chỉnh, cần quyết định được phê duyệt và ghi rõ lý do, không ghi “đã chuyển sang 820100”.

### Đáp án bài 6

1. Cần phân tích account determination và đối chiếu G/L thực tế; pricing đúng chỉ chứng minh một phần.
2. Cần account key của discount, record tương ứng và relevance của condition.
3. Cần chính sách và thiết kế revenue recognition; POD không tự giải quyết câu hỏi kỳ doanh thu.
4. Cần billing status và journal entry; analysis chưa phải kết quả posting.
5. Cần kiểm tra statistical condition có thuộc cơ chế posting riêng, như extension ledger, hay không.
6. Cần accounting relevance và billing type; pro forma có thể không cần journal entry.
7. Cần account assignment thực tế; G/L và profit center là hai chiều khác nhau.
8. Cần trạng thái triển khai và dữ liệu đích; test và production có thể khác record, master hoặc account status.

## 17. Mẫu hồ sơ kết quả và tiêu chí hoàn tất

### 17.1. Ma trận evidence cho một khoản billing

| Kết luận | Bằng chứng cần có |
|---|---|
| Đúng khóa đầu vào | Company code/chart/sales org, payer group, material group, key trên billing/analysis |
| Đúng logic tìm tài khoản | Procedure/type/access/table, record được chọn và các access trước đó nếu cần |
| Đúng requirement | Ma trận đã duyệt nêu G/L expected cho tổ hợp đó |
| Tài khoản dùng được | G/L/company code và các điều kiện FI/CO liên quan |
| Đã posting | Billing status và journal entry thực tế |
| Đúng amount và dấu | Pricing/amount, debit-credit và currency đối chiếu |
| Đúng phân loại | G/L từng khoản và assignment đúng thiết kế |
| Đã sửa lịch sử | Chứng từ/quyết định điều chỉnh có quan hệ với giao dịch gốc |
| Không làm sai luồng khác | Kết quả hồi quy theo phạm vi ảnh hưởng |

Một khoản đạt logic tìm tài khoản nhưng chưa có journal entry thì ghi “analysis đạt, posting chưa xác minh”. Một khoản đã posted sai G/L thì ghi “posting thành công, phân loại không đạt”. Không ép tất cả thành một ô Pass/Fail mất nguyên nhân.

### 17.2. Mẫu phiếu kiểm tra

~~~text
SYSTEM / CLIENT / RELEASE:
NGƯỜI KIỂM TRA SD:
NGƯỜI ĐỐI CHIẾU FI:
THỜI ĐIỂM KIỂM TRA:

BILLING / ITEM / TYPE:
COMPANY CODE / CHART:
SALES ORGANIZATION:
PAYER / SOLD-TO NẾU KHÁC:
CUSTOMER ACCOUNT ASSIGNMENT GROUP:
MATERIAL:
MATERIAL ACCOUNT ASSIGNMENT GROUP:

PRICING PROCEDURE / CONDITION LINE:
CONDITION TYPE / ACTIVE / STATISTICAL:
ACCOUNT KEY:
AMOUNT / CURRENCY / DẤU:

PROCEDURE / ACCOUNT DETERMINATION TYPE:
ACCESS SEQUENCE:
ACCESS / TABLE ĐÃ THỬ:
RECORD ĐƯỢC CHỌN:
G/L TÌM ĐƯỢC:
G/L EXPECTED VÀ THAM CHIẾU MA TRẬN:

BILLING STATUS:
JOURNAL ENTRY / COMPANY CODE / NĂM:
G/L VÀ AMOUNT THỰC TẾ:
ASSIGNMENT FI/CO LIÊN QUAN:
CHÊNH LỆCH:

NGUYÊN NHÂN:
CHỦ SỞ HỮU:
THAY ĐỔI TƯƠNG LAI:
XỬ LÝ LỊCH SỬ:
BẰNG CHỨNG ĐỌC LẠI:
KẾT QUẢ HỒI QUY:
TIÊU CHÍ ĐÓNG / TRẠNG THÁI:
~~~

### 17.3. Cách viết kết luận có thể kiểm tra lại

Kết luận nên nêu đối tượng, kết quả và giới hạn.

Ví dụ khi chưa posted:

> INV-X/item 20 có khóa payer ZD, material ZS và ERL. Analysis tìm được 420100, đúng ma trận. Billing chưa chuyển FI vì tài khoản bị chặn trong company code cần dùng. FI chịu trách nhiệm xác định nguyên nhân chặn; chưa có bằng chứng journal entry.

Ví dụ khi chọn record chung sai:

> INV-Y đã posted 15.000.000 VND vào 439900 qua access chung vì thiếu record chi tiết cho ZE/ZT. Requirement yêu cầu 430200. Cần bổ sung record đúng phạm vi và xử lý tập chứng từ lịch sử; trạng thái posted không được dùng làm tiêu chí đóng lỗi phân loại.

Ví dụ khi hoàn tất kiểm chứng:

> INV-Z đã được đối chiếu từ khóa billing đến access/record và journal entry. G/L, amount, dấu, currency và assignment trong phạm vi kiểm tra đúng ma trận. Kết quả hồi quy của các nhóm liên quan đạt; các chứng từ lịch sử trong phạm vi ảnh hưởng đã có quyết định và bằng chứng xử lý.

Trong mọi trường hợp, phép xác định tài khoản phải giải thích được từ dữ liệu đầu vào đến kết quả kế toán. Khi một mắt xích chưa được xác minh, ghi rõ điều còn thiếu và chủ sở hữu; không dùng một tổng tiền đúng hoặc một thông báo thành công để thay thế toàn bộ chuỗi bằng chứng.
