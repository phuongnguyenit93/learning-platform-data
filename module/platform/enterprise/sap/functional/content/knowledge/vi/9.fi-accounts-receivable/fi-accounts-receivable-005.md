# Quản lý ứng trước khách hàng và các giao dịch special G/L liên quan

## 1. Mục tiêu và phạm vi

Trong quy trình bán hàng, khách có thể chuyển tiền trước khi doanh nghiệp giao hàng, hoàn thành dịch vụ hoặc lập hóa đơn cuối. Kế toán cần biết tiền đã vào đâu, khoản nào còn là nghĩa vụ với khách, khoản nào đã dùng để thanh toán hóa đơn và số tiền thực sự còn phải thu. Chỉ nhìn tổng số dư khách hàng hoặc trạng thái một yêu cầu ứng trước thường chưa đủ để trả lời các câu hỏi đó.

Bài học thuộc phạm vi SAP_FUNCTIONAL: cấu hình và kiểm chứng nghiệp vụ FI-AR, đồng thời đối chiếu chứng từ với SD và ngân hàng khi có tích hợp. Sau bài học, người học cần thực hiện được các việc sau:

- Phân biệt yêu cầu ứng trước, khoản ứng trước thực nhận và thanh toán công nợ thông thường.
- Giải thích vai trò của special G/L indicator và tài khoản tổng hợp thay thế.
- Dựng được chuỗi bút toán nhận ứng trước, ghi nhận hóa đơn, sử dụng ứng trước và thu phần còn lại.
- Đối chiếu đúng số yêu cầu, thực nhận, đã sử dụng, đã hoàn và còn giữ.
- Khoanh vùng sai lệch từ dữ liệu chủ, xác định tài khoản, tham chiếu chứng từ, lựa chọn báo cáo hoặc thao tác clearing.

Bài dùng mô hình FI-AR của SAP ERP/SAP S/4HANA với customer subledger. Tên ứng dụng, giao dịch, trường và cách tự động hóa phải được xác nhận trên phiên bản triển khai. Các mã tài khoản và số chứng từ trong ca học là ký hiệu giả định; không dùng chúng như bộ cấu hình chuẩn để nhập vào hệ thống.

Các ví dụ số học chỉ xét một company code, một đồng tiền VND và không có số dư đầu kỳ. Để thấy rõ logic công nợ, bài chủ động bỏ qua thuế, chênh lệch tỷ giá, phí ngân hàng, chiết khấu và các bút toán giá vốn. Đây là giả định của ca học, không phải kết luận rằng ứng trước khách hàng ngoài thực tế không có thuế.

## 2. Ba đối tượng cần theo dõi riêng

### 2.1. Yêu cầu ứng trước: doanh nghiệp đang đề nghị khách trả tiền

**Customer down payment request** ghi lại số tiền đề nghị ứng trước cùng các thông tin như khách hàng, ngày đến hạn và tham chiếu hợp đồng hoặc đơn hàng. Trong quy trình cơ bản được xét ở đây, request là **noted item**: có thể xuất hiện trong danh sách dòng và được theo dõi trạng thái, nhưng không cập nhật số dư tài khoản như một nghiệp vụ nhận tiền hay hóa đơn doanh thu.

Vì vậy, request 30 triệu không có nghĩa là ngân hàng đã tăng 30 triệu, doanh thu đã tăng 30 triệu hoặc phải thu thương mại đã tăng 30 triệu. SAP phân biệt noted item với giao dịch special G/L có bút toán số dư; xem [Managing the Application View for Special General Ledger Transactions](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/managing-the-application-view-for-special-general-ledger-transactions).

Một request có số chứng từ và trạng thái “open” vẫn có thể không có tác động đến trial balance. “Open” trong trường hợp này phản ánh việc theo dõi yêu cầu, không tự biến yêu cầu thành khoản phải thu đã ghi sổ.

### 2.2. Ứng trước thực nhận: tiền đã được nhận và ghi nhận

**Customer down payment** là khoản đã nhận để thực hiện nghĩa vụ với khách theo thỏa thuận. Ở thời điểm chưa đủ điều kiện ghi nhận doanh thu của ca học, tiền nhận trước được giữ như nghĩa vụ với khách; không ghi doanh thu chỉ vì tiền đã về.

Với mô hình kế toán giản lược của bài:

| Thành phần | Khi nhận ứng trước |
|---|---:|
| Ngân hàng hoặc tài khoản trung gian thu tiền | Ghi Nợ |
| Khách hàng với special G/L dành cho ứng trước | Ghi Có |
| Doanh thu bán hàng | Chưa phát sinh từ riêng bước nhận tiền |
| Phải thu thương mại thông thường | Chưa bị giảm bởi riêng bước special G/L này |

Điểm nhận diện quan trọng là **dòng khách hàng thực sự mang special G/L phù hợp**, không chỉ có diễn giải “ứng trước”. Một khoản nhận vào tài khoản khách hàng thông thường có thể là tiền chưa phân bổ hoặc khoản thanh toán khác; diễn giải giống nhau không bảo đảm cách hạch toán giống nhau.

### 2.3. Phần ứng trước đã sử dụng: được đưa vào thanh toán hóa đơn

Khi hóa đơn thuộc đúng hợp đồng hoặc đơn hàng được ghi nhận, doanh nghiệp quyết định số tiền ứng trước được áp dụng. Trong mô hình minh họa, bước này chuyển giá trị được dùng khỏi special G/L sang công nợ khách hàng thông thường rồi thực hiện clearing theo quy trình.

Việc chuyển đó không phải lần thu tiền thứ hai. Nó cũng không phải một khoản giảm doanh thu tự động. Nó giải quyết quan hệ giữa nghĩa vụ ứng trước đang giữ và khoản phải thu phát sinh từ hóa đơn.

Cần đọc cả hai phía: số dư ứng trước giảm bao nhiêu và số phải thu thông thường được giảm bao nhiêu. Nếu chỉ thấy công nợ giảm mà không thấy ứng trước được xử lý, có thể đã dùng sai loại bút toán hoặc ứng trước vẫn còn treo.

## 3. Special G/L liên kết sổ chi tiết với sổ cái như thế nào

### 3.1. Tài khoản tổng hợp thông thường và tài khoản tổng hợp thay thế

Dữ liệu khách hàng theo company code có tài khoản tổng hợp phải thu thông thường. Hóa đơn thông thường cập nhật customer subledger và tài khoản tổng hợp đó. Với special G/L, hệ thống có thể xác định **alternative reconciliation account** để trình bày riêng giao dịch có bản chất khác.

Trong bài, gọi:

| Ký hiệu | Chức năng |
|---|---|
| CU100 | Tài khoản khách hàng trong sổ chi tiết |
| R_AR | Tài khoản tổng hợp phải thu thương mại thông thường |
| R_ADV | Tài khoản tổng hợp thay thế cho ứng trước đã nhận |
| B_IN | Ngân hàng hoặc tài khoản trung gian thu tiền được chọn cho ca |
| REV | Tài khoản doanh thu của hóa đơn giả định |

CU100 và R_ADV là hai góc nhìn của cùng khoản ứng trước, không phải hai khoản tiền để cộng lại. Nếu dòng special G/L khách hàng Có 30 và R_ADV Có 30, nghĩa vụ ứng trước là 30, không phải 60. Cơ chế tách trình bày bằng tài khoản tổng hợp thay thế được SAP mô tả trong [Managing the Application View for Special General Ledger Transactions](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/managing-the-application-view-for-special-general-ledger-transactions).

Không sửa trực tiếp tài khoản tổng hợp trong dữ liệu chủ của khách hàng từ R_AR sang R_ADV chỉ để hạch toán một khoản ứng trước. Cần kiểm tra cơ chế special G/L đã được thiết kế cho nghiệp vụ đó; thay đổi dữ liệu chủ có thể ảnh hưởng các chứng từ thông thường phát sinh sau này.

### 3.2. Special G/L indicator không thay thế những thuộc tính khác

| Thuộc tính | Câu hỏi nó giúp trả lời | Lỗi suy luận cần tránh |
|---|---|---|
| Special G/L indicator | Dòng này thuộc loại special G/L nào; xử lý ra sao? | Thấy mô tả “ứng trước” rồi cho rằng indicator chắc chắn đúng |
| Loại tài khoản | Dòng thuộc khách hàng, nhà cung cấp hay G/L? | Dùng thiết lập bên nhà cung cấp cho nghiệp vụ khách hàng |
| Document type | Chứng từ được phân loại, kiểm soát nhập liệu như thế nào? | Cho rằng document type tự quyết định mọi tài khoản ứng trước |
| Posting key hoặc điều khiển tương đương | Dòng có chiều Nợ/Có, loại tài khoản và trường nhập nào? | Đảo chiều Nợ/Có để làm hết lỗi nhưng đổi bản chất nhận tiền |
| Reconciliation account | Dòng sổ chi tiết được phản ánh vào tài khoản tổng hợp nào? | Cộng cả sổ chi tiết và sổ cái thành tổng nghĩa vụ |
| Open-item/clearing status | Dòng đang mở, đã clearing, hoặc đã được reset chưa? | Cho rằng tất cả dòng “cleared” đều chứng minh tiền đã đủ |
| Sales order/item reference | Ứng trước dành cho đơn hàng và hạng mục nào? | Gán đúng khách hàng nhưng sai hợp đồng |

