# Phân biệt tiền tệ chứng từ, công ty và báo cáo

> **Trọng tâm bài học:** phân biệt số tiền giao dịch, số tiền company code và căn cứ tiền báo cáo để chọn đúng measure từ SAP đến dashboard. **Nguyên tắc cốt lõi:** chỉ đối chiếu hoặc cộng số tiền khi đã giữ đúng cặp amount–currency, vai trò tiền tệ và tập dòng cùng ngữ cảnh; cùng nhãn USD không chứng minh hai số có cùng căn cứ.

## Mục tiêu học tập

1. Phân biệt mã tiền VND/EUR/USD với currency type và vai trò của số tiền trong chỉ tiêu.
2. Lập mapping amount–currency, khóa dòng và căn cứ báo cáo để không chọn nhầm số đã lưu với số quy đổi lại.
3. Tính các subtotal hợp lệ theo tiền giao dịch, tiền company code và tiền báo cáo của bộ chứng từ mẫu.
4. Truy vết chênh lệch do chọn căn cứ, dấu hoặc hạt dữ liệu, thay vì điều chỉnh tỷ giá hay tolerance để ép khớp.
5. Thiết kế tiêu chí nghiệm thu cho thiếu mã tiền, thiếu measure, export và phạm vi quyền.

Một báo cáo có hai cột đều ghi USD vẫn có thể trả về hai số đúng nhưng trả lời hai câu hỏi khác nhau. Một cột lấy số USD đã được ghi nhận theo tiền tệ tập đoàn; cột kia quy đổi lại số tiền chứng từ sang USD theo chính sách phân tích. Nếu chỉ nhìn ký hiệu tiền và tổng cuối cùng, người phân tích rất dễ sửa một kết quả đúng thành sai.

Bài học này dùng chứng từ giả lập để phân biệt ba góc nhìn tiền tệ trong sản phẩm dữ liệu SAP. Phạm vi là nhận diện ngữ nghĩa, chọn đúng cặp số tiền–mã tiền và đối chiếu được số liệu; không hướng dẫn thay đổi cấu hình sổ cái hay thực hiện đánh giá lại ngoại tệ cuối kỳ. Những công thức, tên trường logic và số liệu ví dụ dưới đây là thiết kế học tập, không phải dữ liệu doanh nghiệp hay cam kết về một API SAP cụ thể.

## 1. Ba câu hỏi trước khi đọc một số tiền

Khi nhận một chỉ tiêu tài chính từ SAP S/4HANA, hãy yêu cầu câu trả lời riêng cho ba câu hỏi:

1. **Giao dịch được lập bằng tiền gì?** Đây là góc nhìn tiền tệ chứng từ/giao dịch.
2. **Công ty đang ghi nhận số đó bằng tiền gì?** Đây là góc nhìn tiền tệ công ty, trong bài gọi chính xác hơn là tiền tệ company code.
3. **Báo cáo cần trình bày bằng tiền gì, và số đó được lấy hoặc tính như thế nào?** Đây là lựa chọn tiền tệ báo cáo.

Ba câu hỏi có thể cùng trả về một mã tiền, nhưng không vì thế mà thành một khái niệm.

### 1.1. Tiền tệ chứng từ hoặc giao dịch

Trong ngữ cảnh ghi nhận FI của bài này, đó là loại tiền thể hiện giá trị giao dịch được hạch toán. Hóa đơn 1.000 USD cho một company code dùng VND vẫn có góc nhìn chứng từ là USD. Người đối chiếu giao dịch với hóa đơn cần cặp số tiền–mã tiền này.

Khi đi từ hóa đơn bán hàng, đơn mua, chứng từ kế toán tới dòng Universal Journal, không tự mặc định mọi trường có chữ `DocumentCurrency` hoặc `TransactionCurrency` thuộc cùng đối tượng và cùng phạm vi số tiền. Trước hết xác định loại chứng từ, nguồn dữ liệu, khoản mục và ý nghĩa measure. Ví dụ tổng hóa đơn gồm thuế không tự nhiên bằng dòng doanh thu chưa thuế chỉ vì cả hai cùng USD.

### 1.2. Tiền tệ company code

Đây là tiền tệ được cấu hình cho company code trong bối cảnh kế toán liên quan. Một khoản hạch toán ngoại tệ có thể đồng thời có số tiền ở tiền chứng từ và ở tiền company code.

Không suy mã tiền chỉ từ quốc gia hoặc tên công ty. Dùng dữ liệu/cấu hình được xác nhận. Hai company code có thể cùng tiền tệ; hai company code cũng có thể khác tiền tệ. Nhãn “local currency” chỉ có ý nghĩa khi biết nó là local của đơn vị nào và được ánh xạ từ trường nào.

### 1.3. Tiền tệ báo cáo

Trong bài, **tiền tệ báo cáo là đơn vị trình bày được hợp đồng báo cáo lựa chọn**, không phải tên của một currency type mặc định duy nhất áp dụng cho mọi sản phẩm SAP. Báo cáo USD có thể:

- Đọc số USD đã được lưu ở một loại tiền song song, chẳng hạn group currency trong cấu hình đang xét.
- Quy đổi số tiền company code sang USD trong lớp phân tích.
- Quy đổi số tiền giao dịch sang USD theo một chính sách quản trị đã công bố.

Ba cách có thể khác số. Cần chỉ rõ cách nào được sử dụng, không chỉ đặt `Display Currency = USD` rồi coi việc đối chiếu đã hoàn tất.

## 2. Phân biệt mã tiền và loại tiền

SAP dùng **currency key/code** để biểu diễn đồng tiền, chẳng hạn VND, EUR, USD; **currency type** biểu diễn vai trò của góc nhìn tiền tệ trong kế toán. Các mã chuẩn thường gặp là 00 cho document currency, 10 cho company code currency và 30 cho group currency. Có những loại khác và có thể có loại được cấu hình thêm; tập loại tiền thực sự khả dụng phải được kiểm tra theo edition, release, ledger và company code. [SAP Learning: Managing Currency Types](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-currency-types-1)

| Thuộc tính | Câu hỏi trả lời | Ví dụ | Không được suy ra |
|---|---|---|---|
| Mã tiền | Số này mang đơn vị tiền gì? | USD | Chắc chắn là group currency |
| Currency type | Vai trò tiền tệ kế toán nào? | 10 | Luôn là VND |
| Company code | Góc nhìn đơn vị kế toán nào? | VN01 | Luôn giống mọi công ty ở Việt Nam |
| Ledger | Đang xem phạm vi sổ nào? | 0L trong bộ mẫu | Mọi sổ đều có cùng số và cấu hình |
| Cách tạo số | Đọc giá trị lưu hay quy đổi lại? | Đọc số type 30 | Có thể tái tạo bằng tỷ giá hiện tại |
| Đơn vị trình bày | Người đọc đang xem bằng tiền gì? | Báo cáo USD | Đã biết loại tiền nguồn và đường quy đổi |

Ví dụ hai company code giả lập:

| Company code | Tiền tệ company code, type 10 | Tiền tệ tập đoàn, type 30 trong mẫu | Tiền chứng từ có thể gặp |
|---|---|---|---|
| VN01 | VND | USD | USD, VND và các tiền được phép khác |
| DE01 | EUR | USD | EUR, USD và các tiền được phép khác |

Từ bảng này chỉ được kết luận rằng type 10 của VN01 và DE01 khác mã tiền, còn type 30 trong mẫu cùng USD. Không được kết luận rằng cứ có trường tiền tệ type 30 thì báo cáo đã hợp nhất, hay số ở tất cả sổ đều giống nhau.

