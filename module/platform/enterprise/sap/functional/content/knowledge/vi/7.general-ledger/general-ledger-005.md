# Cấu hình tiền tệ cùng nguyên tắc quy đổi theo phạm vi hệ thống

## Mục tiêu bài học

Một giao dịch SAP có thể được nhập bằng USD, ghi nhận ở company code bằng VND và đồng thời có giá trị theo EUR phục vụ quản trị tập đoàn. Để kết quả có thể đối chiếu, người làm SAP Functional cần xác định mỗi số tiền thuộc loại tiền tệ nào, được tính từ nguồn nào, theo loại tỷ giá và ngày nào.

Sau bài học này, bạn có thể:

- Phân biệt mã tiền tệ, loại tiền tệ, đồng tiền chức năng và đồng tiền hiển thị.
- Xác định phạm vi cấu hình ở cấp hệ thống, company code và ledger.
- Thiết kế đường quy đổi với đủ nguồn, đích, loại tỷ giá, ngày hiệu lực, cách yết và tỷ lệ quy đổi.
- Tính kết quả kỳ vọng và giải thích khác biệt do nguồn quy đổi, ngày hoặc làm tròn.
- Kiểm chứng dữ liệu giữa chứng từ nghiệp vụ, journal entry và báo cáo mà không sửa cấu hình để che sai dữ liệu.

Tất cả tỷ giá và số tiền trong bài là dữ liệu minh họa, không phải tỷ giá thị trường hoặc hướng dẫn lựa chọn chính sách kế toán. Các ca độc lập và không cộng dồn với nhau. Bài không báo cáo một lần cấu hình hay kiểm thử SAP thực tế.

## 1. Một số tiền luôn cần đi cùng ngữ cảnh

Số “1.200” chưa đủ để đối chiếu. Cần biết:

- 1.200 đơn vị tiền nào?
- Là tiền chứng từ hay tiền company code?
- Thuộc ledger, công ty, chứng từ và kỳ nào?
- Là giá trị đã ghi sổ hay giá trị được báo cáo quy đổi khi chạy?
- Dùng tỷ giá, ngày và nguồn nào?
- Số đang hiển thị có theo đơn vị nghìn hoặc triệu không?

Ví dụ, 1.200 USD trên hóa đơn không được so trực tiếp với 30.000.000 VND trên sổ cái rồi gọi là sai. Hai giá trị có thể phản ánh cùng nghiệp vụ theo hai đồng tiền.

Ngược lại, hai cột cùng ghi EUR chưa chắc tương đương. Một cột có thể là số đã lưu trong một currency type của ledger; cột còn lại được quy đổi phục vụ hiển thị bằng tỷ giá tại ngày báo cáo. Cần đọc ý nghĩa cột trước khi so số.

Một bản ghi đối chiếu nên giữ bộ thông tin:

**Chứng từ/dòng → ledger → company code → currency type → currency key → amount → nguồn và quy tắc quy đổi.**

Không cộng nhiều loại tiền trong cùng một tổng nếu chưa có quy đổi được định nghĩa.

## 2. Các khái niệm cần phân biệt

### 2.1. Currency key và currency type

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Currency key | Mã đồng tiền cụ thể | VND, USD, EUR |
| Currency type | Vai trò của số tiền trong mô hình ghi nhận | 00 document, 10 company code, 30 group |
| Amount | Giá trị gắn với mã và loại tiền | 1.200 USD ở currency type 00 |
| Conversion settings | Cách tạo giá trị của loại tiền đích | Nguồn 00, rate type M, ngày hạch toán |
| Reporting/display currency | Tiền được chọn để trình bày trong một báo cáo | Hiển thị kết quả bằng EUR theo lựa chọn báo cáo |

Currency type 30 không phải mã USD. Trong một thiết kế, group currency có thể là USD; trong thiết kế khác có thể là EUR. Tương tự, currency type 10 có thể dùng các mã khác nhau ở những company code khác nhau theo thiết lập được hỗ trợ.

SAP phân biệt transaction currency và các currency type được quản lý, đồng thời cho phép dùng company code currency, group currency hoặc loại riêng làm functional currency trong phạm vi được hỗ trợ. Mã tiền tệ và loại tiền tệ là hai lớp khác nhau. [SAP Help – Currencies and Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/f22f2aca75404b5f84becb9b246023b2.html?q=extension+ledger).

### 2.2. Ba loại thường dùng

| Loại | Vai trò trong bài | Ví dụ độc lập |
|---|---|---|
| 00 – Document currency | Đồng tiền của giao dịch/chứng từ gốc | Hóa đơn 1.200 USD |
| 10 – Company code currency | Đồng tiền kế toán của company code | Giá trị tương ứng 30.000.000 VND |
| 30 – Group currency | Góc nhìn tiền tệ tập đoàn theo thiết kế | Giá trị tương ứng 1.080 EUR |

SAP S/4HANA còn có các loại tiền khác theo phạm vi sản phẩm và cấu hình. Không lấy danh sách loại của một edition để mặc định mọi loại đều được cấu hình tự do ở edition khác. [SAP Learning – Managing Currency Types](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-currency-types-1).

Group currency dùng cho một góc nhìn chung không có nghĩa mọi nhu cầu hợp nhất đều tự hoàn thành. Cần phân biệt ghi nhận song song trong kế toán với quy trình chuyển đổi và hợp nhất của công cụ báo cáo tương ứng.

### 2.3. Functional currency