Trong cấu hình minh họa phổ biến, request có thể dùng F và down payment thực dùng A. Đây chỉ là ví dụ của luồng chuẩn được SAP trình bày, không phải quy tắc mọi hệ thống đều giữ nguyên hai mã. Cần tra cấu hình thực tế và phân biệt mã dùng cho khách hàng với mã dùng cho nhà cung cấp; xem [Understanding Sales and Distribution Integration](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-sales-and-distribution-integration).

### 3.3. Không phải mọi special G/L đều là ứng trước

Special G/L là một nhóm cơ chế, có thể phục vụ noted item, giao dịch có bút toán thực hoặc các giao dịch với đối ứng được xác định theo thiết kế. Bảo lãnh, khoản điều chỉnh giá trị riêng lẻ và ứng trước không có cùng điều kiện sử dụng.

Vì thế, chọn một indicator khác chỉ vì nó “post được” không chứng minh đó là cách xử lý hợp lệ. Khi mở rộng cấu hình phải xác định loại nghiệp vụ, đặc tính noted item, loại tài khoản, đối ứng và các điều khiển liên quan; SAP mô tả các thuộc tính này trong [Creating Own Special G/L Transactions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/0cedd353ca9f4408e10000000a174cb4.html).

Bài không hướng dẫn dùng indicator bảo lãnh hoặc điều chỉnh giá trị để thay cho ứng trước. Nếu doanh nghiệp có khoản đặt cọc bảo đảm phải hoàn theo điều kiện riêng, cần phân loại nghiệp vụ và thiết kế tài khoản trước khi đưa vào cùng quy trình.

## 4. Phân biệt với các khoản thu có hình thức gần giống

| Trường hợp | Dấu hiệu chính | Hướng xử lý cần xác minh |
|---|---|---|
| Request chưa được thanh toán | Chỉ có đề nghị thu, chưa có bằng chứng tiền vào | Theo dõi số yêu cầu và đến hạn; không cộng vào tiền thực nhận |
| Ứng trước thực nhận | Có tiền nhận trước và nghĩa vụ gắn hợp đồng/đơn hàng | Special G/L ứng trước phù hợp; theo dõi phần chưa sử dụng |
| Payment on account thông thường | Có tiền nhưng chưa được gán vào hóa đơn cụ thể, trên normal customer account | Xác minh bản chất, tham chiếu và cách phân bổ; không tự coi là special G/L |
| Partial payment của hóa đơn | Đã có hóa đơn, khách mới trả một phần | Theo dõi hóa đơn và khoản thu theo phương pháp partial payment được áp dụng |
| Residual item của hóa đơn | Hóa đơn và khoản thu được clearing, phần thiếu tạo item mới | Kiểm tra chứng từ clearing và item thay thế |
| Credit memo | Chứng từ giảm nghĩa vụ thanh toán theo nghiệp vụ trả hàng/điều chỉnh giá hoặc nghiệp vụ được duyệt | Kiểm tra nguồn giảm giá trị; không dùng chỉ để “trừ tiền ứng” lần nữa |
| Tiền chưa xác định người chuyển | Có sao kê nhưng chưa đủ thông tin khách hàng/hợp đồng | Đưa vào quy trình làm rõ theo thiết kế, tránh gán đoán vào CU100 |
| Hoàn ứng trước | Doanh nghiệp thực trả lại phần tiền đang giữ | Kiểm tra phê duyệt, khoản còn được hoàn và bằng chứng ngân hàng |

Ví dụ, khách chuyển 30 triệu với nội dung “thanh toán đợt 1”. Nếu hợp đồng yêu cầu ứng trước trước giao hàng, đó có thể là customer down payment. Nếu hóa đơn đã phát hành trước đó và khách đang trả bớt khoản phải thu, có thể là partial payment. Phải đọc hợp đồng, thời điểm hóa đơn và phân loại kế toán; không chọn nghiệp vụ chỉ từ một câu trên sao kê.

Không tự đổi một khoản on-account thành special G/L bằng cách sửa tên trong báo cáo. Nếu ban đầu đã hạch toán sai, cần chứng từ điều chỉnh hoặc đảo/ghi nhận lại theo quy trình được hỗ trợ, giữ được dấu vết khoản tiền gốc.

## 5. Kiểm tra dữ liệu và cấu hình trước thực hành

### 5.1. Dữ liệu đầu vào cần thống nhất

Trước khi post, người thực hành phải chốt một bộ thông tin:

- Company code và tài khoản khách hàng chịu nghĩa vụ.
- Bên chuyển tiền thực tế, bên đặt hàng, bill-to và payer nếu chúng khác nhau.
- Hợp đồng, sales order và item mà khoản ứng trước được phép sử dụng.
- Đồng tiền, số yêu cầu, số thực nhận, ngày chứng từ, ngày hạch toán và ngày giá trị ngân hàng khi áp dụng.
- Loại nghiệp vụ: request, nhận ứng trước, sử dụng ứng trước, thanh toán hóa đơn hay hoàn tiền.
- Tham chiếu đủ phân biệt khoản thu này với những lần thu khác.

Nếu bên chuyển tiền là công ty mẹ nhưng hóa đơn thuộc công ty con, không tự gán sang khách hàng nào có số dư thuận tiện. Cần xác nhận mô hình payer và cơ sở phân bổ của doanh nghiệp.

### 5.2. Ma trận kiểm chứng cấu hình

Đây là ma trận thiết kế kiểm tra cho bài học, không phải danh sách thay đổi bắt buộc trong môi trường sản xuất.

| Đối tượng | Nội dung cần xác minh | Dấu hiệu kiểm chứng trong ca |
|---|---|---|
| Dữ liệu khách hàng/company code | Tài khoản tổng hợp thông thường và các dữ liệu thu tiền cần dùng | Hóa đơn đi vào R_AR |
| Indicator request | Thuộc nghiệp vụ khách hàng; noted item; target indicator được phép | Request không làm tăng số dư ngân hàng, R_AR hoặc R_ADV |
| Indicator nhận ứng trước | Dành cho customer down payment thực, có xác định tài khoản hợp lệ | Khoản nhận cập nhật CU100 special và R_ADV |
| Xác định tài khoản | Ánh xạ theo thiết kế giữa tài khoản thông thường, indicator và tài khoản thay thế | Simulation thể hiện R_ADV thay vì REV hoặc một tài khoản không liên quan |
| Điều khiển dòng | Chiều Nợ/Có, loại tài khoản và các trường bắt buộc tương thích | Nhận tiền có Nợ ngân hàng, Có khách hàng special |
| Tài khoản tổng hợp thay thế | Được thiết lập cho đối tượng phù hợp, trình bày đúng nhóm nghĩa vụ | Số tổng hợp khớp tổng special G/L đã ghi sổ |
| Thuế | Mã thuế, cách ghi nhận và xử lý khi settlement theo thiết kế địa phương | Có mô hình kiểm thử riêng nếu nghiệp vụ thực có thuế |
| Tham chiếu SD | Order/item, billing plan và liên kết request đúng khi có tích hợp | Khoản ứng được đề xuất cho đúng hạng mục |
| Quyền và kỳ hạch toán | Quyền thực hiện và ngày hạch toán được phép | Không sửa dữ liệu nghiệp vụ chỉ để vượt lỗi quyền/kỳ |

Trong ứng dụng request được SAP mô tả, **target special G/L indicator** là thông tin dùng để xác định special G/L account cho khoản down payment được tạo từ request. Nó không đồng nghĩa với việc request đã nhận tiền; xem [Post Customer Down Payment Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/7fecd353ca9f4408e10000000a174cb4.html).

Cấu hình indicator cũng có thể chứa điều khiển liên quan kiểm tra hạn mức tín dụng, cảnh báo và posting key phù hợp. Tác động đến credit management cần được kiểm thử riêng theo mô hình doanh nghiệp, không suy từ số dư AR hiển thị; xem [Creating Own Special G/L Transactions](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/0cedd353ca9f4408e10000000a174cb4.html).

### 5.3. Khi gặp lỗi, giữ nguyên dữ kiện gốc để chẩn đoán

Nếu simulation báo thiếu tài khoản thay thế, không đổi indicator sang một mã khác chỉ để post. Nếu trường order/item bị khóa hoặc bắt buộc, kiểm tra điều khiển trường và thiết kế tích hợp. Nếu bị chặn ngày hạch toán, xác nhận kỳ và quyền; không tự đẩy ngày sang kỳ khác khi chưa có cơ sở nghiệp vụ.

