# Điều kiện giá, dữ liệu thuế, điều khoản thanh toán và thông tin ngân hàng

## 1. Bốn nhóm dữ liệu nối giao dịch thương mại với kế toán và thanh toán

Một chứng từ có thể đúng vật tư và đối tác nhưng vẫn sai giá trị hoặc không thanh toán được. Nguyên nhân có thể nằm ở bản ghi giá hết hiệu lực, phân loại thuế không phù hợp, ngày cơ sở tính hạn khác dự kiến hoặc thông tin ngân hàng chưa được lựa chọn đúng.

Bốn nhóm dữ liệu trong bài tham gia các giai đoạn khác nhau:

- Điều kiện giá xác định các thành phần giá, chiết khấu, phụ phí và giá trị liên quan.
- Dữ liệu thuế cung cấp đầu vào để xác định và ghi nhận thuế trong ngữ cảnh nghiệp vụ.
- Điều khoản thanh toán xác định thời hạn và điều kiện chiết khấu thanh toán cùng ngày cơ sở.
- Thông tin ngân hàng phục vụ xác định các bên và tài khoản trong quy trình thu hoặc trả tiền.

Trong **SAP_FUNCTIONAL**, cần nối những dữ liệu này với mua hàng, bán hàng, logistics, tài chính và kiểm soát chi phí; sản xuất cũng có thể sử dụng vật tư và chi phí đi từ các giao dịch đó. Mục tiêu là đối chiếu dữ liệu chủ, chứng từ và bút toán, xác định chính xác nơi sai lệch thay vì chỉ sửa tổng tiền cuối cùng.

Sau bài này, người học có thể phân loại dữ liệu, kiểm tra phạm vi và hiệu lực, tính kết quả của một tình huống mẫu và thiết kế bằng chứng xuyên từ điều kiện thương mại đến khoản phải thu hoặc phải trả.

## 2. Phân biệt cấu hình, dữ liệu chủ và dữ liệu chứng từ

| Nhóm | Cấu hình quy tắc | Dữ liệu được duy trì để sử dụng | Giá trị cần kiểm tra trên giao dịch |
|---|---|---|---|
| Giá | Loại điều kiện, trình tự tính, cách tìm và yêu cầu áp dụng | Bản ghi điều kiện theo khóa và hiệu lực | Giá, đơn vị, cơ sở tính, điều kiện có tác động hay không |
| Thuế | Thủ tục và quy tắc xác định, mã và tài khoản theo phạm vi | Định danh thuế, phân loại đối tác/vật tư, dữ liệu thuế phù hợp | Mã hoặc điều kiện, cơ sở tính, tỷ lệ, số thuế và tài khoản |
| Điều khoản thanh toán | Định nghĩa ngày, tỷ lệ chiết khấu và quy tắc liên quan | Giá trị mặc định theo đối tác và phạm vi tổ chức | Điều khoản thực tế, baseline date, hạn chiết khấu và hạn thuần |
| Ngân hàng | Quy tắc phương thức, lựa chọn và xử lý thanh toán | Bank master, tài khoản đối tác, dữ liệu ngân hàng của doanh nghiệp | Tài khoản được chọn, tiền tệ, phương thức, trạng thái và đầu ra |

Một mã điều khoản thanh toán là kết quả cấu hình; việc gán mã đó cho supplier là dữ liệu chủ; mã và ngày cơ sở trên hóa đơn là dữ liệu giao dịch. Nếu ba lớp khác nhau, phải xác định nguồn và thời điểm lấy dữ liệu trước khi sửa.

Không giả định thay đổi dữ liệu chủ sẽ tự sửa mọi chứng từ đã có. Từng quy trình có cơ chế sao chép, xác định lại hoặc lấy dữ liệu tại thời điểm xử lý riêng. Cần kiểm tra hành vi thực tế theo ứng dụng và release.

## 3. Điều kiện giá: từ quy tắc tìm đến bản ghi được áp dụng

### 3.1. Những thành phần cần nhận diện