Functional currency biểu thị đồng tiền của môi trường kinh tế chính theo quyết định nghiệp vụ. Nó không đồng nghĩa với đồng tiền người dùng thích xem trên màn hình.

Trong hướng dẫn Public Edition, functional currency được xác định ở cấp leading ledger và giống nhau qua các ledger của company code; có thể dùng loại 10, 30 hoặc loại riêng phù hợp. SAP có quy trình riêng cho thay đổi functional currency, nên không kết luận mọi thay đổi đều bị cấm hoặc đều là một thao tác sửa tự do. [SAP Help – Define Functional Currency](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/2eb17eee8caf41c7958b72de54874e22.html).

Trước khi cấu hình, cần có quyết định nghiệp vụ rõ ràng và kiểm tra hệ quả với những quy trình sẽ dùng. Chọn một loại làm functional currency không tự tạo thêm toàn bộ dữ liệu lịch sử hoặc bảo đảm mọi báo cáo đều trình bày giống nhau.

## 3. Xác định phạm vi hệ thống trước khi sửa

### 3.1. Bảng phạm vi cần lập

| Lớp | Cần xác minh |
|---|---|
| Edition và release | Public Edition, Private Edition hoặc hệ thống S/4HANA khác; khả năng hỗ trợ hiện hành |
| Landscape | Môi trường nguồn, kiểm thử và vận hành; nơi duy trì dữ liệu tỷ giá |
| Hệ thống/client | Thiết lập hoặc dữ liệu tỷ giá nào dùng chung |
| Company code | Đồng tiền company code, nhu cầu loại bổ sung và phạm vi nghiệp vụ |
| Ledger | Những currency type nào được cập nhật trong từng tổ hợp company code–ledger |
| Chứng từ/giao dịch | Tiền nhập, ngày, tỷ giá hoặc số tiền người dùng cung cấp |
| Báo cáo | Currency type, tiền hiển thị, ngày quy đổi, đơn vị hiển thị và bộ lọc |

SAP Help nêu tỷ giá áp dụng cho các company code trong cùng phạm vi hệ thống được quản lý. Vì vậy, cập nhật một bản ghi tỷ giá không tự giới hạn tác động ở công ty đã báo lỗi. [SAP Help – Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/8c01d153c9684608e10000000a174cb4.html).

Hãy kiểm tra những company code, giao diện và quy trình dùng chung loại tỷ giá/cặp tiền. Một tỷ giá sai có thể tác động nhiều giao dịch mới dù sự cố ban đầu chỉ xuất hiện ở một hóa đơn.

### 3.2. Thiết kế theo company code–ledger

Lập bảng cho từng phạm vi:

| Company code | Ledger | Loại tiền | Mã tiền | Nguồn quy đổi | Loại tỷ giá | Ngày dùng |
|---|---|---|---|---|---|---|
| C100 | 0L | 10 | VND | Theo thiết lập áp dụng | Đã xác minh | Đã xác minh |
| C100 | 0L | 30 | EUR | Đã xác minh | Đã xác minh | Đã xác minh |
| C100 | Ledger khác nếu có | Loại liên quan | Mã thực tế | Đã xác minh | Đã xác minh | Đã xác minh |

Không điền “giống 0L” khi chưa đọc quan hệ thực tế. Cùng mã EUR ở hai ledger chưa đủ chứng minh cùng nguồn và cùng nguyên tắc tính.

Nếu mục tiêu là so sánh hai ledger trên cùng cơ sở tiền tệ, kiểm tra tính nhất quán của các conversion settings. Nếu khác biệt có chủ đích, ghi lý do và kỳ vọng thay vì sửa cho số bằng nhau.