Hồ sơ lỗi hữu ích gồm thông báo đầy đủ, company code, customer, indicator, tài khoản tổng hợp thông thường, đồng tiền, ngày hạch toán và loại giao dịch đang thực hiện. Không cần đưa toàn bộ dữ liệu nhạy cảm của khách hàng vào một vé hỗ trợ để mô tả lỗi xác định tài khoản.

## 6. Ca xuyên suốt: ứng trước 30 triệu cho hóa đơn 100 triệu

### 6.1. Dữ kiện và quy ước

Đây là tình huống học tập giả định độc lập. Công ty C100 ký hợp đồng bán thiết bị với khách hàng CU100. Hợp đồng quy định khách ứng trước 30.000.000 VND; khi giao hàng và lập hóa đơn, giá trị hóa đơn là 100.000.000 VND theo các giả định của bài. Phần phải thu sau khi áp dụng ứng trước là 70.000.000 VND.

| Thông tin | Giá trị sử dụng |
|---|---|
| Company code | C100 |
| Customer | CU100 |
| Hợp đồng tham chiếu | HD-ADV-01 |
| Đồng tiền | VND |
| Số dư đầu kỳ của các đối tượng trong ca | 0 |
| Số yêu cầu ứng trước | 30.000.000 |
| Số ứng trước thực nhận | 30.000.000 |
| Hóa đơn cuối | 100.000.000 |
| Khoản ứng trước được phép áp dụng | 30.000.000 |
| Phần khách chuyển sau khi áp dụng | 70.000.000 |
| Thuế, tỷ giá, phí và chiết khấu | Không xét trong ca |
| B_IN trong ca chính | Tài khoản ngân hàng thực, không phải trung gian |

Ngày được ký hiệu theo năm N giả định. Số chứng từ bên dưới chỉ giúp theo dấu; không mô tả quy tắc đánh số SAP thực tế.

### 6.2. Ngày 05/04/N: tạo request 30 triệu

Người phụ trách tạo DPREQ-01 cho CU100, company code C100, tham chiếu HD-ADV-01 và ngày đến hạn đã thỏa thuận. Request dùng indicator noted item và target indicator phù hợp trong hệ thống thực hành.

Kết quả dự kiến của ca:

| Chỉ tiêu sau request | Giá trị |
|---|---:|
| Số tiền đang đề nghị khách ứng | 30.000.000 |
| Tiền ngân hàng tăng do request | 0 |
| Số dư R_AR do request | 0 |
| Số dư R_ADV do request | 0 |
| Doanh thu do request | 0 |

Không lập bút toán cân đối Nợ/Có giả cho request để làm nó “giống” hóa đơn. Bằng chứng cần giữ là số request, khách hàng, số tiền, hạn yêu cầu và tham chiếu; không dùng nó làm bằng chứng nhận tiền.

### 6.3. Ngày 10/04/N: nhận đủ ứng trước 30 triệu

Sao kê xác nhận tiền từ CU100 thuộc HD-ADV-01. Người dùng tạo DP-01 bằng nghiệp vụ nhận customer down payment, tham chiếu request khi quy trình hỗ trợ.

Bút toán giản lược:

| Nợ | Có | Số tiền |
|---|---|---:|
| B_IN — ngân hàng | CU100 special G/L, tổng hợp tại R_ADV | 30.000.000 |

Sau bước này, tiền đã nhận là 30 triệu, nghĩa vụ ứng trước còn giữ là 30 triệu, phải thu thương mại thông thường vẫn bằng 0. Chưa có hóa đơn 100 triệu trong sổ ở ngày này.

Kiểm tra chứng từ đã post, không chỉ màn hình nhập:

1. Dòng ngân hàng có chiều Nợ 30 triệu và đúng tài khoản.
2. Dòng khách hàng có chiều Có 30 triệu, đúng CU100 và special G/L.
3. Tài khoản tổng hợp thực tế của dòng khách hàng là R_ADV.
4. Tham chiếu request/hợp đồng đúng; không chọn một request khác chỉ vì cùng số tiền.
5. Không có bút toán doanh thu được tạo chỉ từ bước nhận ứng trước của ca.
6. Không có một chứng từ nhận tiền 30 triệu thứ hai từ giao diện sao kê hoặc thao tác thủ công trùng lặp.

Một ảnh sao kê chỉ chứng minh giao dịch ngân hàng. Để kết luận ứng trước đã được ghi nhận trong FI, phải có chứng từ đã post đúng khách hàng và tài khoản; để kết luận ứng trước có thể sử dụng cho hóa đơn nào, còn cần tham chiếu và quyền phân bổ.

### 6.4. Ngày 18/04/N: ghi nhận hóa đơn 100 triệu

Theo điều kiện giả định của ca, doanh nghiệp giao hàng và lập hóa đơn INV-01 đúng tổng giá trị 100 triệu.

| Nợ | Có | Số tiền |
|---|---|---:|
| CU100 thông thường, tổng hợp tại R_AR | REV | 100.000.000 |

Ngay sau hóa đơn, trước khi áp dụng ứng trước:

- Phải thu thông thường: Nợ 100 triệu.
- Ứng trước chưa dùng: Có 30 triệu.
- Tiền đã nhận lũy kế: 30 triệu.
- Doanh thu của ca: 100 triệu.

Nhìn số dư ròng 70 triệu có thể giúp hiểu quan hệ kinh tế, nhưng không chứng minh 30 triệu đã được gắn và clearing đúng với hóa đơn. Hai nhóm item vẫn cần quy trình sử dụng ứng trước.

### 6.5. Cùng ngày 18/04/N: áp dụng 30 triệu ứng trước

Người phụ trách xác nhận toàn bộ 30 triệu DP-01 thuộc INV-01 và đủ điều kiện sử dụng. Chứng từ TRF-01 thể hiện logic chuyển:

| Nợ | Có | Số tiền |
|---|---|---:|
| CU100 special G/L, tổng hợp tại R_ADV | CU100 thông thường, tổng hợp tại R_AR | 30.000.000 |

Kết quả theo tổng số dư:

| Đối tượng | Trước áp dụng | Thay đổi | Sau áp dụng |
|---|---:|---:|---:|
| R_ADV, biểu diễn nghĩa vụ bằng số Có dương | 30.000.000 | Giảm 30.000.000 | 0 |
| R_AR, biểu diễn phải thu bằng số Nợ dương | 100.000.000 | Giảm 30.000.000 | 70.000.000 |
| Ngân hàng lũy kế trong ca | 30.000.000 | 0 | 30.000.000 |
| Doanh thu lũy kế trong ca | 100.000.000 | 0 | 100.000.000 |

**Quy ước open item của ca này:** phía special G/L của TRF-01 clearing toàn bộ DP-01; phía normal customer tạo khoản Có 30 triệu được tham chiếu tới hóa đơn, còn mở để clearing với INV-01 và khoản thu cuối ở bước sau. Cách hệ thống thực tế ghép chứng từ, clearing ngay hay tạo dòng dư cần được đọc trên chứng từ của triển khai; không suy từ bảng tổng số dư.

Theo quy ước trên, danh sách normal open item ngay sau bước áp dụng gồm:

| Item normal | Số Nợ | Số Có | Trạng thái tại thời điểm này |
|---|---:|---:|---|
| INV-01 | 100.000.000 | 0 | Open |
| Dòng normal của TRF-01 | 0 | 30.000.000 | Open |
| Tổng | 100.000.000 | 30.000.000 | Số dư Nợ 70.000.000 |

Không gọi INV-01 là residual item 70 triệu. Ca này chưa tạo residual item; giá trị gốc của hóa đơn vẫn là 100 triệu. Người học phải phân biệt **giá trị dòng**, **số dư tổng các dòng** và **trạng thái clearing**.

### 6.6. Ngày 25/04/N: thu phần còn lại và clearing

Khách chuyển PAY-01 là 70 triệu để thanh toán phần còn lại của INV-01.

| Nợ | Có | Số tiền |
|---|---|---:|
| B_IN — ngân hàng | CU100 thông thường, tổng hợp tại R_AR | 70.000.000 |

Người dùng lựa chọn đúng các normal item của ca: INV-01 Nợ 100, TRF-01 Có 30 và PAY-01 Có 70. Tổng Nợ bằng tổng Có, chênh lệch clearing bằng 0:

~~~text
100.000.000 - 30.000.000 - 70.000.000 = 0
~~~

Sau clearing hoàn tất, cả ba normal item được đánh dấu theo chứng từ và ngày clearing thực tế. Trong một quy trình khác, clearing có thể được thực hiện theo các bước khác; kết quả cần chứng minh vẫn là không còn normal item phải thu và không còn special item ứng trước chưa dùng của ca.

### 6.7. Kiểm tra toàn chuỗi bằng bảng vận động

Đơn vị: triệu VND. Các cột dưới đây là số dư sau từng sự kiện trong đúng ca chính.