### 2.1. Các cặp dễ nhầm

- **Company code currency và functional currency:** không tự coi là đồng nghĩa trong mọi triển khai. Tài liệu SAP S/4HANA Cloud cho phép xác định functional currency từ những currency type được hỗ trợ, không chỉ type 10. Muốn đáp ứng yêu cầu liên quan functional currency phải kiểm tra cấu hình và chính sách kế toán của hệ thống cụ thể. [SAP Help: Define Functional Currency](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/2eb17eee8caf41c7958b72de54874e22.html)
- **Group currency và báo cáo hợp nhất:** có số group currency mới giải quyết một góc nhìn đơn vị tiền. Việc chọn phạm vi, nguyên tắc kế toán, điều chỉnh và loại trừ nội bộ vẫn là yêu cầu khác.
- **Group currency và nhãn Global Currency:** cần đọc tài liệu của đúng CDS/query. Không ánh xạ bằng sự giống nhau của tên tiếng Anh rồi bỏ qua cấu hình thực tế. Tài liệu Journal Entry Item Browser mô tả những khả năng cấu hình của global currency trong SAP S/4HANA on-premise. [SAP Help: Journal Entry Item Browser](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/09f09ff897f14129a97ad16a2a81e4d7.html)
- **Local currency trong SAC và type 10 trong nguồn:** local currency của một model phụ thuộc mô hình và thuộc tính tiền tệ của đơn vị được dùng. Chỉ gọi đó là type 10 của S/4HANA khi mapping đã chứng minh điều này.

## 3. Đơn vị tối thiểu để trao đổi dữ liệu: số tiền đi cùng mã tiền

Số `1000` không phải một số tiền tự đủ. Ít nhất phải biết:

```text
Số tiền có nghĩa = giá trị + mã tiền + vai trò/ngữ nghĩa của measure
```

Để đối chiếu được, còn cần khóa dòng nguồn, company code, ledger nếu áp dụng, phạm vi chứng từ/tài khoản, kỳ/ngày, quy tắc dấu và mốc dữ liệu.

### 3.1. Hợp đồng trường logic

Bảng dưới là hợp đồng do bài học đặt ra. Đây không phải danh sách trường được đảm bảo tồn tại trong mọi CDS.

| Trường logic | Ý nghĩa | Cặp bắt buộc | Nguồn/biến đổi |
|---|---|---|---|
| `TransactionAmount` | Giá trị khoản mục trong tiền giao dịch | `TransactionCurrency` | Đọc measure nguồn, giữ quy tắc dấu đã xác nhận |
| `CompanyAmount` | Giá trị cùng khoản mục trong tiền company code | `CompanyCurrency` | Đọc measure nguồn tương ứng |
| `GroupAmountStored` | Giá trị cùng khoản mục trong loại tiền tập đoàn đã lưu của mẫu | `GroupCurrency` | Đọc nguồn; không tự quy đổi lại |
| `ReportAmount` | Giá trị theo hợp đồng báo cáo đang chọn | `ReportCurrency` | Hoặc copy measure lưu đúng nghĩa, hoặc tính theo chính sách có tên |
| `ReportBasis` | Căn cứ tạo `ReportAmount` | Phiên bản định nghĩa | Ví dụ `STORED_GROUP` hay `DOC_TO_USD_POLICY_D` |

Nếu hợp đồng chọn `STORED_GROUP`, `ReportAmount` không phải một phép tính ngoại tệ mới. Nó là cách công bố lại số nguồn đã được xác nhận. Nếu chọn chính sách quy đổi, phải lưu đủ căn cứ tái hiện phép tính; không ghi đè số nguồn.

### 3.2. Liên kết ngữ nghĩa trong CDS

ABAP CDS dùng `@Semantics.amount.currencyCode` để liên kết amount field với trường mã tiền. Annotation khai báo quan hệ đơn vị; nó không thay phép quy đổi. [SAP Help: ABAP CDS — Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html)

Phác thảo phần projection dưới đây chỉ minh họa quan hệ, không phải CDS entity đầy đủ để kích hoạt:

```abap
@Semantics.amount.currencyCode: 'TransactionCurrency'
TransactionAmount,
TransactionCurrency,

@Semantics.amount.currencyCode: 'CompanyCurrency'
CompanyAmount,
CompanyCurrency
```

Gắn `CompanyCurrency` vào `TransactionAmount` không biến USD thành VND. Nó làm người nhận hiểu sai đơn vị. Tương tự, đổi tên một cột từ `LocalAmount` sang `USD Amount` không tạo ra dữ liệu USD.

Khi sử dụng CDS chuẩn, chọn đúng measure và currency reference từ metadata/tài liệu của nguồn được hỗ trợ. Chẳng hạn tài liệu Operational Journal Entry Item - Cube phân biệt measure tiền giao dịch và tiền company code; việc có hai measure trong một nguồn không có nghĩa chúng được phép cộng lẫn. [SAP Help: Operational Journal Entry Item - Cube](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/54b2fdbc55dc46ea82afd64b6f2f17bf.html)

### 3.3. Giữ cả số lưu và số phân tích

Một mô hình tốt không cần xóa số gốc để chỉ còn số báo cáo. Có thể giữ nhiều cặp amount–currency và cho báo cáo chọn góc nhìn rõ ràng.

```mermaid
flowchart LR
    A["Khoản mục nguồn có khóa"] --> B["Số giao dịch và mã tiền"]
    A --> C["Số company code và mã tiền"]
    A --> D["Số group đã lưu và mã tiền"]
    D --> E["Báo cáo theo STORED_GROUP"]
    B --> F["Quy đổi theo chính sách báo cáo"]
    F --> G["Số báo cáo và tiền đích"]
    E --> H["Đối chiếu theo đúng căn cứ"]
    G --> H
```

Hai nhánh báo cáo chỉ nên được đặt cạnh nhau nếu nhãn cho thấy chúng có căn cứ khác nhau. Không lấy nhánh này làm chuẩn của nhánh kia mà chưa thống nhất hợp đồng.

## 4. Cộng được trong điều kiện nào?

Cùng mã tiền là điều kiện cần để cộng số tiền trực tiếp có ý nghĩa, nhưng chưa đủ. Hai cột USD vẫn có thể khác chỉ tiêu, dấu, kỳ, ledger, phiên dữ liệu hoặc cách định giá.

### 4.1. Tổng theo tiền giao dịch

Nếu tập nguồn có USD và EUR, báo cáo có thể hiển thị các nhóm riêng:

```text
USD: tổng những dòng có TransactionCurrency = USD
EUR: tổng những dòng có TransactionCurrency = EUR
```

Không gọi tổng hai số này là “tổng doanh thu USD”. Nếu muốn một số duy nhất, phải chọn một căn cứ tiền chung và quy tắc phù hợp. Việc ẩn cột mã tiền không làm các nhóm trở thành cùng đơn vị.

### 4.2. Tổng theo tiền company code

Trong bộ mẫu, tổng VN01 là VND và tổng DE01 là EUR. Không cộng hai tổng rồi gắn VND hoặc “local currency” chung.

Nếu hai company code đều dùng EUR thì về đơn vị có thể cộng, nhưng vẫn phải chứng minh chỉ tiêu và phạm vi được định nghĩa để cộng. Ví dụ bỏ lọc ledger hoặc trộn số dư đầu kỳ với phát sinh có thể làm sai dù mọi dòng cùng EUR.

### 4.3. Tổng theo tiền báo cáo