SAP hướng dẫn cấu hình currency type theo phạm vi toàn cục hoặc company code và gán vào ledger; những thiết lập khác nhau có thể tạo giá trị khác nhau cho cùng mã tiền. [SAP Help – Define Settings for Currency Types](https://help.sap.com/docs/SAP_S4HANA_ONPREMISE/651d8af3ea974ad1a4d74449122c620e/684debc96ee04bb2851df533e2fa8574.html).

### 3.3. Giới hạn Public Edition cần kiểm tra sớm

Trong CBC, group currency là một phần primary finance settings và là quyết định cần rà soát trước khi lưu theo giới hạn của hoạt động. Không chọn giá trị tạm rồi mặc định sửa lại sau triển khai. [SAP Help – Specifying Primary Finance Settings](https://help.sap.com/docs/CENTRAL_BUSINESS_CONFIGURATION/55c9333eed324cd284f6c4e5dab8462f/27a01436bfd244da8ce29b567813994d.html).

Public Edition có hoạt động tạo loại tiền bổ sung nhưng có giới hạn về số loại và trạng thái company code trên toàn landscape. SAP yêu cầu kiểm tra dữ liệu đã phát sinh và điều kiện liên quan actual costing trước khi thêm. Không lấy thao tác bổ sung ở hệ thống mới làm hướng dẫn trực tiếp cho công ty đã vận hành. [SAP Help – Create Additional Currency Types](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5485fb2fbc7e488c8b85b22ee754c7d9.html).

Đặc biệt, SAP nêu không thể đổi source currency type giữa 00 và 10 cho company code đã có postings trong production. Đây là thay đổi nguyên tắc ghi nhận, không phải sửa một tỷ giá hằng ngày. [SAP KBA 3776091 – Source currency type in Define Currency Settings for Ledgers and Company Codes](https://userapps.support.sap.com/sap/support/knowledge/en/3776091).

Nếu hệ thống đã có dữ liệu, cần đánh giá phương án được hỗ trợ. Không tự xóa dữ liệu kế toán hoặc dùng thao tác reset để vượt điều kiện của một thay đổi cấu trúc.

## 4. Một quy tắc quy đổi đầy đủ gồm những gì?

Không ghi yêu cầu là “dùng tỷ giá 25.000” mà thiếu đơn vị và ngày. Tối thiểu cần có:

| Thành phần | Câu hỏi |
|---|---|
| Amount nguồn | Bao nhiêu, mang dấu gì và thuộc loại tiền nào? |
| Source currency | Từ USD, VND hay một loại tiền khác? |
| Target currency | Sang mã tiền nào, cập nhật loại tiền nào? |
| Exchange rate type | Dùng loại tỷ giá nào theo thiết kế? |
| Conversion date | Lấy document date, posting date hay translation date? |
| Valid From | Bản ghi tỷ giá nào hiệu lực cho ngày cần tính? |
| Quotation | Trực tiếp hay gián tiếp theo cặp tiền đang dùng? |
| Translation ratio | Đơn vị nguồn/đích mà tỷ giá đại diện là bao nhiêu? |
| Rounding | Số lẻ của đồng tiền, mức tính và quy tắc ứng dụng? |
| Manual input | Có tỷ giá hoặc amount được nhập/cấp từ giao diện không? |

Các hoạt động cấu hình SAP phân biệt kiểm tra rate type, translation ratio, standard quotation và currency settings cho ledger/company code. Tỷ giá vận hành được duy trì qua các ứng dụng phù hợp; đây là các phần việc liên quan nhưng khác nhau. [SAP Help – Configuring Currencies and Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/401df9d215e541c2ad2b065c48f6ce3c.html?q=group+currency).

### 4.1. Exchange rate type

Rate type phân biệt tập tỷ giá phục vụ mục đích đã thiết kế. Ví dụ, tỷ giá giao dịch và tỷ giá dùng cho một công việc đánh giá có thể được quản lý theo các loại phù hợp.

SAP Help mô tả M là loại dùng cho posting và clearing trong quy trình chuẩn được tài liệu trình bày. Tuy nhiên, một currency type bổ sung hoặc một công việc khác cần được đối chiếu theo settings thực tế; không suy mọi phép quy đổi trong toàn hệ thống đều chỉ dùng M. [SAP Help – Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/8c01d153c9684608e10000000a174cb4.html).

Khi chẩn đoán, tìm đúng loại. Một bản ghi USD/VND ở loại B không chứng minh loại M đã có dữ liệu, dù cặp tiền và ngày giống nhau.

### 4.2. Ngày quy đổi và ngày hiệu lực

Cần tách:

- **Document date:** ngày trên chứng từ theo nghiệp vụ.
- **Posting date:** ngày ghi sổ và cơ sở xác định kỳ.
- **Translation date:** ngày được dùng cho quy đổi khi được nghiệp vụ/ứng dụng hỗ trợ.
- **Valid From của tỷ giá:** ngày bắt đầu hiệu lực của bản ghi.

Trong luồng FI ngoại tệ được SAP mô tả, nếu không nhập ngày quy đổi khác, hệ thống có thể lấy tỷ giá theo posting date; translation date hoặc tỷ giá nhập tay là các yếu tố cần kiểm tra. Bản ghi hiệu lực trước ngày cần dùng có thể được áp dụng, không nhất thiết phải có một dòng đúng ngày đó. [SAP Help – Posting Documents in a Foreign Currency](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/2f2bd353c6244308e10000000a174cb4.html).

Không áp dụng nguyên xi quy tắc ngày của FI thủ công cho mọi bước MM, SD hoặc giao diện. Trước tiên xác định trường ngày và quy tắc của ứng dụng đang tạo số tiền.

### 4.3. Direct và indirect quotation

Với cặp **From USD → To EUR**, một biểu diễn trực tiếp có thể là:

> 1 USD = 0,90 EUR.

Một biểu diễn gián tiếp tương đương về mặt toán học là:

> 1 EUR = 1 / 0,90 USD ≈ 1,111111 USD.

Khi đó:

- Quy đổi trực tiếp: amount USD × 0,90.
- Quy đổi theo biểu diễn gián tiếp trên: amount USD ÷ 1,111111… .

Đây là phép minh họa khi tỷ lệ đơn vị đã được nêu rõ. Trong hệ thống, đọc các trường From, To và quotation thay vì chỉ nhìn số.

SAP định nghĩa direct trong Currency Exchange Rates là số đơn vị To Currency cho một đơn vị From Currency; indirect biểu diễn quan hệ theo chiều ngược. Cần tôn trọng quy ước của cặp tiền và ứng dụng. [SAP Help – Direct and Indirect Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/b4ee140eadb044cca34529f7c25f1e9b.html).

Một số âm trong cách lưu kỹ thuật không có nghĩa tỷ giá kinh tế âm; SAP có quy ước lưu thể hiện quotation. Không đưa dấu từ một bảng kỹ thuật sang ô nhập nghiệp vụ nếu chưa đọc định dạng của công cụ/API. [SAP KBA 3323804 – Direct and Indirect Quotation](https://userapps.support.sap.com/sap/support/knowledge/en/3323804).

### 4.4. Translation ratio và đơn vị tỷ giá

Một tỷ giá có thể được trình bày cho 1, 100 hoặc số đơn vị khác của đồng tiền nguồn. Hãy viết lại thành một quan hệ có đơn vị trước khi tính.

Ví dụ toán học độc lập:

> 100 JPY = 0,67 USD.

Với amount 50.000 JPY, số USD là:

**50.000 ÷ 100 × 0,67 = 335 USD.**

Nếu đọc 0,67 như giá trị cho 1 JPY, kết quả sẽ là 33.500 USD, sai gấp 100 lần.

Tổng quát, nếu quan hệ đã chuẩn hóa là **A đơn vị nguồn = B đơn vị đích**, thì:

**Amount đích = Amount nguồn × B ÷ A.**

Đây là công thức theo quan hệ kinh tế đã viết rõ, không phải công thức chép trực tiếp mọi trường rate/factor kỹ thuật của SAP. Khi nhập, phải đọc ý nghĩa các trường From factor, To factor và quotation của đúng hoạt động.

Không đổi ratio để ép một chứng từ về số tiền mong muốn nếu nguyên nhân là nhập sai tỷ giá. Kiểm tra toàn bộ bộ dữ liệu cặp tiền, rate type, hiệu lực và cách yết.

## 5. Chọn nguồn quy đổi phù hợp

Với một loại tiền đích, nguồn quy đổi có thể là document currency hoặc company code currency theo cấu hình hỗ trợ. Hai đường đi không nhất thiết tạo cùng số tiền nếu dùng tỷ giá khác, ngày khác hoặc có làm tròn.

### 5.1. Hai đường đi minh họa

Giả sử chứng từ 1.200 USD, company code currency VND và group currency EUR.

**Đường A: USD → EUR trực tiếp**

- 1 USD = 0,90 EUR.
- 1.200 × 0,90 = **1.080 EUR**.

**Đường B: USD → VND → EUR**

- 1 USD = 25.000 VND.
- 1 EUR = 27.500 VND.
- 1.200 USD → 30.000.000 VND.
- 30.000.000 ÷ 27.500 = 1.090,909090… → **1.090,91 EUR** nếu làm tròn 2 chữ số.

Chênh **10,91 EUR** sau làm tròn. Nó cho thấy hai bộ tỷ giá không tạo cùng quan hệ chéo. Chưa đủ để kết luận một chứng từ sai; phải xác định thiết kế dùng đường nào và bản ghi thực tế đã áp dụng.

Không đổi ngẫu nhiên USD/EUR để làm kết quả đường B khớp với đường A. Quy tắc nguồn và dữ liệu tỷ giá phải có căn cứ thống nhất.

### 5.2. Dùng bảng quy tắc thay cho suy luận

| Loại tiền đích | Mã tiền | Source type | Rate type | Date basis | Phạm vi |
|---|---|---|---|---|---|
| Loại cần quy đổi | EUR | 00 hoặc 10 đã xác minh | Loại đã thống nhất | Ngày được cấu hình | Global hoặc company code |
| Loại bổ sung nếu có | CHF minh họa | Nguồn được hỗ trợ | Loại thực tế | Ngày thực tế | Tổ hợp ledger/company code |

Hướng dẫn tạo loại bổ sung của SAP cho phép xác định nguồn, exchange rate type và date basis, rồi gán loại tiền vào tổ hợp ledger/company code. Phải kiểm tra cả phần định nghĩa lẫn phần gán; tạo tên currency type chưa làm nó tự cập nhật ở mọi ledger. [SAP Help – Create Additional Currency Types](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/5485fb2fbc7e488c8b85b22ee754c7d9.html).

## 6. Ca kiểm chứng ngày và số tiền ghi sổ

### 6.1. Dữ kiện ca

Giả sử một bút toán FI thử nghiệm:

| Dữ kiện | Giá trị |
|---|---|
| Company code | C100 |
| Ledger cần đối chiếu | 0L |
| Tiền chứng từ | USD |
| Amount nguồn | 1.200 USD |
| Company code currency | VND |
| Group currency | EUR |
| Document date | 08/12/2026 |
| Posting date | 15/12/2026 |
| Tỷ giá nhập tay | Không có |
| Ngày quy đổi của ca | Posting date |
| Nguồn quy đổi sang group currency | Document currency |
| Rate type | M theo thiết kế minh họa |
| Thuế, phí và chia dòng bổ sung | Không có trong phép tính ca |

Bảng tỷ giá minh họa đã được chuẩn hóa theo quan hệ kinh tế:

| Valid From | USD → VND | USD → EUR |
|---|---|---|
| 01/12/2026 | 1 USD = 24.500 VND | 1 USD = 0,92 EUR |
| 12/12/2026 | 1 USD = 25.000 VND | 1 USD = 0,90 EUR |

Không có bản ghi khác thay đổi hiệu lực trong khoảng này.

### 6.2. Kỳ vọng theo thiết kế

Ngày dùng là 15/12 nên áp dụng bản ghi hiệu lực từ 12/12:

- Currency 00: **1.200 USD**.
- Currency 10: 1.200 × 25.000 = **30.000.000 VND**.
- Currency 30: 1.200 × 0,90 = **1.080 EUR**.

Nếu người kiểm tra dùng document date 08/12, họ sẽ tính:

- 1.200 × 24.500 = **29.400.000 VND**.
- 1.200 × 0,92 = **1.104 EUR**.

Sai lệch so với kỳ vọng của ca là **600.000 VND** và **24 EUR**. Đây là dấu hiệu cần kiểm tra ngày quy đổi, không tự động là bằng chứng tỷ giá bị nhập sai.

### 6.3. Bằng chứng cần đọc

Từ chính chứng từ và dữ liệu cấu hình, ghi:

1. Currency key và amount nguồn.
2. Posting date, document date, translation date nếu có.
3. Rate type và bản ghi hiệu lực được dùng.
4. Tỷ giá hoặc amount có được cấp tay/giao diện không.
5. Company code, ledger và source type.
6. Amount đã lưu theo từng currency type.
7. Điều kiện làm tròn và các dòng phát sinh.

Nếu ứng dụng không hiển thị đủ thông tin, dùng ứng dụng hiển thị chứng từ, công cụ phân tích hoặc người có quyền phù hợp. Không sửa một rate cho đến khi tìm ra trường hợp tính sai thật sự.

Các kỳ vọng trên dựa trên giả định ca. Nếu nguồn quy đổi group currency thực tế là 10, bạn phải tính theo đường tương ứng trước khi đánh giá.

## 7. Làm tròn và số chữ số tiền tệ

### 7.1. Phân biệt ba loại khác biệt

| Loại | Ví dụ | Cách kiểm tra |
|---|---|---|
| Độ chính xác tỷ giá | Nghịch đảo bị làm tròn quá sớm | So rate đầy đủ và quan hệ kinh tế |
| Số lẻ của amount | Đồng tiền đích có quy tắc số chữ số được cung cấp | Đọc thiết lập/định nghĩa tiền tệ và số thật |
| Mức tổng hợp | Quy đổi từng dòng rồi cộng khác cộng trước rồi quy đổi | So granularity và thứ tự tính |

Trong Public Edition, SAP cung cấp các mã tiền theo ISO và giới hạn khả năng tự thay số chữ số tiền tệ. Không thay định nghĩa đồng tiền để làm một báo cáo khớp số, cũng không tạo một mã giả cho đồng tiền thật. [SAP Help – Currencies and Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/f22f2aca75404b5f84becb9b246023b2.html?q=extension+ledger).

### 7.2. Ví dụ toán học về mức tổng hợp

Giả sử đích hiển thị 2 chữ số lẻ, ba dòng đều có 1 USD và tỷ giá minh họa 1 USD = 0,3333 EUR.

- Quy đổi/làm tròn từng dòng: 0,33 + 0,33 + 0,33 = **0,99 EUR**.
- Cộng 3 USD rồi quy đổi: 3 × 0,3333 = 0,9999 → **1,00 EUR**.

Chênh **0,01 EUR** phát sinh từ thứ tự tổng hợp và làm tròn. Ví dụ không khẳng định mọi ứng dụng SAP dùng một trong hai cách; nó cung cấp câu hỏi cần kiểm tra.

Không tự ghi thêm dòng 0,01 EUR để ép hai báo cáo khớp khi chưa hiểu cơ sở tính. Cũng không dùng làm tròn như lời giải thích chung cho chênh lệch lớn. Chênh gấp 100 lần thường cần ưu tiên kiểm tra ratio, đơn vị hiển thị hoặc ánh xạ số tiền.

### 7.3. Số liệu tích hợp và số hiển thị

Với file/API, xác định:

- Amount dùng dạng số ngoài hệ thống hay dạng kỹ thuật nào?
- Trường currency key có đi cùng đúng amount không?
- Số dấu phẩy/chấm và dấu âm theo định dạng nào?
- Tài liệu giao diện có yêu cầu giá trị ở từng loại tiền không?
- Khi một trường trống hoặc được cấp rõ, hệ thống tính hay tiếp nhận thế nào?

Không nhân hoặc chia 100 chỉ vì thấy số khác giao diện. Cần đọc hợp đồng dữ liệu và ví dụ của chính API/migration object đang dùng. Lỗi mapping có thể giữ nguyên tỷ giá đúng nhưng làm amount sai.

## 8. Cấu hình cấu trúc và duy trì tỷ giá là hai công việc khác nhau

### 8.1. Cấu hình cấu trúc

Bao gồm lựa chọn loại tiền, mã tiền ở phạm vi được hỗ trợ, nguồn quy đổi, loại tỷ giá, date basis và gán ledger/company code.

Cần có:

- Yêu cầu nghiệp vụ và các báo cáo cần dùng.
- Phạm vi hệ thống cùng các giới hạn edition.
- Quyết định trước/sau và lý do.
- Đánh giá dữ liệu đã tồn tại.
- Kế hoạch kiểm thử và triển khai.

Không tự đổi company code currency, group currency hoặc source type trong một công ty đang vận hành để sửa chênh lệch của một chứng từ.

### 8.2. Duy trì tỷ giá vận hành

Bao gồm bản ghi theo rate type, cặp tiền, quotation, ratio và Valid From.

Cần kiểm soát:

1. Nguồn dữ liệu tỷ giá đã được doanh nghiệp chọn.
2. Tần suất và thời điểm cập nhật.
3. Người nhập hoặc giao diện nạp.
4. Kiểm tra một mẫu quy đổi có đơn vị.
5. Readback sau lưu/import.
6. Phạm vi ảnh hưởng và bằng chứng xử lý sai sót.

Tỷ giá và thiết lập tại test cần được chuẩn bị theo kế hoạch. Không mặc định import transport cấu trúc sẽ đưa cả dữ liệu tỷ giá mới nhất vào mọi môi trường. Đối chiếu các đối tượng được chuyển và những phần phải duy trì riêng.

Khi cập nhật, chú ý Valid From. Ghi đè một ngày hiệu lực cũ có thể làm các giao dịch mới có ngày quy đổi trong quá khứ dùng dữ liệu khác. Cần đánh giá các bước chưa hạch toán, xử lý nền và giao dịch ghi lùi ngày trong phạm vi liên quan.

## 9. Chứng từ cũ, đánh giá ngoại tệ và thanh toán

Cập nhật tỷ giá không có nghĩa journal entry đã hạch toán tự viết lại amount cũ. Cần tách:

- Quy đổi lúc ghi nhận giao dịch.
- Đánh giá ngoại tệ tại một key date.
- Chênh lệch khi thanh toán/clearing.
- Quy đổi để trình bày báo cáo.

Đây là các sự kiện có mục đích và quy tắc riêng. Nếu có sai dữ liệu đã hạch toán, xử lý theo quy trình điều chỉnh được hỗ trợ, không chỉ đổi rate rồi cho rằng lịch sử đã đúng.

### 9.1. Minh họa chênh lệch phát sinh ở thanh toán

Ca độc lập: phải trả 1.000 USD, đã ghi ban đầu theo 25.000 VND/USD, tương ứng 25.000.000 VND. Khi thanh toán đầy đủ, tỷ giá dùng trong giả định là 25.300 VND/USD, bỏ qua phí và mọi đánh giá ngoại tệ đã thực hiện trước đó.

- Khoản tiền theo tỷ giá thanh toán: **25.300.000 VND**.
- Chênh so với giá trị ban đầu: **300.000 VND**.

Theo giả định khoản phải trả, đây là phần tăng nghĩa vụ tính bằng VND cần được xử lý theo thiết kế chênh lệch tỷ giá. Không đổi tỷ giá của hóa đơn ban đầu thành 25.300 chỉ để hai thời điểm có cùng số.

SAP phân biệt chênh lệch đánh giá open item theo kỳ với chênh lệch khi clearing; phương pháp và cơ chế posting phải theo chức năng đang triển khai. [SAP Help – Valuation of Open Items in Foreign Currencies](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/6c4ed7531a4d424de10000000a174cb4.html?locale=en-US&q=reset+transaction+data&state=PRODUCTION&version=2608.500).

Bài này không hướng dẫn chọn phương pháp đánh giá hoặc tài khoản chênh lệch. Mục tiêu là tránh nhầm một chênh lệch có căn cứ theo thời điểm với lỗi cấu hình ban đầu.

## 10. Kiểm chứng giữa các phân hệ

### 10.1. Mua hàng và công nợ nhà cung cấp

Đối chiếu tiền của đơn mua hàng, hóa đơn nguồn, chứng từ kế toán và payment nếu nằm trong phạm vi kiểm tra. Các bước khác ngày có thể dùng thông tin tỷ giá khác theo thiết kế.

Trước khi gọi chênh lệch là lỗi, xác định:

- Amount và currency của chứng từ nào đang được so?
- Giá trị thuần, thuế, chi phí phụ hay tổng?
- Có tỷ giá cố định hoặc giá trị cấp riêng không?
- Ngày nào quyết định quy đổi ở bước đang xem?
- Có số dư GR/IR, chênh lệch giá hoặc chênh lệch tỷ giá cần phân biệt không?

Không gộp mọi chênh lệch giữa nhận hàng và hóa đơn thành tỷ giá.

### 10.2. Bán hàng và công nợ khách hàng

Kiểm tra giá/tiền của đơn, billing và FI. Một đơn và một hóa đơn có thể khác ngày, lượng hoặc điều kiện nên số tiền không nhất thiết giống nhau.

Cần tách tiền bán, thuế, amount theo currency type và amount hiển thị trong báo cáo. Việc billing lưu được chưa chứng minh journal entry đã tạo đúng các cột tiền.

### 10.3. CO, sản xuất và logistics

Với phân bổ chi phí hoặc quyết toán, không áp dụng máy móc tỷ giá nhập tay của chứng từ bên ngoài. Cần đọc nguyên tắc của giao dịch nội bộ và loại tiền thực tế được quản lý.

Với tồn kho, chi phí sản xuất và các báo cáo tổng hợp, đối chiếu cùng phạm vi định giá, ngày, loại tiền và đơn vị. Một báo cáo logistics quy đổi để hiển thị có thể không bằng giá trị đã ghi trong functional currency. SAP lưu ý display currency không bảo đảm đối chiếu trực tiếp với số dư tài chính theo một loại tiền khác. [SAP KBA 3729318 – Currencies and Functional Currency Handling in Public Edition](https://userapps.support.sap.com/sap/support/knowledge/en/3729318).

Nếu cần một báo cáo mới, xác định rõ nó dùng amount đã lưu hay tính lại. Không gọi cột tính lại là “group currency posted amount” nếu đó không phải nguồn dữ liệu của cột.

## 11. Quy trình thiết lập và kiểm thử

### Bước 1 — Chốt bản đồ tiền tệ

Ghi document currencies dự kiến, company code currency, group currency và loại bổ sung nếu cần. Xác định functional currency theo quyết định nghiệp vụ, không theo thiết lập cá nhân.

### Bước 2 — Chốt conversion settings

Với mỗi loại đích, ghi nguồn, rate type, date basis, phạm vi global/company code và ledger áp dụng. Đọc các giới hạn trước khi lưu.

### Bước 3 — Chuẩn bị dữ liệu tỷ giá

Xác minh cặp tiền, quotation, ratio và Valid From. Viết một quan hệ kinh tế dễ đọc để kiểm tra đầu vào.

### Bước 4 — Tính kỳ vọng độc lập

Tính amount theo từng bước và làm tròn tại mức được thiết kế. Không lấy số từ màn hình rồi đặt lại làm kỳ vọng.

### Bước 5 — Kiểm thử trong môi trường phù hợp

Dùng các trường hợp:

| Ca | Điều cần chứng minh |
|---|---|
| Tiền chứng từ khác tiền công ty | Quy đổi và lưu amount đúng |
| Tiền chứng từ trùng tiền công ty | Không tạo sai amount hoặc nguồn cho loại khác |
| Ngày trước/sau một Valid From | Chọn đúng bản ghi hiệu lực |
| Không có rate đúng ngày nhưng có rate trước | Hành vi phù hợp quy tắc tra cứu của ứng dụng |
| Direct/indirect và ratio khác 1:1 | Quy đổi theo đúng đơn vị |
| Amount nhỏ hoặc nhiều dòng | Làm tròn và tổng hợp được giải thích |
| Cùng chứng từ qua nhiều ledger | Các currency type và quy tắc được đối chiếu |
| Giao dịch tích hợp đại diện | Dữ liệu chủ, chứng từ và FI thống nhất theo thiết kế |

Nếu cho nhập tay rate/amount, thêm ca riêng. Không dùng kết quả của ca nhập tay để chứng minh hệ thống tự chọn tỷ giá đúng.

### Bước 6 — Đọc kết quả cuối và kiểm tra phạm vi dùng chung

Đọc journal entry, nguồn tỷ giá và báo cáo cùng điều kiện. Kiểm tra ít nhất một phạm vi dùng chung có thể bị ảnh hưởng khi thay đổi dữ liệu tỷ giá hoặc cấu hình global.

### Bước 7 — Ghi nhận kết luận và dữ liệu hiện hữu

Tách điều đã sửa cho giao dịch tương lai với những chứng từ đã tạo cần xử lý. Ghi rõ chưa xác minh nếu còn thiếu quyền hoặc dữ liệu.

## 12. Bảng chẩn đoán sai lệch

| Hiện tượng | Ưu tiên kiểm tra |
|---|---|
| Amount lệch gấp 100 hoặc 1.000 lần | Ratio, đơn vị hiển thị, decimal scaling và mapping API |
| Đúng USD nhưng VND sai | Ngày, rate type, quotation, rate nhập tay/amount cấp riêng |
| VND đúng nhưng EUR khác kỳ vọng | Source type và đường quy đổi sang EUR |
| Hai ledger cùng EUR nhưng khác số | Conversion settings, thời điểm và phạm vi dữ liệu |
| Test đúng, production sai | Rate/ratio hiệu lực, cấu hình đã áp dụng và dữ liệu môi trường |
| Báo cáo khác journal entry | Currency type, display currency, ngày quy đổi, mức tổng hợp |
| Tỷ giá vừa cập nhật nhưng chứng từ cũ không đổi | Phân biệt dữ liệu tỷ giá với amount đã ghi sổ |
| Một cặp rate có nhưng hệ thống vẫn báo thiếu | Chiều cặp, rate type, ratio, thời hạn và quy tắc tra cứu |
| User chỉ đổi tiền hiển thị mà tổng đổi | Quy đổi báo cáo và đơn vị hiển thị; không suy bút toán bị sửa |
| Chênh lúc clearing | Tỷ giá theo thời điểm, amount nguồn và các xử lý đánh giá trước đó |

Không sửa cấu hình rộng chỉ để làm một dòng hết sai. Tìm điểm đầu tiên mà amount hoặc currency key khác căn cứ nghiệp vụ.

## 13. Bài tập tự thực hành

### Bài 1 — Nhận diện loại và mã

Company code ghi VND, group currency là EUR; hóa đơn gốc 2.000 USD.

1. Currency type 00, 10 và 30 tương ứng với mã nào trong ca?
2. Có thể gọi EUR là currency type không?
3. Vì sao chọn USD làm display currency chưa chứng minh hệ thống đã có thêm một loại tiền ghi sổ?

### Bài 2 — Ngày và hiệu lực

Bút toán 2.000 USD có posting date 16/12/2026. Thiết kế dùng posting date, không có rate nhập tay. Rate M:

- Từ 01/12: 1 USD = 24.800 VND.
- Từ 14/12: 1 USD = 25.100 VND.

1. Amount VND kỳ vọng là bao nhiêu?
2. Document date 10/12 có tự làm kết quả đổi không?
3. Nếu thực tế ra 49.600.000 VND, cần kiểm tra gì?

### Bài 3 — Ratio

Một quan hệ minh họa ghi 100 JPY = 0,65 USD. Quy đổi 80.000 JPY.

1. Số USD là bao nhiêu?
2. Nếu người nhập đọc tỷ giá như cho 1 JPY, kết quả sai thế nào?
3. Trước khi sửa rate, phải đọc những trường nào?

### Bài 4 — Nguồn quy đổi

Chứng từ 500 USD; 1 USD = 25.000 VND; 1 USD = 0,90 EUR; 1 EUR = 27.500 VND.

1. Quy đổi USD → EUR trực tiếp ra bao nhiêu?
2. Quy đổi qua VND ra bao nhiêu EUR, làm tròn 2 chữ số?
3. Vì sao hai số khác chưa đủ kết luận cấu hình sai?

### Bài 5 — Làm tròn

Ba dòng đều 1 USD; tỷ giá 0,3333 EUR/USD; đích làm tròn 2 chữ số.

1. Tổng sau khi quy đổi/làm tròn từng dòng?
2. Kết quả cộng trước rồi quy đổi?
3. Cần kiểm tra điều gì trước khi ghi một dòng bù chênh?

### Bài 6 — Thay đổi cấu trúc khi đã vận hành

Company code đã có postings production. Người dùng muốn đổi source currency từ 10 sang 00 để báo cáo group currency giống một bảng tính.

1. Có thể coi đây là sửa rate thường kỳ không?
2. Cần đối chiếu những giới hạn và dữ kiện nào?
3. Vì sao chỉ thấy số ở bảng tính “đẹp hơn” chưa đủ làm căn cứ?

### Bài 7 — Thanh toán

Khoản phải trả 800 USD đã ghi theo 25.000 VND/USD. Thanh toán đầy đủ theo giả định 25.250 VND/USD; bỏ qua phí và đánh giá trước đó.

1. Giá trị ghi ban đầu và giá trị thanh toán là bao nhiêu?
2. Chênh là bao nhiêu VND?
3. Có nên đổi rate lịch sử của hóa đơn để hai số bằng nhau không?

## 14. Gợi ý tự đối chiếu

### Bài 1

Trong ca: 00 là USD, 10 là VND, 30 là EUR. EUR là currency key; 30 là currency type.

Display currency là lựa chọn trình bày theo ứng dụng. Muốn chứng minh có loại tiền ghi sổ phải đọc cấu hình và amount đã lưu trong phạm vi ledger/company code.

### Bài 2

2.000 × 25.100 = **50.200.000 VND**.

Theo giả định dùng posting date, document date 10/12 không tự đổi quy tắc. 49.600.000 = 2.000 × 24.800 cho thấy cần kiểm tra date basis, translation date, rate nhập tay, dữ liệu hiệu lực và quy trình nguồn. Chưa nên đổi bản ghi mới khi chưa xác định nguyên nhân.

### Bài 3

80.000 ÷ 100 × 0,65 = **520 USD**.

Nếu đọc cho 1 JPY, kết quả thành **52.000 USD**, lớn gấp 100 lần. Đọc From/To currency, quotation, ratio, rate type và Valid From; chuẩn hóa thành quan hệ có đơn vị trước khi kết luận.

### Bài 4

Trực tiếp: 500 × 0,90 = **450 EUR**.

Qua VND: 500 × 25.000 = 12.500.000 VND; 12.500.000 ÷ 27.500 = **454,55 EUR** sau làm tròn.

Cần biết source type và bộ tỷ giá được thiết kế. Hai đường đang dùng quan hệ chéo khác nhau, nên so số mà không so quy tắc là thiếu.

### Bài 5

Từng dòng: 0,33 × 3 = **0,99 EUR**. Tổng trước: 3 × 0,3333 = 0,9999 → **1,00 EUR**.

Cần kiểm tra mức tính, quy tắc làm tròn, dữ liệu nguồn và cách báo cáo tổng hợp. Không tự ghi bù chỉ vì hai cách tính khác nhau.

### Bài 6

Đây là thay đổi cấu trúc nguyên tắc quy đổi. Cần kiểm tra edition/release, dữ liệu đã ghi production, giới hạn source type và toàn bộ ảnh hưởng đến kế toán.

Bảng tính phải có cùng nguồn, ngày, rate type, ratio và mức làm tròn mới là đối chứng phù hợp. Nếu khác quy tắc, số “đẹp hơn” không chứng minh hệ thống sai.

### Bài 7

Ban đầu: 800 × 25.000 = **20.000.000 VND**.

Thanh toán: 800 × 25.250 = **20.200.000 VND**.

Chênh **200.000 VND** theo giả định khoản phải trả. Không sửa rate lịch sử để che chênh giữa hai thời điểm. Cần xử lý theo thiết kế clearing và chênh lệch tỷ giá áp dụng.

## 15. Những điểm cần giữ khi làm việc thực tế

- Một amount phải gắn với currency key, currency type và phạm vi ledger/company code.
- Chốt cấu trúc tiền tệ trước mốc hạn chế thay đổi; tách khỏi duy trì rate vận hành.
- Mỗi phép quy đổi cần nguồn, đích, rate type, ngày, quotation và ratio rõ ràng.
- Viết lại tỷ giá thành quan hệ có đơn vị để phát hiện sai chiều hoặc sai hệ số.
- Đọc số đã ghi sổ riêng với số quy đổi để hiển thị.
- Không kỳ vọng cập nhật rate sẽ tự sửa lịch sử chứng từ.
- Kiểm thử cả đường quy đổi, ranh giới hiệu lực và mức làm tròn.
- Đối chiếu dữ liệu chủ, chứng từ và bút toán trước khi sửa một thiết lập dùng chung.

Cấu hình tiền tệ có thể kiểm chứng khi mỗi con số đều truy được về nguồn và quy tắc tạo ra nó. Đó là cơ sở để các nhóm tài chính, chi phí, mua hàng, bán hàng, sản xuất và logistics giải thích được sai lệch thay vì chỉ cố làm các báo cáo hiện cùng một tổng.