| Sự kiện | Ngân hàng tăng lũy kế | Phải thu thông thường Nợ | Ứng trước còn giữ Có | Doanh thu lũy kế |
|---|---:|---:|---:|---:|
| Request 30 | 0 | 0 | 0 | 0 |
| Nhận ứng trước 30 | 30 | 0 | 30 | 0 |
| Hóa đơn 100, chưa áp dụng | 30 | 100 | 30 | 100 |
| Áp dụng ứng trước 30 | 30 | 70 | 0 | 100 |
| Thu nốt 70 và clearing | 100 | 0 | 0 | 100 |

Bốn đẳng thức cuối ca:

~~~text
Tiền thực nhận = 30 + 70 = 100
Ứng trước còn giữ = 30 - 30 = 0
Phải thu thông thường = 100 - 30 - 70 = 0
Doanh thu theo hóa đơn của ca = 100
~~~

Phép kiểm tra này sử dụng giá trị của chính giao dịch, không cộng thêm giá trị request và không cộng thêm số tài khoản tổng hợp vào số customer subledger.

### 6.8. Lỗi giảm công nợ hai lần

Giả sử người dùng tự lập hóa đơn chỉ còn 70 triệu vì đã nhận 30 triệu, sau đó vẫn áp dụng TRF-01 30 triệu. Khi khách chuyển tiếp 70 triệu:

~~~text
Normal customer = 70 - 30 - 70 = -30 triệu
~~~

Kết quả xuất hiện số Có 30 triệu không có cơ sở theo ca. Trong mô hình này, doanh thu cũng chỉ còn 70 triệu dù giao dịch bán theo dữ kiện là 100 triệu. Đây là dấu hiệu vừa giảm hóa đơn vừa chuyển ứng trước một lần nữa.

Mẫu hóa đơn gửi khách có thể trình bày tổng giá trị 100, trừ tiền đã ứng 30 và số đề nghị thanh toán 70. Điều đó không có nghĩa dòng doanh thu hoặc giá trị bán trong FI phải được nhập lại thành 70. Cần phân biệt phần trình bày thanh toán với phần ghi nhận giá trị bán.

## 7. Thực hiện theo FI độc lập và theo SD tích hợp

### 7.1. Luồng FI độc lập

Ở luồng FI không dựa vào billing plan của SD, người thực hiện cần theo dõi thủ công có kiểm soát các quan hệ request — nhận tiền — hóa đơn — sử dụng ứng trước.

| Bước | Việc cần thực hiện | Bằng chứng để chuyển bước |
|---|---|---|
| 1 | Tạo request nếu quy trình yêu cầu | Request đúng khách, số tiền, hạn và target indicator |
| 2 | Ghi nhận tiền ứng thực nhận | Chứng từ nhận tiền đã post; special G/L và ngân hàng đúng |
| 3 | Ghi nhận hóa đơn thuộc hợp đồng | Normal receivable và giá trị hóa đơn đúng |
| 4 | Chọn số ứng trước sử dụng | Có cơ sở phân bổ; không vượt phần còn giữ có thể sử dụng |
| 5 | Thực hiện chuyển/clearing theo chức năng | Special giảm đúng, normal giảm đúng, không phát sinh thu tiền mới |
| 6 | Thu phần còn lại và clearing | Tổng lựa chọn cân bằng; theo dấu được chứng từ gốc |
| 7 | Đối chiếu kết quả | Normal và special khớp sổ cái; không còn item bất thường |

Trong SAP GUI truyền thống, người học có thể gặp các chức năng/giao dịch như F-37 cho request, F-29 cho nhận customer down payment, F-39 cho xử lý clearing ứng trước, F-28 cho thu tiền và F-32 cho clearing khách hàng. Đây là chỉ dẫn định vị để trao đổi với người quản trị, không phải cam kết mọi hệ thống cho phép cùng giao dịch hoặc cùng cách ghép bước. Trước khi thực hành phải xác nhận giao dịch được cấp quyền, quy trình được doanh nghiệp chọn và phiên bản triển khai.

Trong môi trường Fiori, các chức năng liên quan có thể được cung cấp qua ứng dụng quản lý request, nhận tiền, clearing và quản lý dòng khách hàng. Danh mục FI-AR do SAP công bố liệt kê các ứng dụng như Manage Customer Down Payment Requests, Post Incoming Payments, Clear Incoming Payments và Manage Customer Line Items; xem [Apps for Accounts Receivable (FI-AR) - Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/28aa86576d360722e10000000a44147b.html).

Tên nút khác nhau không thay đổi yêu cầu kiểm chứng. Sau khi chọn ứng dụng đúng, phải đọc simulation và chứng từ đã post, không chỉ dựa vào thông báo lưu thành công.

### 7.2. Luồng SD với billing plan

Trong một luồng SD điển hình, billing plan của sales order chứa mốc yêu cầu ứng trước. Billing request có loại chuyên biệt như FAZ tạo noted item trong FI. Khoản ứng trước thực nhận được gắn với request và order/item. Khi partial hoặc final invoice được lập, khoản đủ điều kiện được đưa vào settlement thay vì người dùng lập thêm một lần xử lý độc lập; xem [Understanding Sales and Distribution Integration](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/understanding-sales-and-distribution-integration).

Sơ đồ logic để đọc luồng chứng từ:

~~~text
Sales order + billing plan
          |
          v
Billing yêu cầu ứng trước ---> FI noted item
          |                         |
          |                   Tiền ứng thực nhận
          |                         |
          +------ order/item -------+
                                    |
                                    v
                      Partial/final invoice
                                    |
                                    v
                        Down payment settlement
                                    |
                                    v
                      FI receivable và clearing
~~~

Trong luồng milestone billing được SAP mô tả, các down payment settlement item được thể hiện gắn với billing item, và số tiền cần settlement có thể được điều chỉnh theo item trong phạm vi quy trình. Cần kiểm tra giá trị đã nhận và đã dùng trước đó; xem [Down Payment Processing Using Milestone Billing Plans](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/466fb6535fe6b74ce10000000a174cb4.html?q=billing+split).

Ví dụ HD-ADV-01 được triển khai bằng SO-ADV-01/item 10. Trước final billing, kiểm tra DP-01 30 triệu được gán đúng item 10. Sau final billing, mở accounting document để xác nhận khoản settlement 30 triệu đã đi vào FI. Nếu đã có kết quả đó, không chạy thêm một chuyển 30 triệu theo FI độc lập.

### 7.3. Request cleared không đồng nghĩa khách đã ứng đủ