Trong mô hình condition technique phù hợp, các thành phần như pricing procedure, condition type, access sequence, condition table và condition record phối hợp để xác định giá. Không phải mọi điều kiện đều có cùng cách lấy giá hoặc cùng tác động lên giá trị cuối. [SAP Help — Example of Pricing Process](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/50ce78a27e4546c3914360f1b17961e2.html?locale=en-US&state=PRODUCTION&version=2608.500).

| Thành phần | Cách hiểu thực hành |
|---|---|
| Pricing procedure | Trình tự và quan hệ giữa các thành phần tính giá |
| Condition type | Ý nghĩa của một thành phần, ví dụ giá cơ sở hoặc chiết khấu |
| Access sequence | Cách tìm dữ liệu theo các khóa khi loại điều kiện sử dụng cơ chế đó |
| Condition table | Tổ hợp trường làm khóa tìm bản ghi |
| Condition record | Giá trị, tiền tệ, đơn vị, hiệu lực và dữ liệu cụ thể |

Tạo một bản ghi có giá 100.000 chưa chứng minh giao dịch sẽ lấy nó. Khóa có thể không khớp, ngày không nằm trong hiệu lực, điều kiện chưa đáp ứng yêu cầu hoặc một bản ghi khác được ưu tiên theo thiết kế.

### 3.2. Khóa và phạm vi tổ chức

Tùy ứng dụng và cấu hình, khóa điều kiện có thể bao gồm tổ chức bán hoặc mua, kênh, khách hàng, nhà cung cấp, vật tư và các trường khác. Không mặc định mọi bản ghi giá có cùng khóa.

Ví dụ, giá dành riêng cho khách A/vật tư M có thể khác giá chung của M. Khi điều tra, cần xem bản ghi nào thực tế được tìm và áp dụng, không chỉ mở bản ghi mà người dùng mong muốn hệ thống sử dụng.

Giá mua và giá bán cũng không phải một kho dữ liệu duy nhất có thể thay thế cho nhau. Cần xác định ứng dụng, nguồn và cơ chế giá trong quy trình đang xét.

### 3.3. Hiệu lực, ngày xác định giá và thang giá