Đối với một chỉ tiêu cộng được và tập dòng đã cố định:

```text
ReportTotal = SUM(ReportAmount)
```

chỉ hợp lệ khi mọi dòng được đưa về cùng `ReportCurrency`, cùng `ReportBasis` và cùng các điều kiện định nghĩa liên quan. Không trộn nửa tập theo group amount lưu, nửa tập theo tỷ giá mới, rồi ghi một nhãn USD duy nhất.

Các engine có thể biểu diễn ô tổng nhiều tiền bằng cách khác nhau. Ví dụ tài liệu SAC mô tả trường hợp không có giá trị tổng ở cấp cha khi hiển thị source/local currencies của các thành viên có tiền khác nhau. Vì vậy, ô tổng trống không tự chứng minh rằng không có giao dịch; phải phân biệt dữ liệu nguồn với khả năng tổng hợp theo đơn vị. [SAP Help: Display Currencies in Tables](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e9b55be3771b40c59ce960f8d3773725.html)

### 4.4. Không dùng tổng bút toán toàn chứng từ làm tổng chỉ tiêu

Một chứng từ kế toán cân đối có thể có tổng debit/credit bằng 0 theo cách biểu diễn dấu. Điều này không có nghĩa doanh thu, chi phí hay công nợ của chứng từ là 0. Cần chọn đúng tài khoản/khoản mục tạo measure.

Bộ mẫu ở phần sau chỉ lấy **một tập dòng doanh thu đã chuẩn hóa dấu**. Nó không phải danh sách toàn bộ dòng Nợ/Có của từng chứng từ. Quy ước này ngăn việc vô tình cộng cả khoản doanh thu và dòng đối ứng vào cùng chỉ tiêu.

## 5. Ví dụ hoàn chỉnh: hai công ty, ba góc nhìn tiền tệ

### 5.1. Hợp đồng chỉ tiêu

Nhóm phân tích cần báo cáo phát sinh doanh thu thuần của VN01 và DE01. Họ thống nhất:

- Chỉ lấy sáu khoản mục được liệt kê bên dưới; các ID là khóa logic duy nhất trong mẫu.
- Cùng ledger `0L`, năm tài chính 2027, kỳ 01; tất cả đã ghi sổ trước snapshot `2027-01-31T23:00:00Z`.
- Đây là số phát sinh doanh thu chưa thuế, không phải số dư công nợ hay tổng tiền hóa đơn gồm thuế.
- Số dương tăng doanh thu, số âm giảm doanh thu; dấu đã được chuẩn hóa một lần trong lớp nguồn.
- VN01 có tiền company code VND; DE01 có EUR. Type 30 của cả hai trong mẫu là USD.
- Báo cáo chính dùng **số group USD đã lưu**, căn cứ `STORED_GROUP`; không tái quy đổi tại thời điểm xem.
- Các số tiền đã là giá trị nghiệp vụ theo mã tiền, không phải số thô còn chờ xử lý hệ số lưu trữ. Dùng số thập phân chính xác, không suy tỷ giá từ nhãn rút gọn.
- Tất cả số liệu và tỷ lệ là giả lập. Không sử dụng chúng làm tỷ giá thị trường hoặc quy tắc kế toán cho hệ thống thật.

### 5.2. Sáu dòng dữ liệu nguồn

Dấu chấm trong bảng là phân tách hàng nghìn. Mỗi ô số tiền luôn phải được đọc cùng mã tiền ngay bên cạnh.

| ID | Company code | Tham chiếu giả lập | Tiền giao dịch | Mã tiền GD | Tiền company code | Mã tiền CC | Group đã lưu | Mã tiền group |
|---|---|---|---:|---|---:|---|---:|---|
| R01 | VN01 | VN-A/001 | 1.000 | USD | 25.000.000 | VND | 1.000 | USD |
| R02 | VN01 | VN-B/001 | 12.500.000 | VND | 12.500.000 | VND | 500 | USD |
| R03 | VN01 | VN-C/001 | -200 | USD | -5.000.000 | VND | -200 | USD |
| R04 | DE01 | DE-A/001 | 800 | EUR | 800 | EUR | 880 | USD |
| R05 | DE01 | DE-B/001 | 500 | USD | 450 | EUR | 495 | USD |
| R06 | DE01 | DE-C/001 | -100 | EUR | -100 | EUR | -110 | USD |

Bảng không yêu cầu người học tính lại số công ty để thay thế số nguồn. Nó cho sẵn cả ba góc nhìn để kiểm tra việc chọn trường. Trong một bàn giao thực tế, những cặp số này phải truy được tới nguồn SAP cùng khóa và cùng ngữ cảnh.

### 5.3. Đọc một dòng, không cộng ba giá trị

R01 mô tả cùng một đóng góp doanh thu theo các góc nhìn:

```text
R01 — góc giao dịch:       +1.000 USD
R01 — góc company code:   +25.000.000 VND
R01 — góc group đã lưu:    +1.000 USD
```

Không cộng `1000 + 25000000 + 1000`. Đó không phải ba giao dịch độc lập. Nếu chuyển dữ liệu sang dạng dài, phải giữ `AmountBasis` hoặc `CurrencyType` trong khóa/phạm vi chọn để không đếm lại cùng khoản mục nhiều lần.

R02 là giao dịch nội tệ của VN01 nên số giao dịch và số công ty cùng `12.500.000 VND`. Sự trùng nhau ở một dòng không cho phép xóa một loại trường khỏi mô hình nếu các dòng khác còn cần phân biệt.

### 5.4. Các tổng đúng theo tiền giao dịch

```text
USD = R01 + R03 + R05
    = 1.000 - 200 + 500
    = 1.300 USD

VND = R02
    = 12.500.000 VND

EUR = R04 + R06
    = 800 - 100
    = 700 EUR
```

Kết quả là **ba nhóm tiền**, không phải một số tiền tổng chung. Phép cộng số học không có đơn vị `12.502.000` là bẫy kiểm thử: nó cộng 1.300 USD, 12.500.000 VND và 700 EUR. Không được công bố số này như một KPI tiền tệ hợp lệ.

### 5.5. Các tổng đúng theo tiền company code

```text
VN01 = 25.000.000 + 12.500.000 - 5.000.000
     = 32.500.000 VND

DE01 = 800 + 450 - 100
     = 1.150 EUR
```

`32.501.150` không phải tổng tiền local của hai công ty có thể sử dụng. Đó chỉ là kết quả cộng số không giữ đơn vị.

### 5.6. Tổng đúng theo hợp đồng báo cáo chính

Mọi dòng group lưu trong mẫu đều là USD và cùng căn cứ. Vì vậy:

```text
VN01 = 1.000 + 500 - 200 = 1.300 USD
DE01 = 880 + 495 - 110   = 1.265 USD
Toàn phạm vi             = 2.565 USD
```

Các subtotal công ty phải cộng lại bằng 2.565 USD. Người dùng chỉ được xem VN01 phải nhận 1.300 USD; người chỉ được xem DE01 nhận 1.265 USD. Khác tổng vì khác phạm vi quyền không phải lỗi tiền tệ, và không được sửa bằng cách mở thêm quyền ngoài yêu cầu.

### 5.7. R05: cùng mã USD vẫn có thể khác số

R05 có giao dịch `500 USD`, nhưng group đã lưu là `495 USD`. Trong bộ mẫu, đường ghi nhận được giả định là:

```text
500 USD giao dịch × 0,90 EUR/USD = 450 EUR company code
450 EUR company code × 1,10 USD/EUR = 495 USD group
```