SAP mô tả một luồng SD trong đó request được clearing đầy đủ ngay cả khi khách mới trả một phần số yêu cầu; khoản nhận tiếp theo cần được gán đúng sales order/item theo cách xử lý của luồng đó. Không áp dụng nhận định này cho mọi quy trình hoặc sản phẩm SAP; tham khảo đúng phạm vi [Down Payments Made](https://help.sap.com/docs/SAP_ERP/b694e51cbe4c488d8c39a672dbbb6e37/d46eb6535fe6b74ce10000000a174cb4.html?locale=en-US&version=6.18.latest).

Do đó, câu hỏi “request đã đóng chưa?” phải được tách khỏi “đã nhận bao nhiêu?”. Ví dụ yêu cầu 50 triệu, nhận 30 triệu:

| Chỉ tiêu quản lý | Kết quả theo dữ kiện |
|---|---:|
| Số yêu cầu ban đầu | 50.000.000 |
| Tiền đã nhận thật | 30.000.000 |
| Phần mục tiêu ứng trước chưa nhận | 20.000.000 |
| Nghĩa vụ ứng trước đang giữ nếu chưa sử dụng/hoàn | 30.000.000 |

Phần 20 triệu là chênh lệch giữa mục tiêu yêu cầu và thực nhận. Trong giả định chỉ có request noted item, nó không tự trở thành doanh thu, tiền ngân hàng hoặc khoản phải thu thương mại đã ghi sổ. Theo dõi phần này bằng dữ liệu yêu cầu và thu tiền; không suy ra chỉ bằng biểu tượng cleared của request.

Nếu có down payment chain, advanced down payment processing hoặc giải pháp ngành, cần tài liệu và kiểm thử riêng. Không mang quy tắc tự tạo residual request của một giải pháp chuyên biệt sang FI-AR thông thường.

## 8. Các nhánh số liệu cần hiểu

Các nhánh sau độc lập với nhau và độc lập với ca chính. Không cộng doanh thu, tiền hay số dư giữa các nhánh.

### 8.1. Ứng trước lớn hơn hóa đơn

Giả sử một hợp đồng khác nhận ứng trước 30 triệu, sau đó hóa đơn hợp lệ chỉ là 20 triệu. Doanh nghiệp cho phép dùng 20 triệu để thanh toán toàn bộ hóa đơn.

| Sự kiện | Ngân hàng lũy kế | Normal AR Nợ | Ứng trước Có còn giữ |
|---|---:|---:|---:|
| Nhận ứng trước 30 | 30 | 0 | 30 |
| Lập hóa đơn 20 | 30 | 20 | 30 |
| Áp dụng 20 | 30 | 0 | 10 |

Công ty còn giữ 10 triệu thuộc khách. Không thu thêm tiền cho hóa đơn 20 triệu đã được thanh toán đủ; cũng không tự đưa 10 triệu vào doanh thu. Cần quyết định theo hợp đồng: giữ cho giao dịch sau, chuyển phân bổ có cơ sở hoặc hoàn tiền.

Nếu việc hoàn 10 triệu được phê duyệt và đã thực trả theo quy trình phù hợp, logic giản lược là:

| Nợ | Có | Số tiền |
|---|---|---:|
| CU100 special G/L/R_ADV của nhánh | Ngân hàng | 10.000.000 |

Sau hoàn thực tế, nghĩa vụ ứng trước còn 0; tiền nhận ròng còn 20 triệu. Cách chọn item, clearing hoặc tạo phần dư kỹ thuật phụ thuộc chức năng sử dụng. Với áp dụng một phần, không ép yêu cầu “chứng từ ứng trước gốc bắt buộc phải còn open 10” nếu hệ thống đã tạo item phần dư hợp lệ; hãy theo chuỗi gốc và tổng phần chưa sử dụng.

### 8.2. Nhận 40, mới áp dụng 30 cho hóa đơn 100

Một nhánh khác nhận ứng trước 40 triệu, lập hóa đơn 100 triệu và mới được phép áp dụng 30 triệu:

~~~text
Normal AR còn = 100 - 30 = 70 triệu
Ứng trước còn giữ = 40 - 30 = 10 triệu
~~~

Số dư ròng của hai nhóm có thể là 60 triệu, nhưng không tự kết luận số đề nghị thanh toán là 60 triệu. Cần xác nhận 10 triệu còn lại có thuộc đúng hóa đơn và có được phép áp dụng không. Nếu sau đó áp dụng thêm 10 triệu hợp lệ, normal AR giảm từ 70 xuống 60; nếu 10 triệu dành cho đơn hàng khác thì phải giữ tách theo cơ sở đó.

Một báo cáo tổng khách hàng không thay thế quyết định phân bổ theo hợp đồng.

### 8.3. Một ứng trước dùng cho nhiều hóa đơn

Giả sử ứng trước 30 triệu được phép sử dụng cho hai hóa đơn: invoice A 40 triệu và invoice B 60 triệu. Doanh nghiệp phân bổ 12 triệu cho A, 18 triệu cho B.

| Đối tượng | Giá trị hóa đơn | Ứng trước áp dụng | Còn phải thu trước các khoản thu khác |
|---|---:|---:|---:|
| Invoice A | 40 | 12 | 28 |
| Invoice B | 60 | 18 | 42 |
| Tổng, triệu VND | 100 | 30 | 70 |

Điều kiện kiểm tra là tổng phần áp dụng không vượt số ứng trước còn có thể dùng và từng phần phải có tham chiếu đúng. Không gán toàn bộ 30 triệu cho cả A lẫn B chỉ vì cả hai hóa đơn cùng một customer.

Ngược lại, một hóa đơn cũng có thể sử dụng nhiều khoản ứng. Sổ theo dõi cần cho biết invoice nào đã dùng khoản nào và còn bao nhiêu, thay vì chỉ có cột “khách đã ứng tổng cộng”.

## 9. Đối chiếu ứng trước, công nợ và sổ cái

### 9.1. Lập cầu nối theo giá trị, không chỉ đếm trạng thái

Một bảng quản lý ứng trước hữu ích nên có ít nhất các cột sau:

| Nhóm | Dữ liệu |
|---|---|
| Nhận diện | Company code, customer, hợp đồng, order/item, đồng tiền |
| Yêu cầu | Request gốc, số yêu cầu, ngày đến hạn, thay đổi/hủy được duyệt |
| Tiền nhận | Chứng từ nhận, ngày hạch toán, số thực nhận, tham chiếu ngân hàng |
| Sử dụng | Hóa đơn, chứng từ chuyển/settlement, số đã áp dụng |
| Hoàn | Chứng từ hoàn, số tiền, bằng chứng thực trả, trạng thái ngân hàng |
| Phần còn lại | Số còn giữ, lý do chưa dùng, hướng xử lý tiếp |
| Dấu vết | Clearing document/date, chứng từ đảo và quan hệ với chứng từ gốc |

Với giả định không có thuế, tỷ giá hoặc điều chỉnh khác của ca:

~~~text
Ứng trước còn giữ cuối kỳ
= Ứng trước đầu kỳ
+ Tiền ứng trước thực nhận
- Ứng trước đã áp dụng
- Ứng trước đã hoàn thực tế
~~~

Nếu có bút toán điều chỉnh hợp lệ, trình bày thành dòng riêng có chứng từ giải thích. Không tự thêm một con số “điều chỉnh” để ép bảng khớp.

Đối với normal receivable của ca:

~~~text
Normal AR cuối kỳ
= Normal AR đầu kỳ
+ Hóa đơn và điều chỉnh tăng
- Credit memo/điều chỉnh giảm
- Ứng trước đã chuyển sang normal account
- Các khoản thanh toán normal khác
~~~

Các nhóm phải loại trừ nhau. Nếu một báo cáo đã đưa khoản chuyển ứng trước vào tổng normal credit, không trừ thêm lần nữa khi lập cầu nối từ tổng credit đó. Tiền nhận ban đầu ở special G/L cũng không đồng thời là “khoản thanh toán normal khác”.

### 9.2. Đối chiếu ba lớp

**Lớp thứ nhất: bằng chứng tiền và chứng từ nhận.** Tổng tiền ứng ghi sổ phải có nguồn giải thích: sao kê, chứng từ thu hoặc tài liệu hợp lệ của quy trình. Đọc trạng thái xử lý sao kê, tài khoản trung gian và số chứng từ FI liên quan. Nếu quy trình dùng tài khoản trung gian, một khoản đã ghi nhận cho customer có thể còn chờ đối chiếu với tài khoản ngân hàng thực. Khi đó không dùng riêng số dư ngân hàng chính để kết luận customer down payment chưa tồn tại.

**Lớp thứ hai: dòng khách hàng và phân bổ.** Lọc riêng normal item, special G/L item thực và noted item. Kiểm tra khách hàng, order/item, số đã dùng và số còn lại. Tổng đúng nhưng sai hợp đồng vẫn là sai lệch cần xử lý.

**Lớp thứ ba: sổ chi tiết và sổ cái.** Đối chiếu tổng giá trị có dấu của các dòng khách hàng đã ghi sổ với tài khoản tổng hợp tương ứng trong cùng phạm vi. Trong ca đơn giản, normal khớp R_AR và special khớp R_ADV. Không đưa noted request vào tổng số dư đã post.

Trong triển khai có nhiều ledger, đồng tiền, tài khoản thay thế hoặc bút toán định giá/phân loại lại cuối kỳ, cần giải thích từng thành phần cầu nối. Chênh lệch từ báo cáo khác phạm vi không tự chứng minh cơ chế reconciliation bị hỏng.

### 9.3. Khóa phạm vi báo cáo trước khi so số

| Tiêu chí | Cần thống nhất |
|---|---|
| Company code | Cùng pháp nhân hạch toán |
| Customer/payer | Cùng đối tượng hoặc cùng quy tắc gom nhóm đã xác định |
| Key date | Cùng ngày đánh giá số dư và trạng thái mở |
| Normal/special/noted | Biết nhóm nào được bao gồm, nhóm nào bị loại |
| Đồng tiền | So cùng currency type; không cộng các document currency khác nhau |
| Ledger/phạm vi sổ | Khi báo cáo có lựa chọn này, dùng phạm vi tương thích |
| Trạng thái | Open tại key date khác với chỉ open hiện tại |
| Tài khoản tổng hợp | Bao gồm đủ tài khoản thay thế thuộc phạm vi đối chiếu |
| Order/item | Không bỏ sót hoặc gom nhầm các phân bổ khác hợp đồng |
| Chứng từ đảo/clearing reset | Đọc chuỗi và ngày hiệu lực, tránh giữ cả bản bị đảo và bản thay thế như hai khoản còn hiệu lực |

Ví dụ báo cáo chỉ chọn normal items trong ngày 10/04/N của ca chính có thể hiện số dư 0, trong khi doanh nghiệp đã nhận 30 triệu ứng trước. Cần chọn thêm đúng nhóm special G/L để xem 30 triệu đó, không post lại vì báo cáo normal không hiện.

### 9.4. Trạng thái hiện tại và trạng thái tại key date

Ở ca chính, ngày 20/04/N nằm sau khi áp dụng 30 triệu nhưng trước khi thu 70 triệu vào 25/04/N. Theo quy ước item của ca, tại 20/04/N:

| Normal item còn mở tại key date | Giá trị có dấu |
|---|---:|
| INV-01 | +100.000.000 |
| TRF-01 phía normal | -30.000.000 |
| Tổng phải thu tại key date | +70.000.000 |

Đến sau 25/04/N, hai dòng đó có thể hiện trạng thái hiện tại là cleared. Báo cáo open tại 20/04/N vẫn cần phản ánh chúng vì ngày clearing thuộc sau key date. Nếu dùng bộ lọc “chỉ còn mở hiện tại”, người dùng có thể bỏ mất khoản 70 triệu phải thu tại thời điểm lịch sử.

Tương tự, nếu một settlement hoặc hoàn tiền được post sau ngày chốt, không tự lùi tác động của nó vào số dư ngày chốt chỉ vì quyết định nghiệp vụ đã có trước đó. Phải đọc ngày hạch toán và các điều chỉnh kỳ có cơ sở.

### 9.5. Diễn giải số dư cuối kỳ

Ba câu hỏi cần có ba câu trả lời:

1. **Khách còn phải trả bao nhiêu trên hóa đơn?** Dựa trên receivable và các khoản áp dụng hợp lệ.
2. **Doanh nghiệp còn giữ bao nhiêu tiền ứng chưa sử dụng?** Dựa trên special G/L và cầu nối ứng trước.
3. **Mục tiêu yêu cầu ứng trước còn chưa thu bao nhiêu?** Dựa trên yêu cầu đã được điều chỉnh/hủy hợp lệ và tiền nhận liên quan.

Chẳng hạn normal AR 0 và ứng trước Có 10 triệu không có nghĩa toàn bộ quan hệ đã kết thúc. Hóa đơn có thể đã thanh toán xong trong khi doanh nghiệp vẫn có nghĩa vụ xử lý 10 triệu đang giữ. Ngược lại, ứng trước bằng 0 và normal AR Nợ 70 triệu cho thấy đã dùng hết ứng trước nhưng khách chưa trả hết hóa đơn.

Không đưa request chưa nhận vào aging phải thu thương mại như một hóa đơn có số dư. Có thể cần báo cáo hạn yêu cầu ứng trước riêng; tên báo cáo và bộ lọc phải thể hiện mục đích đó.

## 10. Thuế, ngoại tệ, phí và chiết khấu

### 10.1. Tách bài toán thuế khỏi bài toán tiền ứng thuần

Ca học không phát sinh thuế để dễ đọc quan hệ ngân hàng — ứng trước — phải thu. Khi nghiệp vụ thực có thuế, phải xác định số yêu cầu và số nhận là gross hay net, mã thuế, thời điểm và cơ chế ghi nhận, cũng như bút toán thuế khi settlement hoặc hoàn.

Ứng dụng request của SAP có các trường số tiền, thuế và mã thuế; cách gross/net phụ thuộc quy trình được áp dụng. Vì vậy không sao chép trực tiếp bút toán hai dòng của ca thuần sang nghiệp vụ có thuế; xem [Post Customer Down Payment Requests](https://help.sap.com/docs/SAP_S4HANA_CLOUD/918bca53037f408f91a2295d04ac16bc/7fecd353ca9f4408e10000000a174cb4.html).

Trong một ca thuế thực tế, người học phải lập riêng số tiền khách chuyển, giá trị ứng trước thuần, phần thuế liên quan và tổng settlement. Chỉ chấp nhận kết quả khi tổng Nợ/Có và quan hệ với chứng từ thuế đều giải thích được. Quy định thuế áp dụng cần được chuyên trách xác nhận cho từng quốc gia và loại giao dịch.

### 10.2. Ngoại tệ

Nếu nhận ứng trước bằng USD rồi xuất hóa đơn bằng USD, không kết luận các giá trị nội tệ tại hai ngày phải giống nhau. Cần xác nhận phương pháp xử lý khoản ứng, tỷ giá và cấu hình kế toán của doanh nghiệp trước khi giải thích chênh lệch.

Khi đối chiếu, tách ít nhất:

- Giá trị theo đồng tiền chứng từ.
- Giá trị theo đồng tiền công ty và các đồng tiền báo cáo được sử dụng.
- Bút toán tỷ giá/định giá hoặc điều chỉnh có liên quan.
- Giá trị phần được sử dụng so với phần còn giữ.

Không cộng “30 triệu VND” với “1.000 USD” thành một tổng công nợ. Nếu chênh lệch chỉ xuất hiện ở currency type nội tệ, không tự đổi số tiền USD của khoản nhận để ép khớp.

### 10.3. Phí ngân hàng và chiết khấu

Giả sử khách dự kiến ứng 30 triệu nhưng ngân hàng chỉ ghi Có ròng 29,9 triệu do phí. Cần xác định khách có nghĩa vụ bù phí không, doanh nghiệp chịu phí hay số 29,9 triệu mới là tiền ứng được ghi nhận. Không tự nhận đủ 30 triệu special G/L nếu phần chênh lệch chưa có căn cứ kế toán.

Tương tự, không tự dùng dung sai hoặc chiết khấu để xóa phần ứng trước chưa nhận. Dung sai có thể giúp tự động xử lý nghiệp vụ được thiết kế; nó không thay thế quyết định về số tiền khách thực sự phải ứng.

## 11. Chẩn đoán lỗi và sửa đúng nguồn

### 11.1. Bảng khoanh vùng

| Hiện tượng | Bằng chứng nên xem trước | Hướng kiểm tra |
|---|---|---|
| Có request nhưng không thấy tiền | Sao kê và chứng từ nhận đã post | Phân biệt yêu cầu chưa được trả với tiền đã trả nhưng chưa ghi nhận |
| Đã nhận nhưng báo cáo khách bằng 0 | Bộ lọc normal/special/noted và company code | Khoản thu có thể nằm ở special G/L bị loại khỏi báo cáo |
| Có tiền nhưng R_ADV bằng 0 | Dòng customer, indicator, tài khoản tổng hợp thực tế | Khoản thu có thể đang ở normal on-account hoặc tài khoản làm rõ |
| Nhận tiền làm tăng REV | Simulation/chứng từ nhận và nguồn giao dịch | Kiểm tra có chọn nhầm nghiệp vụ hoặc tài khoản doanh thu không |
| Request cleared nhưng tiền nhận thiếu | Giá trị yêu cầu và chứng từ thu liên quan | Trạng thái request không đủ chứng minh thanh toán đủ |
| Có ứng nhưng final billing không đề xuất | Order/item, payer, trạng thái và phần còn sử dụng | Kiểm tra tính đủ điều kiện và tham chiếu của từng khoản ứng |
| Sau settlement vẫn còn special balance bằng toàn bộ tiền ứng | Chứng từ FI do billing sinh ra, dòng chuyển và clearing | Có thể settlement chưa post, sai phạm vi hoặc chưa xử lý special |
| Normal AR còn open dù tổng dư bằng 0 | Các dòng được chọn, ngày clearing và tài liệu clearing | Số dư 0 chưa chứng minh mọi dòng đã clearing |
| Công nợ bị Có sau khi khách trả đúng phần còn lại | Giá trị hóa đơn và lịch sử áp dụng ứng trước | Tìm việc hóa đơn đã bị trừ sẵn rồi lại áp dụng thêm |
| Sổ cái không khớp báo cáo customer | Key date, ledger/currency, tài khoản và bộ lọc | Chuẩn hóa phạm vi trước khi kết luận có lỗi dữ liệu |
| Cùng tiền nhận hiện hai lần | Tham chiếu ngân hàng, chứng từ thủ công và giao diện | Tìm ghi nhận trùng, tránh đảo nhầm một khoản thu hợp lệ khác |
| Hoàn tiền đã post nhưng khách chưa nhận | Trạng thái giao dịch ngân hàng và tài khoản trung gian | Bút toán kế toán và việc chuyển tiền hoàn thành là hai trạng thái |

Thứ tự chẩn đoán nên bắt đầu bằng dữ kiện giao dịch và chứng từ thực tế. Chỉ đề xuất đổi cấu hình khi đã chứng minh dữ liệu đúng, thao tác đúng và lỗi nằm ở điều khiển hoặc xác định tài khoản.

### 11.2. Nhận tiền sai khách hoặc sai order/item

Nếu cùng một khoản nhận 30 triệu đã vào ngân hàng nhưng được gán sai customer, việc sửa không được tạo một Nợ ngân hàng 30 triệu thứ hai mà không xử lý chứng từ sai. Cần xác định chức năng điều chỉnh hoặc đảo/ghi nhận lại được hỗ trợ, trạng thái clearing và liên kết sao kê trước khi thao tác.

Nếu customer đúng nhưng order/item sai, xem chức năng cho phép điều chỉnh tham chiếu, trạng thái và tác động SD. Không hứa rằng mọi trường tham chiếu đều có thể sửa sau post. Khi không được sửa trực tiếp, dùng quy trình chứng từ thích hợp có dấu vết.

Bản ghi xử lý cần thể hiện: tiền gốc nào, sai ở đâu, chứng từ sửa nào và tổng tiền cuối cùng vẫn chỉ là một khoản nhận 30 triệu.

### 11.3. Hủy hóa đơn đã áp dụng ứng trước

Trước khi hủy INV-01, lập sơ đồ phụ thuộc: hóa đơn đến từ đâu, settlement được sinh từ SD hay FI, dòng nào đã clearing và có khoản thu tiếp theo hay chưa. Quy trình hủy billing có settlement có thể xử lý nhiều chứng từ liên quan; SAP nêu khả năng hủy request và invoice có settlement trong phạm vi [Down Payment Processing Using Milestone Billing Plans](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/466fb6535fe6b74ce10000000a174cb4.html?q=billing+split).

Không mặc định một thao tác đảo FI thủ công sẽ đồng bộ đầy đủ trạng thái SD. Thực hiện theo ứng dụng nguồn và trình tự được hệ thống hỗ trợ; kiểm tra kết quả sau từng bước.

Trong mô hình giả định chỉ hủy hóa đơn và việc áp dụng, còn khoản tiền khách đã chuyển vẫn có thật, cần giải thích được tiền đang ở đâu sau điều chỉnh: trở lại ứng trước, thành khoản Có thông thường cần xử lý hoặc được hoàn theo quyết định được duyệt. Không cho rằng hủy hóa đơn đồng nghĩa tiền đã tự ra khỏi ngân hàng.

### 11.4. Hoàn tiền

Trước hoàn, xác nhận số chưa sử dụng thực sự còn được hoàn. Đối chiếu mọi settlement, refund và chứng từ đảo trước đó; không chỉ đọc giá trị gốc của khoản ứng.

Ví dụ nhận 30, đã sử dụng 20 thì phần còn lại tối đa theo số học của nhánh là 10, không phải 30. Nếu một refund 10 đã được xử lý ngân hàng, không lập lại chỉ vì một báo cáo cập nhật chậm. Kiểm tra chứng từ hoàn và trạng thái thực trả.

Sau hoàn, đối chiếu cả hai phía: nghĩa vụ với khách đã giảm đúng và ngân hàng/tài khoản trung gian đã được xử lý theo quy trình. Không dùng ghi trực tiếp vào R_ADV để ép số dư về 0 trong khi customer subledger vẫn còn item hoặc chưa có giao dịch hoàn thật.

## 12. Tổ chức kiểm chứng nghiệp vụ

### 12.1. Phân công trách nhiệm theo quyết định thực tế

| Bên tham gia | Kết quả cần cung cấp |
|---|---|
| Kinh doanh/SD | Điều khoản ứng trước, hợp đồng, order/item, billing plan và cơ sở áp dụng |
| FI-AR | Phân loại khoản nhận, hạch toán customer, theo dõi item và clearing |
| Ngân hàng/treasury | Bằng chứng nhận/hoàn, trạng thái sao kê và tài khoản trung gian |
| FI-GL/cấu hình | Xác định tài khoản, reconciliation và giải thích số dư tổng hợp |
| Người duyệt phân bổ/hoàn | Cơ sở sử dụng hoặc trả lại phần ứng còn giữ |

Một người có quyền post không tự động là người quyết định được lấy tiền ứng của hợp đồng A để trả hóa đơn hợp đồng B. Cơ sở phân bổ cần rõ trước khi thực hiện; cách phân quyền và phê duyệt tùy tổ chức.

### 12.2. Những ca kiểm chứng có giá trị

Khi thiết lập hoặc thay đổi quy trình, nên chọn các ca có thể phát hiện lỗi thật:

| Ca | Điều cần chứng minh |
|---|---|
| Chỉ có request | Không có số dư ngân hàng, normal AR hoặc ứng trước thực bị tăng do riêng request |
| Nhận ứng trước chưa có hóa đơn | Đi đúng customer special và tài khoản thay thế |
| Nhận thiếu yêu cầu | Số thực nhận được giữ chính xác, phần thiếu không bị ghi như tiền đã nhận |
| Áp dụng một phần | Phần dùng và phần còn giữ giải thích được, không bị dùng trùng |
| Hai order cùng customer | Ứng trước chỉ được đề xuất/áp dụng theo cơ sở phân bổ hợp lệ |
| Hóa đơn nhỏ hơn ứng trước | Hóa đơn hết nợ nhưng phần ứng còn lại vẫn được quản lý |
| Hủy sau settlement | Chuỗi nguồn và số dư sau hủy nhất quán |
| Báo cáo tại ngày trước clearing | Vẫn phản ánh đúng khoản còn mở tại thời điểm lịch sử |
| Giao diện gửi lại cùng khoản thu | Cơ chế và thao tác xử lý tránh ghi tiền hai lần |

Bằng chứng cần lưu là dữ kiện, chứng từ đã post, các dòng có dấu, tham chiếu và ngày clearing. Một ảnh “Post successful” không đủ chứng minh mọi tài khoản và phân bổ đều đúng.

## 13. Bài tập tự thực hành

Làm từng bài độc lập. Tất cả số liệu là giả định; đơn vị triệu VND, không có thuế, tỷ giá, phí, chiết khấu hoặc số dư đầu kỳ trừ khi đề nêu khác. Đọc đề và tự lập bút toán trước khi xem phần đối chiếu.

### Bài 1 — Phân loại và chứng minh

Đánh giá các nhận định sau là đúng hay sai trong mô hình của bài, đồng thời nêu chứng từ hoặc thông tin cần xem:

1. Có request 40 thì ngân hàng đã tăng 40.
2. Dòng customer special Có 25 và R_ADV Có 25 là tổng nghĩa vụ 50.
3. Khoản thu normal on-account tự động trở thành customer down payment chỉ vì có diễn giải “tiền ứng”.
4. Request cleared luôn chứng minh đã nhận đủ số yêu cầu.
5. Áp dụng ứng trước là một lần thu tiền mới.
6. Normal AR bằng 0 có thể đi cùng ứng trước chưa sử dụng còn 8.

### Bài 2 — Lập cầu nối và xem tại key date

Một hợp đồng có dữ kiện:

| Ngày năm N | Sự kiện |
|---|---|
| 01/06 | Request 48 |
| 05/06 | Nhận ứng trước thực tế 36, ghi đúng special G/L |
| 20/06 | Hóa đơn đầy đủ 120 |
| 20/06 | Áp dụng 30 từ khoản ứng, còn 6 chưa được phân bổ sử dụng |
| 28/06 | Thu thêm 90 qua normal customer; clearing hóa đơn cùng credit chuyển ứng |

Giả sử tại 20/06 dòng normal Có 30 vẫn mở cùng invoice Nợ 120 cho tới clearing 28/06.

Yêu cầu:

- Lập các bút toán có tác động số dư.
- Tính ngân hàng tăng lũy kế, normal AR, ứng trước còn giữ và doanh thu tại 25/06.
- Tính các chỉ tiêu trên sau 28/06.
- Tính phần mục tiêu request chưa nhận và giải thích nó có phải khoản phải thu thương mại đã ghi sổ không.
- Giải thích vì sao sau 28/06 vẫn chưa thể kết luận mọi nghĩa vụ ứng trước đã hết.

### Bài 3 — Hóa đơn nhỏ hơn ứng trước và hoàn tiền

Một hợp đồng khác nhận ứng trước 25, sau đó lập hóa đơn 18. Doanh nghiệp áp dụng 18 và hoàn thực tế 7 còn lại sau khi được duyệt.

Yêu cầu tính normal AR, ứng trước còn giữ và tiền nhận ròng sau mỗi bước. Nêu bút toán logic cho phần áp dụng và phần hoàn. Một đồng nghiệp đề nghị chuyển phần 7 vào doanh thu vì hóa đơn đã clearing; giải thích có đủ cơ sở theo đề không.

### Bài 4 — Đã có tiền nhưng tài khoản ứng trước bằng 0

Sao kê và chứng từ FI chứng minh doanh nghiệp đã nhận đúng một khoản 20 cho khách CU200. Dòng nhận tiền được post vào normal customer account; không có special G/L. Sau đó có hóa đơn 80, chưa có clearing. Báo cáo normal hiện invoice Nợ 80 và khoản nhận Có 20; R_ADV bằng 0.

Một người đề nghị tạo thêm chứng từ nhận customer down payment 20, Nợ ngân hàng/Có special G/L, để báo cáo ứng trước có số dư.

Yêu cầu:

- Tính normal AR đang có theo dữ kiện.
- Nêu vì sao giải pháp tạo thêm một khoản nhận độc lập là sai.
- Nêu các bằng chứng cần xem trước khi quyết định giữ như thanh toán normal hay điều chỉnh sang ứng trước.
- Phân biệt sai phân loại với sai số tiền ngân hàng.

### Bài 5 — SD thiếu khoản ứng được đề xuất

SO-X/item 10 có request 50. Khách trả lần đầu 20; trong luồng được áp dụng, request sau đó mang trạng thái cleared. Khách chuyển lần hai 30. FI ghi nhận đủ hai khoản special G/L, tổng 50, nhưng khoản thứ hai không có gán đúng SO-X/item 10. Chưa có khoản nào đã sử dụng hoặc hoàn. Final billing của item 10 chỉ đề xuất settlement 20.

Yêu cầu nêu:

- Tổng tiền ứng thực nhận và phần còn giữ trong FI.
- Lý do không kết luận khách còn thiếu 30 chỉ từ số đề xuất billing.
- Hướng kiểm tra để xử lý khoản 30 và điều kiện trước khi kỳ vọng settlement 50.
- Một thao tác có nguy cơ ghi nhận tiền trùng cần tránh.

### Bài 6 — Tìm giảm công nợ hai lần

Hợp đồng bán có giá trị đầy đủ 110. Khách đã ứng 35. Người dùng lập hóa đơn chỉ 75 vì đã trừ số ứng, rồi áp dụng tiếp 35 từ special sang normal. Sau đó khách trả thêm 75 theo thỏa thuận thanh toán.

Yêu cầu:

- Tính số dư normal cuối cùng theo chuỗi đang sai.
- So sánh doanh thu được ghi bởi hóa đơn với giá trị giao dịch của đề.
- Mô tả chuỗi giá trị đúng cần đạt.
- Giải thích vì sao không nên xóa chênh lệch bằng dung sai mà chưa sửa nguyên nhân.

## 14. Tự đối chiếu

### Đối chiếu Bài 1

| Câu | Kết luận | Lý do chính |
|---|---|---|
| 1 | Sai | Request noted item chưa chứng minh tiền thực nhận; cần chứng từ ngân hàng và FI nhận tiền |
| 2 | Sai | Sổ chi tiết và tài khoản tổng hợp phản ánh cùng giá trị 25 |
| 3 | Sai | Phải xem indicator, tài khoản thực tế và bản chất nghiệp vụ; diễn giải không đổi cách post |
| 4 | Sai | Có luồng request được clearing khi mới nhận một phần; phải đối chiếu giá trị thực nhận |
| 5 | Sai | Áp dụng chuyển quan hệ công nợ; không tạo tiền mới |
| 6 | Đúng | Hóa đơn có thể đã trả đủ trong khi còn khoản ứng cho nghĩa vụ khác hoặc chờ hoàn |

### Đối chiếu Bài 2

Bút toán có số dư:

| Sự kiện | Nợ | Có | Số tiền |
|---|---|---|---:|
| Nhận ứng | Ngân hàng | Customer special/R_ADV | 36 |
| Hóa đơn | Customer normal/R_AR | Doanh thu | 120 |
| Áp dụng | Customer special/R_ADV | Customer normal/R_AR | 30 |
| Thu cuối | Ngân hàng | Customer normal/R_AR | 90 |

Request 48 không thêm một bút toán số dư vào bảng.

| Chỉ tiêu | Tại 25/06 | Sau 28/06 |
|---|---:|---:|
| Ngân hàng tăng lũy kế | 36 | 126 |
| Normal AR Nợ | 90 | 0 |
| Ứng trước Có còn giữ | 6 | 6 |
| Doanh thu | 120 | 120 |

Tại 25/06, normal open items theo đề là invoice +120 và credit chuyển ứng -30, tổng +90. Sau 28/06, cộng khoản thu -90 và clearing normal đạt 0. Giá trị invoice gốc vẫn là 120; không tự gọi nó là residual invoice 90.

Phần mục tiêu request chưa nhận là 48 - 36 = 12. Theo giả định request noted item, 12 chưa phải tiền hoặc phải thu thương mại đã ghi sổ. Tiền nhận cuối 90 là thanh toán invoice theo đề; không tự gộp nó vào “đợt ứng trước đã nhận” để sửa lịch sử request.

Ứng trước còn 6 vì chỉ sử dụng 30 trong số 36. Ngân hàng tăng tổng 126 trong khi doanh thu 120 là phù hợp với việc còn giữ nghĩa vụ 6 ở nhánh này. Không kết luận thu thừa do lỗi chỉ từ chênh lệch đó; phải xử lý 6 theo hợp đồng.

### Đối chiếu Bài 3

| Sau bước | Normal AR Nợ | Ứng trước Có còn giữ | Ngân hàng tăng ròng |
|---|---:|---:|---:|
| Nhận 25 | 0 | 25 | 25 |
| Hóa đơn 18 | 18 | 25 | 25 |
| Áp dụng 18 | 0 | 7 | 25 |
| Hoàn thực tế 7 | 0 | 0 | 18 |

Áp dụng: Nợ customer special/R_ADV 18, Có customer normal/R_AR 18. Hoàn: Nợ customer special/R_ADV 7, Có ngân hàng 7 theo mô hình giản lược. Doanh thu do hóa đơn là 18.

Đề không có cơ sở để ghi 7 thành doanh thu. Trạng thái clearing hóa đơn chỉ trả lời nghĩa vụ thanh toán hóa đơn 18 đã được giải quyết; nó không làm mất nghĩa vụ xử lý khoản 7 còn giữ.

### Đối chiếu Bài 4

Normal AR hiện là 80 - 20 = 60. Ngân hàng thực chỉ tăng 20. Nếu tạo thêm chứng từ nhận ứng độc lập, ngân hàng ghi sổ có thể tăng tổng 40 dù thực tế chỉ nhận 20, còn nghĩa vụ special phát sinh thêm không phản ánh một khoản nhận mới.

Cần xem hợp đồng, thời điểm nhận so với hóa đơn và thực hiện nghĩa vụ, hướng dẫn phân loại, sao kê, chứng từ nhận gốc, indicator, tài khoản tổng hợp, clearing và liên kết giao diện. Nếu khoản nhận đúng bản chất là thanh toán normal, việc R_ADV bằng 0 không tự là lỗi. Nếu đáng lẽ phải là ứng trước, đó là vấn đề phân loại/phân bổ cần điều chỉnh theo quy trình, không phải thiếu một lần tiền vào.

Mục tiêu sau xử lý là một khoản tiền 20 được trình bày đúng và theo dấu được, không phải “cả normal lẫn special đều có 20”.

### Đối chiếu Bài 5

Tổng thực nhận là 20 + 30 = 50, phần chưa sử dụng/hoàn trong FI cũng là 50. Đề xuất settlement 20 mới phản ánh phần được nhận diện đủ điều kiện cho SO-X/item 10 theo dữ kiện.

Kiểm tra chứng từ thứ hai: customer/company code, special indicator, sales order/item và các tham chiếu cần thiết; kiểm tra trạng thái và điều kiện settlement của luồng. Chỉ kỳ vọng 50 khi cả hai khoản có phân bổ hợp lệ cho item 10, còn giá trị sử dụng và billing đáp ứng điều kiện.

Không post nhận lại 30 vì billing chưa đề xuất nó. Tiền đã được FI ghi nhận; cần giải quyết liên kết và điều kiện sử dụng, không tạo một giao dịch ngân hàng thứ ba.

### Đối chiếu Bài 6

Chuỗi sai tạo normal customer:

~~~text
75 - 35 - 75 = -35
~~~

Số cuối là Có 35. Hóa đơn đang ghi doanh thu 75, thiếu 35 so với giá trị đầy đủ 110 của đề. Không thể giải thích đây là một khoản overpayment hợp lệ khi chính giá trị hóa đơn đã được nhập sai theo dữ kiện.

Chuỗi giá trị đúng của mô hình:

~~~text
Hóa đơn đầy đủ: 110
Ứng trước áp dụng: 35
Phần khách trả tiếp: 75
Normal AR cuối: 110 - 35 - 75 = 0
Ứng trước còn giữ: 35 - 35 = 0
Ngân hàng nhận tổng: 35 + 75 = 110
Doanh thu theo hóa đơn: 110
~~~

Cách sửa kỹ thuật phụ thuộc chứng từ nguồn, clearing đã xảy ra và luồng SD/FI. Cần khôi phục giá trị hóa đơn và quan hệ ứng trước bằng quy trình được hỗ trợ; không tạo bút toán ngân hàng giả hoặc xóa số Có 35 bằng dung sai. Dung sai sẽ che nguyên nhân và có thể giữ sai cả doanh thu lẫn lịch sử thanh toán.

## 15. Tiêu chí hoàn thành một giao dịch ứng trước

Một hồ sơ ứng trước được kiểm chứng khi có thể đi từ tiền nhận đến nghĩa vụ còn giữ và đến hóa đơn đã sử dụng bằng chứng từ cụ thể. Người tiếp nhận hồ sơ phải trả lời được khách nào đã chuyển bao nhiêu, khoản đó thuộc giao dịch nào, đã dùng/hoàn bao nhiêu và còn xử lý bao nhiêu.

Với ca chính, kết quả cuối là nhận tổng 100 triệu, doanh thu 100 triệu, normal AR bằng 0 và ứng trước còn giữ bằng 0. Với ca có tiền ứng còn dư, tiêu chí hoàn thành hóa đơn có thể đạt trước khi nghĩa vụ ứng trước kết thúc. Ghi rõ hai trạng thái này giúp kế toán thu tiền, kinh doanh và người đối chiếu sổ cái thống nhất số cần hành động.