Bản ghi có thể có khoảng hiệu lực và thang giá theo lượng hoặc giá trị trong phạm vi được hỗ trợ. SAP có ứng dụng duy trì các nội dung này cho giá bán. [SAP Help — Manage Prices: Sales](https://help.sap.com/docs/r/a376cd9ea00d476b96f18dea1247e6a5/latest/en-US/b2a4b6024aa54e30af5a523ff62f43bc.html).

Khi kiểm tra, cần ghi:

- Ngày xác định giá thực tế, không chỉ ngày người dùng mở ứng dụng.
- Lượng hoặc giá trị dùng làm cơ sở chọn thang.
- Thang áp dụng cho toàn bộ lượng hay cách tính khác theo thiết kế.
- Tiền tệ, đơn vị tính và price unit.
- Dữ liệu mới có chồng hoặc điều chỉnh khoảng hiệu lực của bản ghi cũ không.

Một giá 1.000.000 VND cho 100 đơn vị tương đương 10.000 VND cho 1 đơn vị trong phép tính đơn giản; không được nhân 1.000.000 với lượng như giá đơn vị nếu chưa xét price unit.

### 3.4. Điều kiện có thể không tác động vào tổng tiền

Một điều kiện có thể được dùng cho mục đích thống kê hoặc không được áp dụng do điều kiện loại trừ, yêu cầu hay trạng thái. Một giá trị hiện trên màn hình chưa chứng minh nó được cộng hoặc trừ vào khoản phải thu.

Bằng chứng tốt cần có trình tự tính, cơ sở, tỷ lệ/số tiền, trạng thái áp dụng và tổng kết quả. Không sửa tay tổng giá để che nguyên nhân điều kiện không được tìm.

## 4. Dữ liệu thuế: đừng nhầm định danh, phân loại và kết quả tính

### 4.1. Các lớp dữ liệu có ý nghĩa khác nhau

| Khái niệm | Ý nghĩa |
|---|---|
| Số định danh thuế của đối tác | Thông tin nhận diện hoặc đăng ký theo phạm vi quốc gia/loại định danh |
| Phân loại thuế của đối tác hoặc vật tư | Thuộc tính dùng làm đầu vào xác định trong các quy trình áp dụng |
| Tax code, tax category hoặc condition type liên quan | Những thành phần có vai trò khác nhau trong mô hình thuế của ứng dụng |
| Tỷ lệ và cơ sở tính | Dữ liệu dùng để tính số thuế cho giao dịch cụ thể |
| Tài khoản thuế | Nơi giá trị thuế được ghi nhận theo thiết kế kế toán |

Số định danh thuế không phải tỷ lệ thuế. Phân loại thuế “1” cũng không tự có nghĩa là 1%; ý nghĩa của mã phải được đọc theo danh mục và cấu hình tương ứng.

Không coi tax code, tax category và condition type là ba tên gọi của cùng một đối tượng. Luồng xác định thuế của bán hàng, mua hàng và FI có thể sử dụng các lớp dữ liệu khác nhau.

### 4.2. Những đầu vào cần kiểm tra

Tùy quy trình và bản địa hóa, cần xem các yếu tố như đơn vị tổ chức, quốc gia hoặc vùng liên quan, nơi đi/nơi đến, đối tác, vật tư/dịch vụ, ngày hiệu lực, loại giao dịch và điều kiện miễn/giảm nếu có.

SAP mô tả ví dụ xác định thuế đầu ra có sử dụng quốc gia/vùng xuất phát cùng phân loại khách hàng và vật tư. Điều đó không có nghĩa chỉ ba trường này luôn đủ cho mọi kịch bản. [SAP KBA 3308072 — Output Tax Determination](https://userapps.support.sap.com/sap/support/knowledge/en/3308072).

Functional phải phối hợp chủ chính sách thuế và chuyên gia bản địa hóa để xác nhận quy tắc cho dự án thực tế. Các tỷ lệ trong bài chỉ là dữ kiện học tập; không dùng chúng như kết luận về quy định thuế của một quốc gia hoặc một ngày cụ thể.

### 4.3. Kiểm tra cơ sở tính và hạch toán

Cần biết giá đã gồm thuế hay chưa; chiết khấu hoặc phụ phí có ảnh hưởng cơ sở thuế không; thuế đầu vào có được khấu trừ hay có phần được vốn hóa/ghi chi phí theo thiết kế; quy tắc làm tròn áp dụng ở dòng hay tổng.

Không chỉ so tỷ lệ. Cùng tỷ lệ 10% nhưng cơ sở khác nhau sẽ tạo số tiền khác nhau. Cũng cần kiểm tra mã/tài khoản và cách biểu diễn trong chứng từ kế toán.

Nếu số thuế đúng nhưng tài khoản sai, vấn đề chưa được giải quyết. Nếu đối tác có số định danh đúng nhưng dữ liệu phân loại sai, vẫn có thể dẫn đến kết quả xác định không phù hợp.

## 5. Điều khoản thanh toán: mã điều khoản đi cùng baseline date

### 5.1. Những thành phần tạo ra hạn thanh toán

Điều khoản thanh toán có thể quy định số ngày đến hạn thuần, các mốc chiết khấu thanh toán, tỷ lệ và cách xác định ngày cơ sở. SAP mô tả baseline date là ngày bắt đầu dùng để tính các mốc này. [SAP Learning — Payment Terms and Cash Discounts](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/configuring-payment-terms-and-cash-discounts).

Đừng đồng nhất các khái niệm sau:

- **Chiết khấu giá:** thành phần giá theo thỏa thuận thương mại trong chứng từ.
- **Chiết khấu thanh toán:** điều kiện giảm trừ gắn thời gian thanh toán và quy tắc xử lý.
- **Hạn thuần:** mốc đến hạn theo điều khoản, không phải lệnh ngân hàng đã được thực hiện.

Có điều khoản thanh toán không tự làm giao dịch được thanh toán. Phương thức, trạng thái khoản mục, khóa thanh toán, lịch chạy và các điều kiện khác còn có vai trò riêng.

### 5.2. Nguồn mặc định phụ thuộc quy trình

Điều khoản có thể được duy trì tại phần company code, sales area hoặc purchasing organization của dữ liệu đối tác theo chức năng. Điều khoản được đề xuất cho chứng từ phụ thuộc nơi tạo và quy tắc sao chép.

Vì vậy, nếu đơn mua và hóa đơn có điều khoản khác nhau, cần xác định đường đi dữ liệu, giá trị trên chứng từ nguồn và thay đổi thủ công hoặc xác định lại. Không khẳng định một trường ở BP luôn ghi đè tất cả giá trị khác.

Điều khoản và các ngày thực tế trên dòng công nợ mới là bằng chứng quan trọng khi kiểm tra hạn. SAP Help cũng phân biệt khóa điều khoản, các khoảng chiết khấu và ngày cơ sở trong quan hệ này. [SAP Help — Terms of Payment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/4e4bd953189a424de10000000a174cb4.html).

### 5.3. Không mặc định ngày hóa đơn là baseline date

Ngày cơ sở có thể được đề xuất hoặc điều chỉnh theo thiết kế. Còn có các quy tắc ngày cố định, thêm tháng, giới hạn ngày hoặc trả góp trong những phạm vi hỗ trợ.

Một phát biểu “net 30” chưa đủ nếu chưa biết ngày bắt đầu, cách cộng và các quy tắc bổ sung. Khi viết ca kiểm thử, phải nêu đủ giả định thay vì chỉ ghi một mã điều khoản.

### 5.4. Hạn kế toán khác ngày thực hiện ngân hàng

Ngày đến hạn theo điều khoản và ngày chạy thanh toán hoặc ngày giá trị ngân hàng có thể khác nhau. Lịch làm việc và khả năng thực hiện thanh toán cần được phân tích theo quy trình tương ứng; không tự thay ngày đến hạn trên hóa đơn chỉ vì nó rơi vào cuối tuần.

Khi phát sinh chiết khấu thanh toán, phải kiểm tra cơ sở, thuế liên quan và bút toán theo thiết kế. Không mặc định chiết khấu thương mại và chiết khấu thanh toán dùng cùng tài khoản hoặc cùng cơ sở tính.

## 6. Thông tin ngân hàng: xác định đúng ngân hàng của ai

### 6.1. Ba lớp dữ liệu thường bị nhầm

| Lớp | Đối tượng được mô tả | Ví dụ nội dung |
|---|---|---|
| Bank master | Ngân hàng hoặc đơn vị ngân hàng theo mô hình | Quốc gia, bank key, tên, mã nhận diện liên quan |
| Bank details của BP | Tài khoản của đối tác | Ngân hàng, số tài khoản, chủ tài khoản, ID, hiệu lực hoặc IBAN khi áp dụng |
| House bank và tài khoản của doanh nghiệp | Ngân hàng/tài khoản doanh nghiệp sử dụng để thu trả | House bank ID, account ID, tiền tệ và quan hệ tài khoản theo thiết kế |

Nhập tài khoản supplier không tự tạo tài khoản chi của doanh nghiệp. Ngược lại, có house bank không chứng minh tài khoản thụ hưởng của đối tác đúng.

SAP Learning mô tả house bank ID cùng account ID để biểu diễn tài khoản ngân hàng trong ứng dụng SAP S/4HANA. [SAP Learning — Using Bank Accounts](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s4hana/using-bank-accounts).

### 6.2. Dữ liệu cần xác minh theo ngữ cảnh

Cần kiểm tra đúng đối tác, quốc gia/vùng của ngân hàng, bank key, số tài khoản, chủ tài khoản và thông tin nhận diện cần cho phương thức thanh toán. IBAN hoặc SWIFT/BIC chỉ được yêu cầu và sử dụng theo quốc gia, phương thức và kênh áp dụng; không coi mọi tài khoản trên thế giới đều dùng cùng bộ trường.

Bank details có thể có mã nhận diện và nhiều dòng cho một BP. Khi có nhiều tài khoản, cần xác định quy tắc chọn hoặc giá trị partner bank type tương ứng trên giao dịch nếu chức năng sử dụng. Không dựa vào dòng đầu tiên hoặc mô tả “mới nhất” như một quy tắc mặc định chưa được kiểm chứng.

### 6.3. Hiệu lực và thời điểm lựa chọn

Một số dữ liệu ngân hàng có khoảng hiệu lực. Cần kiểm tra ngày mà quy trình dùng để chọn, trạng thái phê duyệt nếu mô hình có và việc thay đổi dữ liệu có ảnh hưởng các đề xuất hoặc giao dịch đã tạo ra sao.

Không mặc định đổi dữ liệu BP sẽ tự sửa một đề xuất thanh toán đã có; cũng không mặc định mọi dữ liệu ngân hàng luôn được chụp cố định từ thời điểm tạo hóa đơn. Hãy đọc thiết kế và kiểm tra đối tượng thực tế ở bước thanh toán.

### 6.4. Kiểm chứng trong môi trường học tập

Dùng đối tác, tài khoản và kênh thử do đơn vị quản lý môi trường cung cấp. Có thể kiểm tra lựa chọn và kết quả qua mô phỏng, đề xuất hoặc bản xem trước theo phạm vi bài, không cần phát sinh một khoản chuyển tiền thật để chứng minh dữ liệu chủ.

Nếu bài có thay đổi tài khoản đối tác, ghi nguồn yêu cầu, giá trị trước/sau, hiệu lực và xác nhận của người có trách nhiệm theo quy trình dữ liệu. Đây là bằng chứng nghiệp vụ cho nội dung đang học, không chỉ là thao tác nhập số.

## 7. Tình huống A: từ điều kiện giá đến số công nợ

### 7.1. Dữ kiện học tập

Doanh nghiệp bán 20 đơn vị vật tư M tại sales area đã được chuẩn bị. Bản ghi giá hợp lệ theo khóa và ngày của ca có giá cơ sở **100.000 VND cho 1 đơn vị**. Chiết khấu thương mại là 10% trên giá trị cơ sở.

Giả định giá chưa gồm thuế, không phụ phí, không điều kiện thống kê hoặc loại trừ ảnh hưởng tính toán. **Thuế giả định của bài là 10% trên giá trị sau chiết khấu**. Không có chiết khấu thanh toán trong ca A. Mọi điều kiện pháp lý và quy tắc địa phương không được suy từ con số minh họa này.

### 7.2. Kết quả mong đợi

```text
Giá trị cơ sở = 20 × 100.000 = 2.000.000 VND
Chiết khấu thương mại = 2.000.000 × 10% = 200.000 VND
Giá trị thuần trước thuế = 2.000.000 − 200.000 = 1.800.000 VND
Thuế theo giả định = 1.800.000 × 10% = 180.000 VND
Tổng công nợ khi hóa đơn được ghi nhận = 1.980.000 VND
```

Nếu nhóm tính thuế trên 2.000.000 VND, số thuế sẽ là 200.000 và tổng là 2.000.000 VND. Chênh 20.000 VND so với kỳ vọng đến từ cơ sở tính theo dữ kiện, không phải phép nhân tỷ lệ.

### 7.3. Bằng chứng xuyên phân hệ

- Điều kiện thực tế có đúng khóa, ngày hiệu lực, tiền tệ và price unit không?
- Chiết khấu có áp dụng và lấy cơ sở 2.000.000 VND không?
- Cơ sở thuế có đúng 1.800.000 VND không?
- Hóa đơn có đúng bên nhận công nợ và giá trị 1.980.000 VND không?
- Khi hóa đơn chuyển sang kế toán, tài khoản và các dòng liên quan có khớp không?

Bút toán khái quát theo mô hình bán hàng đơn giản của ca là Nợ phải thu 1.980.000 VND, Có doanh thu thuần hoặc các tài khoản doanh thu/giảm trừ theo thiết kế tổng cộng 1.800.000 VND, Có thuế đầu ra 180.000 VND. Mã tài khoản thực tế không được ấn định bởi bài.

Lưu đơn bán chưa tự chứng minh đã có bút toán phải thu. Phải xác định sự kiện ghi nhận kế toán theo quy trình, thường cần kiểm tra đến hóa đơn và trạng thái chuyển kế toán của ca.

### 7.4. Kiểm tra ngày chuyển giá

Giả định bản ghi giá cũ hết hiệu lực 2026-12-31, giá mới 110.000 VND/đơn vị bắt đầu 2027-01-01. Cần chạy hai ca độc lập quanh ngày thay đổi và kiểm tra ngày xác định giá thật.

Không kết luận một hóa đơn tạo sau 2027-01-01 chắc chắn phải dùng giá mới: có thể có quy tắc sao chép hoặc xác định lại từ chứng từ nguồn. Bài phải chỉ rõ cơ chế mong muốn và kiểm chứng nó.

## 8. Tình huống B: điều khoản thanh toán và ngày cơ sở

### 8.1. Dữ kiện độc lập với ca A

Một hóa đơn học tập có số tiền 1.000.000 VND, không thuế hoặc điều chỉnh khác. Ngày chứng từ là 2026-12-05, baseline date thực tế được giao là **2026-12-10**.

Điều khoản của ca: chiết khấu thanh toán 2% trong 10 ngày, đến hạn thuần sau 30 ngày. Cộng số ngày dương lịch từ baseline date; không có ngày cố định, thêm tháng, trả góp hoặc điều chỉnh lịch trong phép tính này.

### 8.2. Kết quả mong đợi

| Chỉ tiêu | Kết quả |
|---|---|
| Hạn chiết khấu | 2026-12-20 |
| Hạn thuần | 2027-01-09 |
| Chiết khấu theo cơ sở được giao | 1.000.000 × 2% = 20.000 VND |
| Số tiền còn lại khi áp dụng đúng chiết khấu theo giả định | 980.000 VND |

Nếu dùng nhầm ngày chứng từ làm ngày cơ sở, hạn chiết khấu sẽ thành 2026-12-15 và hạn thuần thành 2027-01-04. Phải sửa nhận định về nguồn ngày trước khi sửa định nghĩa điều khoản.

Các ngày trong bảng là kết quả điều khoản của ca. Ngày thực hiện lệnh thanh toán tại ngân hàng cần kiểm tra riêng theo quy trình. Bài không khẳng định một ngày đến hạn rơi vào cuối tuần tự động được xử lý theo một cách duy nhất.

### 8.3. Điểm cần đối chiếu

Giữ điều khoản, baseline date, các ngày/tỷ lệ thực tế trên khoản mục và kết quả tại bước thanh toán thử trong phạm vi. Nếu chiết khấu không được áp dụng, kiểm tra ngày xét, cơ sở số tiền, trạng thái và quy tắc liên quan.

Không trừ 2% vào công nợ chỉ bằng cách ghi tay trong bảng tính rồi coi chứng từ đã được thanh toán hoặc clearing. Cần bằng chứng hệ thống cho trạng thái tương ứng.

## 9. Tình huống C: hai tài khoản ngân hàng của đối tác

### 9.1. Dữ kiện học tập độc lập

Supplier V-A có hai bank details được quản lý bằng mã BK-OLD và BK-NEW trong nhật ký bài. Đây là nhãn giả định, không phải số tài khoản hoặc mã ngân hàng có thể dùng để chuyển tiền.

- BK-OLD được dự án xác nhận dùng cho các lựa chọn trong phạm vi đến 2026-12-31.
- BK-NEW có hiệu lực từ 2027-01-01 và đã hoàn tất quy trình xác nhận của dữ liệu thử.
- Thiết kế bài yêu cầu bước chọn thông tin nhận tiền tại ngày 2027-01-05 phải dùng BK-NEW.
- Tài khoản chi của doanh nghiệp thuộc một house bank riêng đã được chuẩn bị.
- Chỉ kiểm tra đề xuất hoặc đầu ra thử theo hướng dẫn lớp, không thực hiện thanh toán thật.

### 9.2. Cần chứng minh điều gì?

Không chỉ chứng minh BK-NEW tồn tại trên BP. Cần kiểm tra tài khoản nào thực sự được chọn trong đề xuất hoặc đối tượng thanh toán thử, ngày dùng để chọn và tham chiếu partner bank type nếu có.

Nếu vẫn thấy BK-OLD, hãy kiểm tra:

1. Dữ liệu hiệu lực và trạng thái của hai dòng.
2. Ngày và ngữ cảnh mà ứng dụng dùng để xác định.
3. Tham chiếu ngân hàng đã có trên khoản mục hoặc chứng từ liên quan.
4. Đề xuất đã được tạo trước hay sau thay đổi và có cần xử lý lại theo quy trình không.
5. Quy tắc lựa chọn và điều kiện phương thức thanh toán.

Không xóa BK-OLD ngay để buộc ứng dụng lấy dòng khác. Nó có thể còn phục vụ tra cứu hoặc giao dịch thuộc phạm vi trước đó; cách kết thúc dữ liệu cần theo quy tắc của môi trường.

## 10. Kiểm tra một thay đổi dữ liệu theo vòng đời chứng từ

Trước khi sửa giá, thuế, điều khoản hoặc ngân hàng, cần xác định các câu hỏi:

- Thay đổi dành cho giao dịch mới hay còn áp dụng cho chứng từ đang mở?
- Hiệu lực bắt đầu từ khi nào?
- Dữ liệu được sao chép vào chứng từ ở bước nào?
- Bước tiếp theo sẽ giữ giá trị cũ hay xác định lại?
- Có thay đổi thủ công hoặc khóa nào trên chứng từ không?
- Có cần kiểm tra lại các đầu ra, hóa đơn hoặc đề xuất thanh toán đã tạo không?
- Ai xác nhận nội dung và tác động nghiệp vụ?

Một bộ kiểm thử tốt thường có chứng từ tạo trước thay đổi và chứng từ tạo sau thay đổi, cùng những ca được phép xác định lại. Ghi rõ quy tắc mong đợi thay vì mặc định mọi chứng từ cũ sẽ tự cập nhật hoặc mọi chứng từ cũ đều giữ nguyên.

Khi thay đổi dữ liệu dùng chung, đánh giá các đối tác, vật tư, đơn vị tổ chức và khoảng thời gian khác có thể sử dụng. Nếu bài chỉ dành cho một học viên, dùng bộ dữ liệu được phân bổ thay vì sửa bản ghi chung của cả lớp.

## 11. Bảng chẩn đoán theo triệu chứng

| Hiện tượng | Hướng điều tra |
|---|---|
| Không tìm được giá | Khóa, ngày giá, hiệu lực, access, trạng thái, phạm vi và dữ liệu nguồn |
| Giá sai theo bội số | Đơn vị tính, price unit, tỷ lệ chuyển đổi và cơ sở lượng |
| Chiết khấu hiển thị nhưng tổng không giảm | Trạng thái áp dụng, điều kiện thống kê/loại trừ, cơ sở và trình tự |
| Tỷ lệ thuế đúng nhưng số thuế khác | Cơ sở, gồm/chưa gồm thuế, làm tròn và các điều kiện khác |
| Định danh thuế đúng nhưng hệ thống lấy thuế khác | Phân loại, quốc gia/vùng, ngày và quy tắc xác định theo nghiệp vụ |
| Đơn mua và hóa đơn khác điều khoản | Nguồn mặc định, đường sao chép và giá trị thực tế trên từng chứng từ |
| Hạn thanh toán lệch ngày | Baseline date, ngày cố định, thêm tháng, day limit hoặc quy tắc áp dụng |
| Đủ ngân hàng trên BP nhưng không chọn được | Phương thức, trường bắt buộc, hiệu lực, trạng thái và quy tắc lựa chọn |
| Chọn nhầm tài khoản thụ hưởng | Tham chiếu/partner bank type, thứ tự lựa chọn theo thiết kế, thời điểm tạo đề xuất |
| Đối tác đúng nhưng tài khoản chi sai | House bank, account ID, tiền tệ và quy tắc phía doanh nghiệp |

Mỗi hướng là giả thuyết cần kiểm chứng. Không điền tỷ lệ hoặc số tiền thủ công chỉ để vượt bước mà không lưu nguyên nhân và phê duyệt theo quy trình của bài.

## 12. Hồ sơ dữ liệu và bằng chứng tối thiểu

| Nhóm dữ liệu | Hồ sơ cần có | Bằng chứng giao dịch |
|---|---|---|
| Giá | Khóa, điều kiện, giá trị, đơn vị, tiền tệ, hiệu lực, thang nếu có | Điều kiện thực tế, cơ sở và tổng |
| Thuế | Quy tắc áp dụng, phân loại, mã/dữ liệu liên quan và hiệu lực | Cơ sở, tỷ lệ, số tiền, tài khoản và chứng từ |
| Thanh toán | Mã, quy tắc ngày/tỷ lệ, nguồn mặc định | Baseline date, hạn, số tiền và trạng thái khoản mục |
| Ngân hàng | Đối tác, bank details, hiệu lực, xác nhận; house bank riêng | Tài khoản được chọn và đầu ra thử phù hợp |

Lưu môi trường, edition/release, mã học viên hoặc nhóm, lần chạy và khóa chứng từ đủ để tra cứu. Với thông tin ngân hàng thử, giữ bằng chứng đủ nhận diện đúng đối tượng mà không đưa dữ liệu không cần thiết vào báo cáo.

## 13. Bài tập tự kiểm tra

### Đề bài

Dùng ba ca A, B và C độc lập. Một học viên đưa ra các nhận định:

1. Ca A có thuế suất 10% nên chỉ cần nhân 10% với 2.000.000 VND; không cần xem chiết khấu.
2. Giá 100.000 tồn tại trong danh sách nên chắc chắn chứng từ phải dùng giá đó.
3. Ca B có ngày chứng từ 2026-12-05 nên hạn thuần là 2027-01-04.
4. Chiết khấu thương mại 10% và chiết khấu thanh toán 2% có thể cộng thành 12% cho mọi ca.
5. Ca C đã có BK-NEW nên mọi đề xuất cũ tự dùng tài khoản mới.
6. Tài khoản ngân hàng supplier và house bank đều là “ngân hàng” nên chỉ cần kiểm tra một bên.

Hãy sửa từng nhận định, tính kết quả đúng của ca A và B, rồi nêu bằng chứng cần cho ca C.

### Gợi ý tự đối chiếu

**Ca A về thuế:** Bài quy định cơ sở sau chiết khấu. Giá cơ sở là 2.000.000, chiết khấu 200.000, thuần 1.800.000, thuế giả định 180.000 và tổng 1.980.000 VND. Tỷ lệ đúng không bù được cơ sở sai.

**Ca A về bản ghi:** Cần kiểm tra khóa, hiệu lực, ngày giá, đơn vị, price unit, quá trình tìm và trạng thái áp dụng. Một bản ghi tồn tại chưa chứng minh đã được dùng.

**Ca B về ngày:** Ngày cơ sở được giao là 2026-12-10, nên hạn chiết khấu là 2026-12-20 và hạn thuần 2027-01-09. Trên cơ sở 1.000.000 VND không thuế của riêng ca B, chiết khấu 2% là 20.000 và số còn lại 980.000 VND nếu đủ điều kiện áp dụng.

**Không cộng tỷ lệ giữa ca:** Ba tình huống độc lập. Chiết khấu giá và chiết khấu thanh toán có cơ sở và thời điểm khác nhau; không cộng 10% và 2% thành một quy tắc 12%.

**Ca C về hiệu lực:** Cần chứng minh bước lựa chọn tại ngày 2027-01-05 thực sự dùng BK-NEW theo thiết kế. Kiểm tra đề xuất, ngày và tham chiếu; không mặc định đối tượng cũ tự cập nhật sau thay đổi BP.

**Ca C về hai phía ngân hàng:** Bank details của supplier chỉ nơi nhận; house bank/tài khoản doanh nghiệp chỉ phía chi theo phương án. Cần kiểm tra cả hai đúng chức năng và đúng trạng thái trong đầu ra thử.

## 14. Tiêu chí chấp nhận

Dữ liệu đạt mục tiêu khi các bản ghi được xác định đúng theo khóa, phạm vi và thời gian; giá và thuế tính đúng cơ sở; điều khoản tạo đúng hạn từ ngày cơ sở thực tế; thông tin ngân hàng được lựa chọn đúng trong quy trình thử.

Bằng chứng phải nối từ dữ liệu chủ và cấu hình liên quan đến chứng từ, khoản phải thu/phải trả và kết quả xử lý. Khi có sai lệch, người học cần chỉ ra lớp dữ liệu hoặc quy tắc cần điều tra, thay vì chỉ biết tổng tiền cuối chưa khớp.