Hai bước dùng các tỷ lệ thuộc cấu hình ghi nhận giả lập, không giả định là hai tỷ giá nghịch đảo của cùng một cặp tại cùng điều kiện. Số group có nguồn là số company code trong mẫu, không phải copy trực tiếp số giao dịch.

Đây không chỉ là một khả năng toán học tự nghĩ ra: SAP KBA 3506058 ghi nhận trường hợp transaction và group có cùng mã tiền nhưng khác amount khi đường quy đổi đi qua company code currency. Phải kiểm tra cấu hình nguồn và bằng chứng ghi nhận trước khi kết luận dữ liệu hỏng. Không vì ví dụ này mà tự đổi cấu hình sổ hoặc sửa chứng từ đã hạch toán. [SAP KBA 3506058](https://userapps.support.sap.com/sap/support/knowledge/en/3506058)

### 5.8. Khi một báo cáo quản trị khác cũng chọn USD

Một báo cáo quản trị giả lập thứ hai dùng `DOC_TO_USD_POLICY_D`, với quy tắc công khai:

- Bắt đầu từ amount giao dịch, không từ amount công ty hoặc group lưu.
- Dòng USD giữ nguyên số.
- Dòng VND chia 25.000 để ra USD.
- Dòng EUR nhân 1,10 để ra USD.
- Áp dụng cho đúng sáu dòng và cùng phạm vi của mẫu; không có làm tròn trung gian gây chênh lệch trong các số đã chọn.

| ID | Căn cứ giao dịch | Báo cáo quản trị quy đổi USD | Group USD đã lưu | Chênh quản trị trừ group |
|---|---|---:|---:|---:|
| R01 | 1.000 USD | 1.000 | 1.000 | 0 |
| R02 | 12.500.000 VND | 500 | 500 | 0 |
| R03 | -200 USD | -200 | -200 | 0 |
| R04 | 800 EUR | 880 | 880 | 0 |
| R05 | 500 USD | 500 | 495 | 5 |
| R06 | -100 EUR | -110 | -110 | 0 |
| **Tổng** | **Không có một tiền GD chung** | **2.570** | **2.565** | **5** |

Hai kết quả không được gọi cùng một tên rồi so sai số 5 USD với một tolerance tùy tiện. Báo cáo chính yêu cầu `STORED_GROUP` nên kỳ vọng 2.565 USD. Báo cáo quản trị theo chính sách D kỳ vọng 2.570 USD. Nếu hợp đồng yêu cầu số lưu mà triển khai trả 2.570 USD thì đó là lỗi chọn căn cứ, không phải “gần đúng”.

Tên hiển thị có thể là:

```text
Doanh thu — USD, group đã lưu: 2.565
Doanh thu — USD, quy đổi từ giao dịch theo D: 2.570
```

Không gọi chênh 5 USD ở đây là lãi/lỗ tỷ giá đã hạch toán. Nó mới là chênh giữa hai cách biểu diễn của bài học; việc xác định một khoản lãi/lỗ kế toán là yêu cầu nghiệp vụ khác.


### 5.9. Vì sao chọn thiết kế này?

1. **Giữ các cặp amount–currency riêng thay vì một cột tiền đa nghĩa.** R02 cần VND còn R05 có hai giá trị USD khác căn cứ; chỉ một cột tên “Amount” khiến người triển khai không biết phải chọn số nào. Các cặp ở mục 3.1 là hợp đồng bắt buộc từ nguồn tới export.
2. **Báo cáo chính đọc số group lưu, không quy đổi lại.** Mục đích là khớp góc nhìn kế toán đã chọn; dùng chính sách D sẽ đổi câu hỏi và tạo chênh 5 USD tại R05. Chính sách D được giữ thành measure khác có tên rõ để phục vụ phân tích, không dùng làm cách sửa số group.
3. **Kiểm tra cả khóa, đơn vị và dòng có sức phân biệt, không chỉ tổng.** R01 có cùng 1.000 USD ở hai góc nên không phát hiện lỗi copy; R05 phải là 495 USD cho báo cáo chính. R03/R06 giữ dấu âm để phát hiện tổng 3.185 USD sai do lấy trị tuyệt đối.
4. **Gắn bằng chứng với quyền và snapshot.** Cùng một measure nhưng VN01 chỉ có R01–R03 sẽ cho 1.300 USD; dùng tổng 2.565 USD làm chuẩn cho tài khoản này là sai phạm vi. Snapshot cố định giúp không quy lỗi cập nhật nguồn thành lỗi tiền tệ.

### 5.10. Hồ sơ bàn giao đầu-cuối và quyết định nghiệm thu

Sản phẩm của ví dụ là một **hợp đồng báo cáo có thể tái lập**, không chỉ hai phép cộng. Bản bàn giao gồm định nghĩa chỉ tiêu ở mục 5.1; mapping cặp trường tại mục 3.1; sáu khóa và giá trị nguồn ở mục 5.2; kết quả chuẩn ở mục 5.4–5.8; cùng danh tính/phạm vi tài khoản thử và snapshot. Với mô hình dạng dài, hợp đồng thêm điều kiện chọn đúng `AmountBasis` trước khi tổng hợp. Khóa đầy đủ của nguồn thực tế phải thay các RowID logic khi triển khai.

| Cổng nghiệm thu | Given — dữ kiện cố định | When — phép đọc/kiểm tra | Then — đầu ra phải tái lập |
|---|---|---|---|
| Chọn nguồn và hạt | Sáu dòng doanh thu, ledger 0L, kỳ 01/2027, snapshot 23:00:00Z ở mục 5.1 | Đọc đúng mapping nguồn và kiểm tra khóa | Đúng R01–R06, mỗi khóa một lần; có đủ ba cặp amount–currency của mẫu |
| Báo cáo chính toàn phạm vi | Tài khoản thử được xem VN01 và DE01; căn cứ `STORED_GROUP` | Tổng `GroupAmountStored` với mã tiền USD đã xác minh | VN01 1.300 USD; DE01 1.265 USD; tổng 2.565 USD; R05 495 USD |
| Các góc nhìn nguồn | Cùng tập sáu khóa và snapshot | Chuyển sang tiền giao dịch hoặc tiền company code | Trả ba nhóm giao dịch và hai subtotal company code như mục 5.4–5.5; không thêm một tổng đa tiền |
| Nhánh quản trị riêng | Cùng tập khóa, chính sách D tại mục 5.8 | Tính measure có căn cứ `DOC_TO_USD_POLICY_D` | 2.570 USD, R05 500 USD; nhãn khác báo cáo chính và cầu nối +5 USD rõ ràng |
| Quyền hẹp | Tài khoản thử chỉ có VN01 | Đọc KPI, danh sách và export | 1.300 USD, chỉ R01–R03; không lộ dòng hoặc tổng DE01 |
| Ngoại lệ thiếu đơn vị | Ca độc lập: R05 còn amount 495 nhưng mất `GroupCurrency`, chưa có bằng chứng mapping | Chạy cổng chất lượng trước khi công bố tổng | Chặn chứng nhận tổng đầy đủ, chỉ ra R05; không tự điền USD hay lấy tổng năm dòng làm tổng sáu dòng |
| Bàn giao cho người tiêu thụ | Bộ mẫu hợp lệ và quyền đã xác nhận | Xuất dữ liệu và mở lại bằng schema/locale đã công bố | Amount có mã tiền, căn cứ, khóa/phạm vi và snapshot; số gốc không bị thay bằng chuỗi rút gọn |

Khi thực hiện phép đọc chính trên **bộ mẫu giả lập**, kết quả 2.565 USD đạt kỳ vọng số học và ngữ nghĩa của hợp đồng; 2.570 USD dưới nhãn group lưu bị kết luận FAIL, dù bản thân phép quy đổi D đúng cho measure quản trị. Ca R05 thiếu mã tiền đạt **kiểm thử xử lý ngoại lệ** nếu hệ thống chặn và báo đúng dòng; nó không làm bộ dữ liệu lỗi đủ điều kiện công bố. Chỉ ghi nghiệm thu runtime SAP sau khi thay quan sát giả lập bằng bằng chứng thực của đúng nguồn, danh tính và phiên bản triển khai.

## 6. Đưa ngữ nghĩa qua Datasphere, BW/4HANA và SAC

Điểm quan trọng không phải tất cả công cụ phải có cùng tên cột, mà là mỗi bước đều giữ được câu trả lời cho “số nào, tiền gì, căn cứ nào”.

### 6.1. Khi lấy dữ liệu từ SAP S/4HANA

Lập bảng mapping từ nguồn thực tế được hỗ trợ trong hệ thống đang dùng. Với mỗi measure, ghi rõ currency reference và phạm vi nguồn. Không dùng tên trường logic của ví dụ để mặc định rằng một API/chuẩn CDS của mọi release có đầy đủ ba góc nhìn.

Đối với báo cáo `STORED_GROUP`, chỉ nghiệm thu khi đã xác minh nguồn cung cấp đúng amount lưu cần dùng. Nếu nguồn chỉ có amount giao dịch, không được tự sinh một cột group rồi ghi “đã đối chiếu số kế toán”. Phải nêu thiếu trường hoặc thay đổi yêu cầu bằng quyết định rõ ràng.

Tối thiểu giữ khóa nguồn đủ phân biệt hệ thống/ledger/company code/năm/chứng từ/dòng theo nguồn cụ thể. Không chỉ nối theo số chứng từ rồi trộn hai công ty hoặc hai năm. Những chiều không xuất hiện thành trường trong view phải được ràng buộc bằng hợp đồng/selection có bằng chứng.

### 6.2. Trong lớp mô hình dữ liệu

Dù mô hình là dạng rộng hay dạng dài, cần giữ được currency reference và căn cứ:

**Dạng rộng, một dòng chứa nhiều góc nhìn:**

```text
RowID | TxAmount | TxCurrency | CoAmount | CoCurrency | GroupAmount | GroupCurrency
```

**Dạng dài, một dòng cho một góc nhìn:**

```text
RowID | AmountBasis | Amount | Currency
R05   | TRANSACTION | 500    | USD
R05   | COMPANY     | 450    | EUR
R05   | STORED_GROUP| 495    | USD
```

Dạng dài không làm một khoản doanh thu thành ba khoản. Một query không lọc `AmountBasis` có thể nhân nghĩa của measure, kể cả khi nhóm theo mã tiền. R05 có hai dòng USD thuộc hai góc nhìn; cộng 500 và 495 thành 995 USD là sai chỉ tiêu mặc dù không trộn mã tiền.

Nếu join thêm tên tiền hoặc thuộc tính công ty, kiểm tra tính duy nhất của khóa join. Một amount đúng có thể bị nhân đôi sau join một–nhiều; đổi tỷ giá không chữa được lỗi hạt dữ liệu này.

### 6.3. Trong SAP Analytics Cloud

SAC có những mô hình giữ base currency measures và thêm conversion measures. Một giá trị có thể được lưu, trong khi một giá trị khác được tính khi tiêu thụ; cần đọc cấu hình model/story thay vì suy từ màu sắc hoặc vị trí cột. Tài liệu SAP Learning phân biệt giá trị local/group lưu với alternative currency tính trong mô hình hoặc story. [SAP Learning: Converting Currency](https://learning.sap.com/courses/designing-data-models-and-transforming-data-in-sap-analytics-cloud/translating-currency_dccd5d42-824d-4754-81e4-f237abf69ebb)

Khi thực sự cần conversion measure, việc chọn amount nguồn, tiền đích và các thành phần cấu hình chuyển đổi là một phần của định nghĩa. Tài liệu standard model nêu quan hệ với rate table, date dimension và tùy chọn currency variable. Không giả định một bảng tỷ giá của SAC tự động là cùng bảng/cùng phiên bản với S/4HANA. [SAP Help: Work with Currencies in a Standard Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/92cab98504dc479fb19740a2715241bd.html)

Đối với bài này, việc nghiệm thu model/story cần xác nhận:

1. Người dùng biết đang xem số lưu hay số tính.
2. Filter chọn VN01 cho 1.300 USD ở báo cáo chính, không có dữ liệu DE01 ngoài quyền.
3. Chuyển sang chế độ source currency cho ra các nhóm tiền có nhãn đúng, không giữ một nhãn USD áp cho mọi cột.
4. Export có mã tiền và căn cứ, không chỉ có giá trị số rời rạc.
5. Nếu model/query không hỗ trợ một lựa chọn tiền tệ, giao diện nêu giới hạn; không âm thầm đổi sang căn cứ khác.

Đây là yêu cầu thiết kế và kiểm thử, không phải tuyên bố mọi kiểu kết nối live/import hỗ trợ giống nhau. Với một nguồn live, phải xác nhận phép quy đổi thực hiện ở nguồn hay ở tính năng được hỗ trợ của lớp tiêu thụ.

## 7. Quy trình đối chiếu một số tiền báo cáo với SAP

### Bước 1 — Viết lại câu hỏi bằng một câu có đơn vị

Không nhận yêu cầu “lấy doanh thu USD” như một đặc tả hoàn chỉnh. Trong mẫu, câu rõ ràng là:

> Lấy tổng phát sinh doanh thu thuần đã chuẩn hóa dấu của sáu khoản mục được chọn, theo group currency USD đã lưu ở ledger 0L, kỳ 01/2027, trong phạm vi company code người dùng được phép xem, tại snapshot đã nêu.

Nếu cần số theo chính sách D thì viết một câu khác. Không để hai câu cạnh tranh dưới cùng tên measure.

### Bước 2 — Chốt tập dòng trước khi so số

Đối chiếu số dòng, khóa dòng, công ty, tài khoản/phạm vi chỉ tiêu, ledger, kỳ và snapshot. Nếu dashboard có bảy dòng còn nguồn có sáu dòng, chưa nên giải thích sai lệch bằng tỷ giá.

Với mẫu, hai tập đúng lần lượt là `{R01,R02,R03}` và `{R04,R05,R06}` khi lọc theo công ty; toàn phạm vi là hợp của chúng, không có lặp khóa.

### Bước 3 — Đối chiếu từng cặp amount–currency

Đối với R05, bằng chứng cần có tối thiểu:

| Góc nhìn | Giá trị kỳ vọng | Kiểm tra gì? |
|---|---|---|
| Giao dịch | 500 USD | Không bị gắn EUR hoặc đổi dấu lần hai |
| Company code | 450 EUR | Không bị lấy nhầm làm số USD báo cáo |
| Group lưu | 495 USD | Đúng measure nguồn và cùng dòng/ledger |
| Báo cáo chính | 495 USD | Chọn group lưu, không tự dùng USD giao dịch |
| Báo cáo D nếu có | 500 USD | Có nhãn căn cứ khác và đúng quy tắc D |

Một file export chỉ có `R05,495` chưa đủ chứng cứ. Phải biết 495 là EUR hay USD và thuộc góc nào.

### Bước 4 — Tính subtotal và tổng theo hợp đồng

Tính lại ba nhóm giao dịch, hai nhóm tiền company code và tổng group USD. Nếu hai mức có cùng tổng ngẫu nhiên, vẫn phải kiểm tra dòng mẫu có sức phân biệt. R05 được đặt ra để một lỗi chọn giao dịch thay group không thể ẩn hoàn toàn.

Không dùng `ABS` chỉ để số nhìn dương. Trong mẫu, bỏ dấu âm của R03/R06 sẽ biến tổng group thành:

```text
1.000 + 500 + 200 + 880 + 495 + 110 = 3.185 USD
```

Chênh với 2.565 USD là 620 USD. Đây là lỗi dấu, không phải lỗi tiền tệ; việc phân loại đúng giúp tránh sửa sai chỗ.

### Bước 5 — Ghi nhận nguyên nhân, không “chữa số”

Nếu lệch 5 USD, kiểm tra R05 và căn cứ báo cáo. Nếu lệch theo bội số 1.000, kiểm tra scaling/nhãn hiển thị và cách giải mã amount. Nếu một công ty biến mất, kiểm tra phạm vi quyền và filter trước. Đây là hướng điều tra, không phải quy tắc suy nguyên nhân tuyệt đối từ độ lệch.

Chỉ kết luận khi có bằng chứng dòng nguồn và định nghĩa. Không nhân một hệ số toàn báo cáo, ép một mã tiền cố định hoặc tăng tolerance để làm tổng khớp.

### Bước 6 — Lưu hồ sơ có thể lặp lại

Hồ sơ tối thiểu gồm tên/phiên bản nguồn, tiêu chí chọn tập dòng, mapping amount–currency, căn cứ báo cáo, quyền của tài khoản thử, snapshot và kết quả so theo dòng. Nếu có phép chuyển đổi mới, bổ sung chính sách/tỷ giá/ngày và mức làm tròn tương ứng trong phạm vi bài kiểm thử.

## 8. Tình huống ngoại lệ phải thiết kế trước

### 8.1. Có amount nhưng thiếu mã tiền

Không tự điền tiền báo cáo cho amount chưa biết đơn vị. Đánh dấu bản ghi không đủ điều kiện tạo số tổng được chứng nhận, lưu danh sách ngoại lệ và yêu cầu sửa mapping/nguồn theo quy trình. Một báo cáo khảo sát có thể hiển thị số dòng lỗi, nhưng không công bố tổng phần còn lại như tổng đầy đủ mà không cảnh báo.

### 8.2. Nguồn không có số group cần dùng

Phân biệt rõ `NOT_AVAILABLE` với giá trị group bằng 0. Nếu hợp đồng yêu cầu `STORED_GROUP`, nguồn thiếu dữ liệu đó là điểm chặn nghiệm thu measure này. Tự quy đổi không tạo lại bằng chứng số đã lưu.

Nếu người sở hữu chỉ tiêu chấp thuận một measure quản trị thay thế, đặt tên/căn cứ mới và nêu giới hạn. Không âm thầm thay đổi ý nghĩa measure cũ.

### 8.3. Cùng mã tiền nhưng khác vai trò

R05 cho thấy phải giữ căn cứ ngay cả khi cả nguồn và đích đều USD. So sánh mã tiền rồi trả số giao dịch cho mọi trường hợp USD sẽ làm báo cáo chính sai 5 USD.

### 8.4. Một báo cáo đã rút gọn đơn vị hiển thị

`2,565 K USD` trong quy ước dùng dấu phẩy thập phân có thể biểu diễn 2.565 USD, trong khi chuỗi xuất theo locale khác có thể được đọc khác. Phải kiểm tra giá trị gốc và quy ước file. Hệ số nghìn/triệu là quy ước trình bày, không phải currency type mới.

Trong bài, bảng dùng dấu chấm phân tách hàng nghìn và các biểu thức tỷ lệ dùng dấu phẩy thập phân. Khi xuất dữ liệu máy đọc, dùng định dạng có schema/locale rõ ràng, chẳng hạn `2565.00` cùng `USD` trong một trường riêng.

### 8.5. Quyền và dữ liệu tổng có phạm vi khác nhau

Nếu KPI chính có cả VN01+DE01 nhưng người dùng chỉ được xem chi tiết VN01, không hứa rằng bảng chi tiết đó cộng lại bằng KPI toàn phạm vi. Thiết kế công bố tổng với quyền riêng nếu có phải được phê duyệt rõ; mặc định kiểm thử cùng phạm vi được phép, không mở rộng quyền để làm khớp số.

### 8.6. Số lưu và số quy đổi lại có mốc khác nhau

Một báo cáo quản trị dùng chính sách quy đổi mới có thể thay đổi khi điều kiện quy đổi thay đổi, trong khi amount đã lưu của cùng khoản mục không vì thao tác xem báo cáo đó mà được ghi lại. Cần phân biệt thay đổi ở phép tính phân tích với một giao dịch/điều chỉnh thực sự đã ghi nhận trong SAP.

Bài này chưa thiết kế loại tỷ giá, ngày quy đổi hoặc đánh giá lại cuối kỳ. Việc nhận biết chúng là căn cứ của số đủ để người học không đánh đồng hai kết quả và chuyển đúng câu hỏi cho bài chuyên sâu tiếp theo.

## 9. Bộ kiểm thử phân biệt được các lỗi chọn tiền

Mỗi ca sau dùng chính bộ sáu dòng ở phần 5, trừ khi cột điều kiện nêu rõ một biến thể. Các ca biến thể độc lập, không cộng dồn thay đổi giữa các ca.

| ID ca | Điều kiện/thao tác | Kỳ vọng có thể đối chiếu |
|---|---|---|
| C01 | Toàn phạm vi, tiền giao dịch | Ba nhóm: 1.300 USD; 12.500.000 VND; 700 EUR; không có một tổng tiền GD chung |
| C02 | Toàn phạm vi, tiền company code | VN01 32.500.000 VND; DE01 1.150 EUR; không cộng hai đơn vị |
| C03 | Toàn phạm vi, `STORED_GROUP` | 2.565 USD; sáu khóa đúng một lần |
| C04 | VN01, `STORED_GROUP` | 1.300 USD; chỉ R01–R03 |
| C05 | DE01, `STORED_GROUP` | 1.265 USD; chỉ R04–R06 |
| C06 | Chỉ R05, tiền giao dịch rồi group lưu | 500 USD rồi 495 USD; nhãn/căn cứ thay đổi rõ |
| C07 | Toàn phạm vi, chính sách D | 2.570 USD; khác báo cáo chính 5 USD, truy được về R05 |
| C08 | Bỏ dấu âm trong một bản triển khai lỗi | Phát hiện sai 3.185 USD; không chấp nhận thay 2.565 USD |
| C09 | Biến thể độc lập: bỏ `GroupCurrency` của R05 | Không công bố tổng chính đầy đủ; có ngoại lệ R05, không tự gán tiền để qua kiểm tra |
| C10 | Dạng dài gồm ba góc nhìn của R05 | Query chính chọn `STORED_GROUP`, trả 495 USD; không tổng 995 USD từ hai dòng USD |
| C11 | User chỉ có VN01 | KPI và danh sách nguồn cùng phạm vi: 1.300 USD; không lộ số/dòng DE01 |
| C12 | Export báo cáo chính | Có amount, USD, `STORED_GROUP`, khóa/phạm vi truy vết và snapshot; không chỉ chuỗi số |
| C13 | Nguồn giả lập chỉ cấp amount giao dịch | Không chứng nhận đã tái hiện số group lưu; ghi thiếu dữ liệu nguồn |
| C14 | Giao diện ẩn cột mã tiền nhưng còn nhiều tiền GD | Không chấp nhận một tổng tiền chung chỉ vì đơn vị bị ẩn |

Ngoài tổng, lưu một số dòng kiểm thử có sức phân biệt: R02 kiểm tra nội tệ và hệ số quy đổi, R03/R06 kiểm tra dấu, R05 kiểm tra cùng mã tiền nhưng khác căn cứ. Nếu chỉ thử R01, cách triển khai chọn nhầm số giao dịch có thể vẫn trả 1.000 USD và lọt kiểm tra.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả trong mẫu hoặc khi triển khai | Cách xử lý đúng |
|---|---|---|
| Dùng currency type 10 như thể đó là mã VND cố định | DE01 bị gắn VND thay vì EUR | Lấy currency reference đúng của amount company code; kiểm tra theo công ty |
| Cộng amount giao dịch rồi đặt nhãn USD | Công bố số không có đơn vị hợp lệ 12.502.000 | Nhóm theo tiền giao dịch hoặc dùng measure báo cáo đã được định nghĩa |
| Cho mọi số “local” về một tổng | Cộng 32.500.000 VND với 1.150 EUR | Giữ đơn vị ở subtotal; chỉ tổng chung khi có căn cứ tiền đích chung |
| Thấy transaction và group đều USD nên copy amount | R05 thành 500 thay vì 495, tổng sai 5 | Kiểm tra amount basis và đường ghi nhận; đọc đúng group lưu |
| Thay group lưu bằng phép quy đổi hiện tại mà giữ tên cũ | Không còn đối chiếu cùng nghĩa với SAP | Tách số nguồn và số tính; đặt căn cứ/nhãn mới nếu có yêu cầu |
| Gắn annotation mã tiền vào sai amount | Frontend trình bày số đúng giá trị thô nhưng sai đơn vị | Kiểm tra cặp amount–currency từ metadata tới export |
| Dữ liệu dạng dài nhưng không lọc góc nhìn | Một khoản mục được đếm nhiều lần | Đưa `AmountBasis` vào hợp đồng và filter; kiểm tra khóa theo hạt |
| Dùng số tuyệt đối cho dòng giảm | Tổng group thành 3.185 USD | Chuẩn hóa dấu một lần, giữ bút toán giảm theo định nghĩa measure |
| Đồng nhất tiền báo cáo USD với hợp nhất tập đoàn | Người đọc tưởng đã có loại trừ/điều chỉnh hợp nhất | Mô tả đúng phạm vi; tiền chung không thay quy trình hợp nhất |
| Dùng tolerance để che lệch căn cứ | Lỗi 5 USD của R05 bị coi là chấp nhận được | Truy theo dòng và căn cứ trước khi xét làm tròn |
| Chỉ lưu amount trong file bàn giao | Không biết 495 là EUR hay USD, đã lưu hay tính | Giữ mã tiền, căn cứ và thông tin truy vết |
| Nới quyền để chi tiết khớp tổng | Lộ dữ liệu ngoài phạm vi của user | Đối chiếu cùng quyền hoặc thiết kế công bố tổng riêng được phê duyệt |

## Bài thực hành

Các bài độc lập. Trừ nơi nêu biến thể, luôn dùng đúng sáu dòng và hợp đồng của phần 5. Không cần hệ thống SAP đang chạy để tính các số mẫu; khi áp dụng lên hệ thống thật phải thay bằng metadata và bằng chứng thực tế.

### Bài 1 — Phân loại ba yêu cầu

Gán góc nhìn phù hợp và ghi thêm thông tin còn thiếu:

1. Nhân viên đối chiếu R01 với giá trị hóa đơn USD.
2. Kế toán VN01 đối chiếu phát sinh doanh thu trong tiền company code.
3. Quản lý muốn một con số USD cho VN01+DE01 để khớp báo cáo chính của bài.
4. Một story có cột “USD Revenue” nhưng không nêu đây là số lưu hay số quy đổi.

### Bài 2 — Tự tính tổng có đơn vị

Tính đủ các kết quả:

1. Các nhóm theo tiền giao dịch của toàn phạm vi.
2. Tổng tiền company code theo từng công ty.
3. Tổng `STORED_GROUP` toàn phạm vi và từng công ty.
4. Giải thích tại sao `12.502.000` và `32.501.150` không phải hai KPI tiền tệ hợp lệ.

### Bài 3 — Chẩn đoán chênh 5 USD

Dashboard A ghi “Doanh thu USD, group lưu” nhưng trả 2.570 USD. Bảng chi tiết cho thấy mọi dòng giống bộ mẫu ngoại trừ R05 dùng 500 USD.

1. Chỉ ra lỗi chọn dữ liệu có khả năng trực tiếp giải thích kết quả.
2. Tính lại tổng sau sửa theo hợp đồng A.
3. Nếu vẫn cần giữ 2.570 USD cho phân tích quản trị theo D, cần tách nhãn và căn cứ như thế nào?
4. Có đủ cơ sở gọi 5 USD là lãi/lỗ tỷ giá kế toán không?

### Bài 4 — Dạng dài và hai dòng cùng USD

Model chỉ chứa R05 với ba dòng `TRANSACTION/500/USD`, `COMPANY/450/EUR`, `STORED_GROUP/495/USD`.

1. Query nhóm theo `Currency` nhưng không chọn `AmountBasis` sẽ cho nhóm USD bao nhiêu?
2. Con số đó có ý nghĩa doanh thu không?
3. Viết điều kiện logic cho query của báo cáo chính và trường cần giữ trong export.

### Bài 5 — Thiếu mã tiền, thiếu measure và phạm vi quyền

Ba ca độc lập:

- Ca A: R05 có `GroupAmountStored=495` nhưng không có `GroupCurrency` và chưa có bằng chứng mapping đảm bảo tiền group.
- Ca B: nguồn được cấp chỉ có amount giao dịch; yêu cầu vẫn là đối chiếu group đã lưu.
- Ca C: user chỉ được phép VN01 nhưng người thử mong thấy 2.565 USD.

Với mỗi ca, nêu điều chưa thể kết luận, hành vi an toàn và bằng chứng cần bổ sung. Không tự sửa dữ liệu nguồn hay cấp quyền mới.

## Gợi ý đáp án và tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** (1) Tiền giao dịch: R01 là 1.000 USD, nhưng vẫn cần xác nhận cùng khoản mục và phạm vi tiền hóa đơn/chỉ tiêu đang đối chiếu. (2) Tiền company code của VN01: 32.500.000 VND cho tập mẫu. (3) `STORED_GROUP`: 2.565 USD, cùng dòng, ledger, kỳ, snapshot và quyền. (4) Chưa đủ định nghĩa; hỏi amount nguồn, mã tiền đi kèm, số lưu hay tính, căn cứ quy đổi nếu có, kỳ và phạm vi. Chỉ nhãn USD không trả lời được những câu hỏi này.

**Bài 2.** Giao dịch: 1.300 USD; 12.500.000 VND; 700 EUR. Company code: VN01 32.500.000 VND, DE01 1.150 EUR. Group lưu: VN01 1.300 USD, DE01 1.265 USD, tổng 2.565 USD. Hai số 12.502.000 và 32.501.150 bỏ mất đơn vị không đồng nhất; không thể gắn nhãn tiền chung để hợp thức hóa.

**Bài 3.** A đã dùng amount giao dịch của R05 thay group amount lưu, mặc dù hai mã tiền cùng USD. Sửa R05 từ 500 về 495 làm tổng về 2.565 USD. Nếu giữ phép quy đổi D thì tạo measure/căn cứ riêng, chẳng hạn “Doanh thu USD quy đổi từ giao dịch theo D”, 2.570 USD, không đổi nghĩa measure group lưu. Chênh 5 USD chỉ chứng minh hai căn cứ khác nhau trong mẫu; không đủ bằng chứng về khoản lãi/lỗ tỷ giá đã hạch toán.

**Bài 4.** Nhóm USD cho 995 USD nếu cộng hai dòng. Cùng mã tiền nhưng hai vai trò mô tả cùng đóng góp, nên 995 không phải doanh thu đúng. Báo cáo chính chọn `AmountBasis = STORED_GROUP`, giữ dòng R05/495/USD. Export cần amount, mã tiền, căn cứ và khóa/phạm vi truy vết; EUR/450 không thuộc query chính dù vẫn là góc nhìn hợp lệ của nguồn.

**Bài 5.** A: chưa chứng minh đơn vị của 495, nên không công bố tổng group đầy đủ; ghi ngoại lệ R05 và xác minh currency reference/nguồn có thẩm quyền. B: không chứng nhận đã khớp số group lưu từ amount giao dịch đơn thuần; cần measure group lưu đúng nguồn, hoặc một quyết định đổi sang chỉ tiêu quản trị có tên khác. C: kỳ vọng theo quyền hiện tại là 1.300 USD và R01–R03; không cố hiện tổng 2.565 hay dòng DE01. Nếu thật sự có yêu cầu công bố tổng rộng hơn thì phải xác định thiết kế quyền riêng, không coi đó là thao tác sửa phép tính.

</details>

## Câu hỏi tự kiểm tra

1. Currency type 10 có luôn mang mã VND không? USD có luôn là type 30 không?
2. Một cột company amount và một cột transaction amount cùng VND có thể tự ý xóa bớt một cột không?
3. Cùng mã tiền và cùng tổng có đủ chứng minh hai báo cáo cùng định nghĩa không?
4. Annotation amount–currency có thực hiện quy đổi không?
5. Tại sao R05 là ca thử tốt hơn R01 để phát hiện lỗi copy transaction amount sang group amount?
6. Việc báo cáo USD có chứng minh đã thực hiện hợp nhất và loại trừ nội bộ không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Không. Currency type là vai trò, mã tiền là đồng tiền. Trong mẫu type 10 của DE01 là EUR; USD có thể là tiền giao dịch lẫn tiền group.
2. Không dựa vào một trường hợp trùng số. Cần xem hợp đồng và toàn bộ phạm vi; những giao dịch ngoại tệ như R01 cần hai góc nhìn khác nhau.
3. Không. Tổng có thể trùng ngẫu nhiên; cần đối chiếu căn cứ, dòng, kỳ, quyền, ledger và mốc dữ liệu.
4. Không. Nó mô tả currency reference cho amount. Thay reference sai có thể khiến số bị diễn giải sai, không tạo ra phép quy đổi đúng.
5. R01 có transaction và group cùng 1.000 USD nên lỗi chọn trường có thể không lộ. R05 có 500 so với 495 USD nên tạo ra khác biệt kiểm chứng được.
6. Không. Một tiền chung chỉ là một phần của định nghĩa; hợp nhất có thêm phạm vi và quy tắc nghiệp vụ khác.

</details>

## Checklist nghiệm thu báo cáo

- [ ] Tên chỉ tiêu nêu đủ để phân biệt tiền giao dịch, tiền company code và căn cứ tiền báo cáo.
- [ ] Mỗi amount có đúng mã tiền tham chiếu; không gắn mã tiền chỉ từ nhãn UI.
- [ ] Currency type không bị dùng thay cho mã VND/EUR/USD hoặc ngược lại.
- [ ] Đã biết số báo cáo là số lưu hay số quy đổi, và đang lấy từ trường nào.
- [ ] Khóa nguồn, ledger/phạm vi tương ứng, kỳ, trạng thái và snapshot được xác nhận.
- [ ] Quy tắc dấu được áp dụng một lần, không dùng số tuyệt đối để làm đẹp tổng.
- [ ] Không cộng nhiều tiền giao dịch/company code thành một số không có đơn vị hợp lệ.
- [ ] Không cộng nhiều góc nhìn của cùng khoản mục, kể cả khi mã tiền trùng nhau.
- [ ] Đã có ít nhất một ca cùng mã tiền nhưng khác căn cứ, như R05.
- [ ] Subtotal và tổng của cùng căn cứ cộng khớp trong phạm vi quyền được phép.
- [ ] Thiếu amount hoặc mã tiền được biểu diễn thành ngoại lệ, không tự lấp bằng 0 hay mã tiền đích.
- [ ] Export giữ được đơn vị, căn cứ và khả năng truy vết, không chỉ chuỗi số đã format.
- [ ] Không mô tả một phép quy đổi quản trị như số group đã lưu hoặc kết quả hợp nhất.
- [ ] Những kiểm tra chỉ dùng bộ mẫu được ghi đúng là kiểm chứng mẫu, chưa nhận đã chạy nghiệm thu runtime SAP.

## Tài liệu tham khảo

Nguồn dùng để xác minh khái niệm và khả năng sản phẩm. Chọn đúng edition/release và metadata của hệ thống triển khai; các bảng R01–R06, chính sách D, ID và số tiền trong bài là ví dụ độc lập.

1. [SAP Learning — Managing Currency Types](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/managing-currency-types-1): phân biệt các currency type chuẩn, tiền chứng từ và các tiền song song.
2. [SAP Help — Define Functional Currency, SAP S/4HANA Cloud](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/2eb17eee8caf41c7958b72de54874e22.html): không tự đồng nhất functional currency với tiền type 10.
3. [SAP Help — Journal Entry Item Browser, SAP S/4HANA on-premise](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/651d8af3ea974ad1a4d74449122c620e/09f09ff897f14129a97ad16a2a81e4d7.html): các góc nhìn amount và lưu ý global currency theo cấu hình trong phạm vi tài liệu.
4. [SAP Help — ABAP CDS: Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html): currency reference của amount field và annotation `@Semantics.amount.currencyCode`.
5. [SAP Help — Operational Journal Entry Item - Cube](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/54b2fdbc55dc46ea82afd64b6f2f17bf.html): ví dụ nguồn phân biệt các measure theo tiền giao dịch và tiền company code.
6. [SAP KBA 3506058 — Transaction and Group Currency Match but Amounts Differ](https://userapps.support.sap.com/sap/support/knowledge/en/3506058): tình huống cùng mã tiền nhưng amount khác do nguồn/đường quy đổi trong SAP S/4HANA Cloud Public Edition.
7. [SAP Help — Display Currencies in Tables](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/e9b55be3771b40c59ce960f8d3773725.html): hành vi hiển thị source/target currencies và trường hợp nhiều local currencies không có một giá trị tổng chung.
8. [SAP Learning — Converting Currency](https://learning.sap.com/courses/designing-data-models-and-transforming-data-in-sap-analytics-cloud/translating-currency_dccd5d42-824d-4754-81e4-f237abf69ebb): phân biệt số local/group được lưu và số tiền thay thế tính trong model/story; tài liệu có phạm vi phân tích/lập kế hoạch, không thay hướng dẫn đóng sổ ngoại tệ.
9. [SAP Help — Work with Currencies in a Standard Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/92cab98504dc479fb19740a2715241bd.html): base currency measures, conversion measures và các thành phần cấu hình liên quan.
