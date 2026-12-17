# Kiểm tra chú giải tiền tệ, đơn vị và ngữ nghĩa tổng hợp

> Trọng tâm bài học là chứng minh một trường số có ý nghĩa gì trước khi để CDS, mô hình phân tích hoặc báo cáo cộng nó. Nguyên tắc cốt lõi: một giá trị đo luôn đi cùng vai trò tiền tệ hoặc đơn vị, quy tắc dấu, cấp chi tiết và phép tổng hợp; thêm một chú giải không tự biến phép cộng sai thành đúng.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Lập hồ sơ liên kết trường số với currency code hoặc unit of measure từ metadata của đúng CDS và phiên bản đang dùng.
- Phân biệt chú giải ngữ nghĩa với quy đổi tiền tệ, đổi đơn vị, đổi dấu và định dạng hiển thị.
- Kiểm tra tính cộng được của doanh thu, số lượng, đơn giá, tỷ lệ, số đếm và số dư theo từng chiều báo cáo.
- Tính kết quả kỳ vọng từ bộ dòng chứng từ có nhiều đồng tiền và đơn vị, rồi đối chiếu chi tiết, subtotal và total.
- Ghi nhận ngoại lệ thiếu tỷ giá, thiếu đơn vị, mất trường tham chiếu hoặc sai grain mà không che lỗi bằng số 0 hay một grand total đẹp.

## 1. Một cột số cần một hợp đồng đo lường

Một tập nguồn có `Amount = 100` chưa đủ để người nhận quyết định có được cộng với `Amount = 50` hay không. Có thể đó là hai dòng cùng tiền tệ, hai tiền tệ khác nhau, đơn giá và thành tiền, số dư của hai ngày hoặc số lượng với hai đơn vị. Nhìn kiểu dữ liệu thập phân không trả lời được các câu hỏi này.

Trong chuỗi CDS → Datasphere hoặc BW/4HANA → SAC, cùng một tên hiển thị “Doanh thu” có thể che nhiều vai trò:

| Thành phần phải xác định | Câu hỏi cụ thể | Bằng chứng cần giữ |
|---|---|---|
| Nghĩa nghiệp vụ | Giá trị đã ghi sổ, giá trị hóa đơn, ngân sách hay dự báo? | Định nghĩa chỉ tiêu và phạm vi chứng từ |
| Grain | Một dòng là dòng kế toán, item hóa đơn hay công ty–kỳ? | Khóa đầy đủ, số dòng và số khóa |
| Vai trò số tiền | Transaction currency, company code currency hay group currency? | Tên trường số và trường currency tương ứng |
| Dấu | Credit doanh thu âm ở nguồn có được đổi sang dương trên báo cáo? | Mapping dấu và ví dụ credit memo |
| Phép cộng | Cộng theo công ty được, còn theo thời gian hoặc loại tiền thì sao? | Ma trận chiều × quy tắc tổng hợp |
| Quy đổi | Có đổi tiền/đơn vị không, ở đâu và theo quy tắc nào? | Mã đích, ngày, loại tỷ giá hoặc hệ số, xử lý lỗi |
| Hiển thị | Số gốc, nghìn, triệu; bao nhiêu chữ số sau dấu phẩy? | Quy tắc scale, rounding và export |
| Danh tính tiêu thụ | Quyền của ai, qua query hoặc extractor nào? | Consumer, bộ lọc, thời điểm và người chạy |

**Hợp đồng tối thiểu của một measure** là: tên kỹ thuật, nghĩa nghiệp vụ, grain, dấu, trường tham chiếu, vai trò tiền/đơn vị, các chiều được cộng, quy đổi và ngoại lệ. Chủ chỉ tiêu xác nhận nghĩa; chủ dữ liệu xác nhận nguồn; người mô hình hóa xác nhận metadata và phép tính; người nghiệm thu kiểm bằng chứng đầu ra. Không gộp bốn việc vào một câu “annotation đúng”.

Một quy tắc hữu ích: trước mỗi `SUM`, hỏi **“tôi đang cộng những đại lượng nào, trên tập dòng nào, và bỏ đi những chiều nào?”** Nếu câu trả lời chưa nêu được tiền tệ hoặc đơn vị cần giữ lại, chưa nên nghiệm thu total.

## 2. Đọc liên kết tiền tệ và đơn vị của đúng trường

Trong ABAP CDS, `@Semantics.amount.currencyCode` liên kết một amount với trường currency; `@Semantics.quantity.unitOfMeasure` liên kết quantity với trường đơn vị. Người đọc phải kiểm cả hai đầu của liên kết, không chỉ tìm thấy từ khóa trên màn hình. Tra [Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html), [CDS quantity field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-quantity-field?locale=en-US&state=PRODUCTION&version=classic_2025) và [Measures](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68b9c2480c274cdcb8ef74297f302564/ed3439d1237f4739ad02385723f88e52.html) theo loại CDS tương ứng.

### 2.1. Không ghép trường tiền với currency gần nhất

Một nguồn có thể có đồng thời:

| Trường số minh họa | Trường tham chiếu đúng theo hồ sơ nguồn | Vai trò |
|---|---|---|
| `AmountInTransactionCurrency` | `TransactionCurrency` | Tiền ghi trên giao dịch |
| `AmountInCompanyCodeCurrency` | `CompanyCodeCurrency` | Tiền theo vai trò tiền tệ của công ty |
| `AmountInGroupCurrency` | `GroupCurrency` | Tiền theo vai trò của tập đoàn |
| `BillingQuantity` | `BillingQuantityUnit` | Số lượng theo đơn vị xuất hóa đơn |
| `BaseQuantity` | `BaseUnit` | Số lượng theo đơn vị cơ sở |

Tên ở bảng chỉ là mẫu nhận diện, không khẳng định mọi CDS đều có đủ trường hoặc cùng tên. Lấy tên thật từ metadata của đối tượng đã chọn. Nếu chỉ thấy một amount nhưng có ba currency, phải xác minh vai trò của amount; không chọn currency dựa trên thứ tự cột.

Ví dụ doanh nghiệp có công ty dùng VND và công ty dùng USD. Một cột cùng tên “Company Code Amount” có thể vẫn chứa nhiều đồng tiền khi xem toàn doanh nghiệp. Đã cùng vai trò tiền tệ chưa có nghĩa là đã cùng mã tiền tệ.

### 2.2. Mẫu đọc metadata, không phải mã triển khai

Đoạn sau chỉ minh họa vị trí đọc các chú giải trên danh sách phần tử. Đây không phải entity đầy đủ, không phải API chuẩn SAP và không được đem chạy nguyên văn:

```abap
// Các tên trường dưới đây là tên giả định cho bài học.
@Semantics.currencyCode: true
TransactionCurrency,

@Semantics.amount.currencyCode: 'TransactionCurrency'
@Aggregation.default: #SUM
RevenueAmount,

@Semantics.unitOfMeasure: true
SalesUnit,

@Semantics.quantity.unitOfMeasure: 'SalesUnit'
@Aggregation.default: #SUM
SalesQuantity
```

Khi kiểm đối tượng thật, ghi lại đường dẫn phần tử tham chiếu và giá trị metadata đang hiệu lực sau projection hoặc mở rộng. Nếu consumer chỉ lấy `RevenueAmount` mà làm mất currency, việc cộng được ở nguồn không chứng minh đích còn giữ đúng nghĩa. Nếu rename `TransactionCurrency` thành `Currency`, phải xác nhận liên kết thực tế ở output chứ không suy rằng chuỗi cũ vẫn dùng được.

Không mặc định mọi tên annotation hoặc mọi enum dùng được ở mọi loại CDS/runtime. Tài liệu có cả dạng `@Aggregation.default` và dạng `@DefaultAggregation` trong các ngữ cảnh khác nhau. Đối chiếu loại entity, release, analytical engine và tài liệu của đúng consumer trước khi kết luận. Bài này hướng dẫn kiểm chứng, không yêu cầu sửa annotation trong hệ SAP thật.

### 2.3. Mức bảo đảm mà annotation không cung cấp

Annotation không tự chứng minh rằng:

- Mỗi dòng amount thực sự có currency hợp lệ, hoặc quantity có unit không rỗng.
- Giá trị đã đổi về một đồng tiền hoặc đơn vị chung.
- Số lượng credit memo và số tiền luôn cùng một quy tắc dấu.
- Join làm giàu không nhân bản measure.
- Dữ liệu đã có đúng trạng thái chứng từ, phạm vi quyền và mốc thời gian.
- Một dashboard hoặc tệp xuất giữ đầy đủ trường tham chiếu từ nguồn.

Chú giải là bằng chứng kỹ thuật quan trọng nhưng phải đi cùng dữ liệu mẫu và hợp đồng tiêu thụ. Một trường được đánh dấu là amount nhưng gắn sai currency vẫn nguy hiểm hơn một cột có tên chưa đẹp nhưng đã được đối chiếu rõ ràng.

## 3. Tách ngữ nghĩa, chuẩn hóa, quy đổi và hiển thị

### 3.1. Bốn thao tác không được gọi chung là “format tiền”

| Thao tác | Nó thay đổi điều gì? | Ví dụ kiểm chứng |
|---|---|---|
| Gắn tham chiếu | Mô tả số tiền/đơn vị đi cùng trường nào | `100` gắn với `USD`, không tự thành VND |
| Chuẩn hóa cách biểu diễn | Diễn giải giá trị theo hợp đồng kỹ thuật của nguồn | Đối chiếu giá trị semantic API với chứng từ, không tự nhân 100 |
| Quy đổi | Tính giá trị mới theo currency/unit đích | 100 USD × 25.000 VND/USD = 2.500.000 VND trong giả định mẫu |
| Định dạng hiển thị | Thay cách nhìn, không thay phép đo gốc | 2.500.000 VND hiển thị là 2,50 triệu VND |

Đừng dùng `CAST`, số chữ số thập phân hoặc currency label để giả làm quy đổi. Tài liệu SAP phân biệt amount field, chuyển kiểu và các hàm chuyển đổi; cách xử lý còn phụ thuộc CDS view entity hay loại view cũ. Ví dụ `DECIMAL_SHIFT` không có trong CDS view entities như tài liệu Amount Fields nêu. Không sao chép một công thức dành cho loại entity khác chỉ vì tên trường giống nhau.

Trong bài này, mọi giá trị tiền của fixture đều là **giá trị thập phân nghiệp vụ đã diễn giải**, không phải bytes hay raw storage của kiểu `CURR`. Vì thế 100.000.000 VND trong bảng nghĩa là đúng một trăm triệu VND; người học không được dịch dấu thập phân lần nữa. Khi làm với nguồn thật, ghi rõ API/preview đã trả dạng nào và kiểm bằng chứng từ có tiền tệ/số lẻ đại diện.

### 3.2. Quy đổi tiền cần đủ điều kiện đầu vào

Một hồ sơ quy đổi nên ghi: amount nguồn, currency nguồn, currency đích, ngày áp dụng, loại tỷ giá, cách xác định tỷ giá, bước quy đổi trong luồng, quy tắc làm tròn và xử lý khi thiếu dữ liệu. “Đã quy đổi VND” mà không có ngày và loại tỷ giá chưa phải đặc tả có thể tái lập.

Các tùy chọn xử lý lỗi của hàm `CURRENCY_CONVERSION` được SAP mô tả trong tài liệu đúng loại CDS. Người phân tích phải kiểm tùy chọn thực tế, không suy từ kết quả tổng:

- Nếu lỗi làm luồng thất bại, ghi nhận run thất bại thay vì lấy kết quả cũ để công bố.
- Nếu trả `NULL`, phải đếm và giữ dòng ngoại lệ; tổng của phần còn tính được không phải total hoàn chỉnh.
- Nếu giữ giá trị chưa chuyển đổi, không gắn nhãn VND lên số còn có nghĩa USD.

Đây là các quyết định chất lượng của bài kiểm. Không thay đổi cấu hình hệ thống thật để “cho chạy qua” mà chưa có phê duyệt quy tắc nghiệp vụ.

### 3.3. Đơn vị đo cần kiểm khả năng đổi và ngữ cảnh sản phẩm

Một đơn vị đích chung không làm mọi đơn vị nguồn trở nên tương thích. `EA` và `KG` không được cộng trực tiếp. Chuyển một lượng hàng từ thùng sang chiếc có thể cần tỷ lệ theo sản phẩm; không coi mọi “1 BOX” đều bằng một số EA cố định cho toàn doanh nghiệp. Tên và quan hệ đơn vị trong bài là dữ liệu học tập, không thay cho master data.

Nếu 3 KG hàng P2 có hợp đồng mẫu cho phép đổi thành 3.000 G, có thể trình bày nhóm G hoặc KG sau quy đổi được duyệt. Không vì vậy mà đổi 19 EA sang G. Nếu một sản phẩm có trọng lượng từng chiếc, đó là một phép tính theo quy tắc sản phẩm cần nguồn/hệ số/hiệu lực riêng, không phải phép cộng đơn vị thuần túy.

## 4. Chọn phép tổng hợp theo từng chiều

Tài liệu [Aggregation Steps của SAP](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html) mô tả các bước tổng hợp thường, xử lý tiền tệ/đơn vị và exception aggregation theo mô hình query. Thứ tự tính có thể đổi kết quả. Vì vậy, một lần `SUM` bằng SQL trên extract không tự chứng minh total của query hoặc SAC. Phải xác định query đang áp phép tính ở grain nào, reference dimension nào và consumer có thực thi metadata đó không.

### 4.1. Ma trận tính cộng được

| Loại measure | Cộng theo dòng/công ty | Theo tiền tệ/đơn vị | Theo thời gian | Cổng kiểm chứng |
|---|---|---|---|---|
| Phát sinh doanh thu | Có, nếu dòng hợp lệ và không nhân bản | Giữ currency hoặc đổi về đích đúng hợp đồng | Có trong các kỳ không chồng nhau | Dấu, status, grain và cutoff |
| Số lượng bán ròng | Có theo nghĩa quantity đã chốt | Giữ unit hoặc đổi đơn vị hợp lệ | Có nếu là phát sinh không chồng | Return/price adjustment không được tự suy quantity |
| Đơn giá | Không cộng đơn giá dòng | Phải cùng tiền/đơn vị giá | Theo công thức được duyệt | Tính lại từ tử/mẫu hoặc quy tắc định giá |
| Tỷ lệ đạt kế hoạch | Không cộng phần trăm | Tử và mẫu cùng phạm vi/tiền phù hợp | Theo hợp đồng kỳ | Tổng tử chia tổng mẫu, không trung bình tùy ý |
| Số dư cuối ngày | Có thể cộng công ty cùng mốc | Cùng vai trò/tiền hoặc quy đổi đúng | Không cộng các ảnh cuối ngày để thành số dư cuối kỳ | Chốt mốc và xử lý ngày thiếu |
| Số chứng từ khác nhau | Phụ thuộc tập khóa | Không phải measure tiền | Không cộng subtotal có giao nhau | Đếm distinct ở đúng cấp header |
| Giá trị kế hoạch công ty–kỳ | Có tại grain kế hoạch | Cùng tiền/role | Có nếu định nghĩa là phát sinh kế hoạch | Không lặp budget theo từng dòng actual |

### 4.2. Tỷ lệ và giá bình quân phải giữ tử–mẫu

Một ví dụ độc lập: doanh thu VND A=80 triệu, plan A=100 triệu; B=60 triệu, plan B=40 triệu. A đạt 80%, B đạt 150%, nhưng toàn phạm vi đạt `(80+60)/(100+40)=100%`. Trung bình không trọng số của 80% và 150% là 115%, không trả lời tỷ lệ toàn phạm vi.

Nếu đưa plan A=100 vào bốn dòng actual A rồi cộng, plan A thành 400. Cần mô hình đúng grain hoặc phép tính bảo toàn plan; không lấy `MAX(plan)` tùy tiện như một cách sửa chung vì còn phụ thuộc các chiều kế hoạch, phiên bản và thời gian.

Đơn giá cũng vậy. Tổng tiền chia tổng quantity chỉ có nghĩa khi cùng currency, unit và hợp đồng định giá; dòng quantity bằng 0 có thể vẫn có price adjustment. Không chia từng dòng rồi cộng các kết quả. Khi mẫu số bằng 0, phải có trạng thái rõ như không áp dụng/chưa xác định theo quy tắc đã chốt, không tự trả 0.

### 4.3. Số dư là ví dụ về chiều thời gian không cộng được

Ví dụ riêng, không cộng với fixture doanh thu ở mục 6:

| Mốc cuối ngày | A | B | Tổng cùng ngày |
|---|---:|---:|---:|
| D1 | 100 | 50 | 150 |
| D2 | 120 | 40 | 160 |

Nếu câu hỏi là số dư cuối D2 thì đáp án là 160, không phải `150+160=310`. Chọn `MAX` cũng không phải giải pháp chung: ở B số dư cuối D2 là 40, không phải max 50. Mô hình có thể cần logic last/as-of hoặc exception aggregation theo các reference dimension phù hợp; phải xác minh metadata/runtime và bằng chứng dữ liệu.

Nếu thiếu ảnh B ở D2, đó là dữ liệu thiếu. Chỉ được dùng ảnh cũ theo cơ chế carry-forward khi hợp đồng cho phép và có dấu mốc của ảnh được chọn. Không điền 0 rồi công bố 120 là tổng cuối D2.

## 5. Quy trình kiểm chú giải từ nguồn đến total

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và grain"] --> B["Đọc metadata CDS đúng release"]
    B --> C["Liên kết amount với currency"]
    B --> D["Liên kết quantity với unit"]
    C --> E["Kiểm giá trị tham chiếu trên dòng"]
    D --> E
    E --> F["Chốt dấu và quy đổi nếu có"]
    F --> G["Chọn phép tổng hợp theo chiều"]
    G --> H["Tính expected từ chứng từ mẫu"]
    H --> I["So chi tiết và subtotal"]
    I --> J["Kiểm total, công thức và quyền"]
    J --> K{"Đủ bằng chứng cùng ngữ nghĩa?"}
    K -->|"Có"| L["Lưu hồ sơ chấp nhận có phạm vi"]
    K -->|"Không"| M["Giữ ngoại lệ và chặn kết luận"]
```

Đi theo thứ tự này giúp tránh sửa báo cáo cho khớp sau khi total đã sai. Ví dụ quantity thiếu unit phải được phát hiện trước khi một KPI đã cộng 19 và 3 thành 22; người nghiệm thu không chỉ nhìn biểu đồ rồi yêu cầu đổi nhãn.

Ở mỗi lớp, giữ một bản đối chiếu:

1. **Nguồn được cấp quyền:** metadata, các trường số/tham chiếu, tập khóa, cùng bộ lọc và mốc đọc.
2. **Kết quả CDS:** giá trị semantic, grain và các trường sau tính toán; xác định đây là đọc dòng hay analytical query.
3. **Đích dữ liệu:** amount/unit/currency còn đúng type/role, lỗi quy đổi được giữ riêng, số dòng/khóa không đổi ngoài thiết kế.
4. **Mô hình tiêu thụ:** measure, formula, exception aggregation, tỷ lệ và tiền đích.
5. **Báo cáo/export:** total đúng cùng scope, scale và người dùng; danh sách dòng giải thích được số đã công bố.

Không gán một kết quả thử trong môi trường giả lập thành “đã đạt trên tenant”. Tài liệu học tập dưới đây cung cấp expected; triển khai thật phải thực thi bằng công cụ/quyền của hệ thống thật và lưu bằng chứng riêng.

## 6. Sản phẩm mẫu: hợp đồng doanh thu, currency và quantity

### 6.1. Phạm vi và dữ kiện

Đội phân tích cần bàn giao hai đầu ra cho tháng 11/2026:

- Báo cáo doanh thu phát sinh đã ghi sổ theo transaction currency, có thể trình bày thêm doanh thu quy đổi VND.
- Báo cáo quantity bán ròng theo unit, không gộp quantity khác đơn vị thành một total duy nhất.

Nguồn học tập `SRC1`, client `100`, ledger `0L`; mọi dòng dưới đây đã posted, posting date trong tháng 11, cùng cutoff R0. Khóa thực hành là `(source, client, company, fiscal_year, document, item, ledger)`; các nhãn R1–R8 chỉ là tên ngắn cho các tuple khác nhau. Bảng chứa **dòng tài khoản doanh thu**, không phải toàn bộ journal cân bằng. Amount nguồn là signed FI semantic; revenue nghiệp vụ được định nghĩa là `−FIAmount`. Quantity trong bảng đã được chuẩn hóa theo hợp đồng bán ròng của fixture; không khẳng định hệ SAP thật luôn áp dấu quantity như amount.

| Dòng | Công ty | Tình huống | FIAmount | TransactionCurrency | SalesQuantity | SalesUnit |
|---|---|---|---:|---|---:|---|
| R1 | A | Hóa đơn | −100.000.000 | VND | 10 | EA |
| R2 | A | Credit memo giảm giá trị và lượng | +20.000.000 | VND | −2 | EA |
| R3 | A | Hóa đơn sau đó bị đảo | −40.000.000 | VND | 4 | EA |
| R4 | A | Chứng từ đảo R3 | +40.000.000 | VND | −4 | EA |
| R5 | B | Hóa đơn | −60.000.000 | VND | 6 | EA |
| R6 | B | Hóa đơn khác currency | −100 | USD | 5 | EA |
| R7 | B | Credit memo chỉ điều chỉnh giá | +10 | USD | 0 | EA |
| R8 | B | Hóa đơn hàng đo khối lượng | −50 | USD | 3 | KG |

Trong fixture, cả tám tuple có fiscal year 2026; document lần lượt SEM001 đến SEM008 tương ứng R1 đến R8, item 001. R4 tham chiếu đảo R3; các số document ở đây là mã học tập, không phải numbering chuẩn SAP. Vì vậy có thể lập chính xác tập tám khóa để so chi tiết, không chỉ đếm hàng.

Không nối bảng header hoặc text có nhiều đối tác rồi cộng lại tám dòng này. Nếu cần mô tả, enrich theo khóa/hiệu lực/ngôn ngữ đã kiểm chứng và giữ giá trị đo không bị nhân bản.

### 6.2. Tính các kết quả gốc không quy đổi

Doanh thu theo tiền tệ:

```text
A, VND = (100 − 20 + 40 − 40) triệu VND = 80.000.000 VND
B, VND = 60.000.000 VND
B, USD = 100 − 10 + 50 = 140 USD

VND toàn phạm vi = 140.000.000 VND
USD toàn phạm vi = 140 USD
FI signed tương ứng = −140.000.000 VND và −140 USD
```

Hai dòng VND và USD là hai nhóm kết quả, không được tính `140.000.000 + 140 = 140.000.140` rồi gắn VND. Nếu UI không giữ được currency duy nhất tại total, phải giải thích hành vi của đúng consumer. Tài liệu SAP Currency Aggregation mô tả khả năng currency/unit không xác định biểu diễn bằng `*`; không dùng dấu đó làm một giá trị số để tiếp tục tính.

Quantity:

```text
EA = 10 − 2 + 4 − 4 + 6 + 5 + 0 = 19 EA
KG = 3 KG
A, EA = 8 EA
B, EA = 11 EA; B, KG = 3 KG
```

Kết quả có hai nhóm 19 EA và 3 KG. “22 đơn vị” là một total sai nếu không tồn tại hợp đồng chuyển đổi chung. Một nhãn “Quantity” ở cấp total không cho phép bỏ cột unit.

Để kiểm số lượng và ngữ nghĩa đồng thời:

| Nhóm | Khóa đóng góp | Revenue | Quantity |
|---|---|---:|---|
| A/VND | R1–R4, 4 khóa | 80.000.000 VND | 8 EA |
| B/VND | R5, 1 khóa | 60.000.000 VND | 6 EA |
| B/USD | R6–R8, 3 khóa | 140 USD | 5 EA và 3 KG, không cộng chung |
| VND toàn phạm vi | R1–R5, 5 khóa | 140.000.000 VND | 14 EA |
| USD toàn phạm vi | R6–R8, 3 khóa | 140 USD | Hai nhóm unit như trên |

Đơn giá minh họa chỉ tính trong nhóm tương thích. Với VND/EA của R1–R5, tiền ròng 140.000.000 chia lượng ròng 14 cho 10.000.000 VND/EA. Với USD/EA của R6–R7, tiền 90 chia lượng 5 cho 18 USD/EA. R7 có quantity 0 nên không có đơn giá dòng bằng phép chia đó, dù price adjustment −10 vẫn ảnh hưởng tử số. R8 cho `50/3 USD/KG`; không trộn vào đơn giá USD/EA.

### 6.3. Thêm đầu ra quy đổi có hợp đồng riêng

Giả định duy nhất của nhánh FX-R0: cả ba dòng USD đều được quy đổi theo tỷ giá học tập 25.000 VND/USD, cùng mã loại tỷ giá học tập FX-L và ngày quy đổi 30/11/2026. FX-L là định danh của hợp đồng mô phỏng, không tuyên bố là một cấu hình có sẵn trong SAP. Dòng VND giữ giá trị semantic VND. Không cần query vào một hệ thống tỷ giá thật để giải fixture.

| Nhóm | Revenue quy đổi | Bằng chứng |
|---|---:|---|
| A | 80.000.000 VND | R1–R4 |
| B từ VND | 60.000.000 VND | R5 |
| B từ USD | 3.500.000 VND | `(100−10+50) ×25.000` |
| B toàn bộ | 63.500.000 VND | Hai thành phần trên |
| Toàn phạm vi | **143.500.000 VND** | A 80.000.000 +B 63.500.000 |

Giữ cột transaction amount/currency và amount quy đổi/currency đích là những measure phân biệt. Không cộng cả original VND và converted VND vì đó có thể là cùng giá trị đo ở hai biểu diễn.

**Nhánh FX-DATE độc lập:** giả sử hợp đồng khác dùng 25.000 cho R6/R7 và 26.000 cho R8 theo ngày từng dòng; riêng nhánh này giả định ngày R6/R7 là 20/11 và R8 là 30/11, với hai mức rate đã cho. Khi đó doanh thu USD quy đổi là `90×25.000 +50×26.000 =3.550.000VND`, total 143.550.000 VND. Chênh 50.000 so FX-R0 phản ánh khác quy tắc ngày tỷ giá, không đủ để kết luận engine tính sai. Không áp cả hai nhánh rồi cộng lại.

**Nhánh thiếu tỷ giá độc lập:** R8 thiếu tỷ giá bắt buộc, R6/R7 vẫn tính được. Phần đã quy đổi là `140.000.000 +90×25.000 =142.250.000VND`, còn R8=50 USD chưa giải quyết. Phải công bố trạng thái chưa hoàn chỉnh hoặc chặn total theo hợp đồng; không gọi 142.250.000 là toàn doanh thu quy đổi và không coi R8 là 0.

### 6.4. Hồ sơ bàn giao mẫu

```yaml
measure_contract:
  id: SEM-R0
  source_context: SRC1_client100_ledger0L
  period_basis: posting_date_November_2026
  snapshot: R0
  grain: revenue_accounting_line
  source_amount:
    field: FIAmount
    representation: semantic_decimal_business_value
    currency_reference: TransactionCurrency
    currency_role: transaction
  business_revenue:
    formula: negative_of_FIAmount
    aggregate_within: [company, transaction_currency, selection]
  quantity:
    field: SalesQuantity
    unit_reference: SalesUnit
    meaning: signed_net_sales_quantity_of_fixture
    aggregate_within: [company, sales_unit, selection]
  converted_revenue:
    target_currency: VND
    rule_id: FX-R0
    synthetic_USD_to_VND_rate: 25000
    rate_rule_id: FX-L
    exchange_rate_date: 2026-11-30
    missing_rate: incomplete_not_zero
  expected:
    source_rows_and_keys: 8
    original_revenue: {VND: 140000000, USD: 140}
    quantity: {EA: 19, KG: 3}
    converted_revenue_VND: {A: 80000000, B: 63500000, TOTAL: 143500000}
  approval_status: learning_expected_results_not_tenant_execution
```

Trường số và tên context là mẫu của bài, không phải tên một CDS chuẩn. Hồ sơ thực tế phải ghi CDS/query/release/consumer thật và nguồn xác nhận của từng trường, nhưng vẫn giữ cách tách vai trò như trên.

### 6.5. Ba quyết định thiết kế và cổng ngoại lệ

1. **Giữ tham chiếu ở grain dòng trước khi tổng hợp.** Bắt được currency/unit rỗng, mapping sai và tác động theo từng chứng từ. Đổi currency label sau tổng không chữa được phép cộng đã mất nghĩa.
2. **Tách measure gốc khỏi measure quy đổi.** Có thể đối chiếu cùng tám khóa, giải thích khác biệt do FX và không cộng hai biểu diễn của cùng tiền.
3. **Kiểm số lượng/cấp chi tiết bên cạnh số ròng.** R3/R4 có net 0 ở tiền và lượng; bỏ cả cặp vẫn cho các total đúng nhưng mất hai chứng từ giải thích. Source contract yêu cầu tám khóa thì bản sáu khóa chưa đạt.

| Ca nghiệm thu | Đầu vào/biến đổi độc lập | Expected có thể kiểm |
|---|---|---|
| SEM-01 | Đọc R0 nguyên currency | 8 khóa; VND 140.000.000, USD 140; đúng A/B |
| SEM-02 | Tổng quantity theo unit | EA 19 và KG 3; không có tổng 22 |
| SEM-03 | FX-R0 đủ tỷ giá | A 80.000.000/B 63.500.000/total 143.500.000 VND |
| SEM-04 | Bỏ R3/R4 | Total tiền/lượng ròng giữ nguyên nhưng FAIL tập khóa 8; thiếu 2 tuple |
| SEM-05 | R6 bị join lặp hai lần | 9 dòng/8 khóa; USD 240; EA 24; converted total 146.000.000 VND, phải FAIL |
| SEM-06 | Thiếu tỷ giá R8 | Giữ ngoại lệ 50 USD; phần đã tính 142.250.000 VND không được coi total hoàn chỉnh |
| SEM-07 | U-A chỉ được A | Revenue 80.000.000 VND, quantity 8 EA, chỉ R1–R4; không lộ total toàn phạm vi |
| SEM-08 | U-0 không được tập dữ liệu | Không cung cấp số 143.500.000 hay dòng chi tiết qua bảng/export của tập bảo vệ |

Các ca quyền là yêu cầu thử của fixture. Không suy rằng quyền CDS nguồn tự chuyển thành quyền của dữ liệu đã sao chép sang kho hoặc file xuất. Phải xác minh từng đường tiêu thụ.

## 7. Đối chiếu trong từng consumer và khi thay đổi

### 7.1. Đừng dùng tổng của preview thay cho tổng của analytical query

Một preview dòng có thể cho thấy các giá trị để kiểm metadata và fixture. Analytical query có thể tính công thức sau tổng hợp hoặc exception aggregation; mô hình đích có thể có quy tắc khác nữa. Lưu cả đầu vào và phép tính của mỗi lớp:

| Lớp | Kiểm bằng gì? | Không được suy quá mức |
|---|---|---|
| CDS metadata | Phần tử, reference, aggregate annotation và expression đang active | Có `#SUM` là mọi consumer sẽ cộng đúng |
| Dòng được đọc/extract | Khóa, amount/currency, quantity/unit, trạng thái lỗi | Đọc được một sample là toàn bộ dữ liệu đầy đủ |
| Analytical query | Biến, dimensions, total, formula, exception dimensions, currency settings | SQL group-by giống tất cả engine behavior |
| Datasphere/BW model | Mapping role/semantics, cardinality, measure và conversion đã cấu hình | Metadata nguồn được bảo toàn tự động hoàn hảo |
| SAC/export | Cùng người dùng, model, selection, rounding và đơn vị trình bày | Story đẹp hoặc file có nhãn VND chứng minh conversion |

Nếu một measure tính `revenue/quantity`, phải ghi cả unit của kết quả như VND/EA hoặc USD/KG. Tài liệu SAP về analytical measures và calculated units giúp tra cấu trúc phù hợp của entity; công thức toán học đúng chưa đủ nếu metadata output làm consumer hiểu nó là currency amount thuần.

**Đổi dấu hiển thị khác đổi giá trị dùng trong công thức.** Trong phạm vi analytical query của tài liệu [Measures](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68b9c2480c274cdcb8ef74297f302564/ed3439d1237f4739ad02385723f88e52.html), `@AnalyticsDetails.query.reverseSign: true` chỉ đổi dấu trình bày; công thức khác dùng measure vẫn nhận giá trị gốc. Với FI signed −100 triệu, không suy rằng công thức nhận +100 chỉ vì ô hiển thị +100. Kiểm riêng giá trị đầu vào công thức và hiển thị; không áp kết luận này cho mọi cơ chế đổi dấu của SAC.

### 7.2. Làm tròn và scale là một lớp bằng chứng riêng

Trong fixture FX-R0, 143.500.000 VND có thể hiển thị 143,50 triệu VND. Export số semantic 143.500.000 và màn hình 143,50 không chênh nếu cùng scale. Ngược lại, thay nhãn USD thành VND nhưng giữ 140 vẫn là sai, không phải rounding.

Chốt sai số cho phép dựa trên độ chính xác của nguồn, quy tắc quy đổi và điểm làm tròn đã được duyệt. Dùng mẫu có số lẻ và credit memo để thử rounding từng dòng so với rounding sau cộng. Không đặt một dung sai rộng để che thiếu currency, dòng bị nhân hay thiếu tỷ giá. Giữ giá trị đầy đủ cho tính lại; chỉ round ở đúng lớp quy định.

### 7.3. Khi thay đổi, bảo vệ cả nghĩa lẫn số

Sau nâng cấp hoặc thay CDS, kiểm lại reference có còn trỏ đúng, currency role có đổi, unit có được projection mang qua, công thức có được áp đúng runtime và total có đổi theo dimensions không. Thay tên kỹ thuật trường hoặc migration entity là lý do phải chạy lại bộ hồi quy, không phải lý do viết lại expected cho khớp.

Nếu số tiền nguồn của R0 được bổ sung một credit memo mới sau cutoff, tạo phiên bản dữ liệu R1 riêng. Không thay tám dòng R0 hoặc sửa hồ sơ expected cũ rồi gọi là tái lập. Nếu chỉ metadata currency/unit sửa vì lỗi, ghi rõ phạm vi ảnh hưởng, kết quả trước/sau và người chấp nhận thay đổi.

## 8. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Gắn mọi amount với một currency trường gần nhất | Transaction amount bị hiểu theo company/group currency | Lập mapping từng amount–reference–role; đối chiếu chứng từ đại diện |
| Cộng VND 140.000.000 với USD 140 | Total không có đơn vị tiền tệ hợp lệ | Giữ hai nhóm hoặc quy đổi theo hợp đồng, không sửa label |
| Cộng EA 19 với KG 3 thành 22 | Bỏ mất ý nghĩa đo lường | Group theo unit; chỉ quy đổi những nhóm có quan hệ/hệ số được duyệt |
| Xem annotation là phép đổi tiền | Số nguồn không đổi nhưng bị gắn currency đích | Tách trường nguồn và trường conversion; kiểm tỷ giá/ngày/type và trace từng dòng |
| Dịch dấu thập phân lần nữa sau khi API đã trả semantic amount | Sai gấp 100 hoặc 0,01 mà UI vẫn có vẻ hợp lý | Xác minh biểu diễn nguồn và sample chứng từ, không áp công thức CURR mù |
| Cộng đơn giá hoặc lấy trung bình tỷ lệ công ty | Total không phản ánh trọng số | Giữ tử/mẫu cùng grain; tính lại công thức ở scope total |
| Cộng các snapshot số dư theo ngày | Gọi phát sinh tích lũy là số dư cuối kỳ | Chốt as-of/reference dimensions và ca ngày thiếu; không dùng SUM thời gian |
| Dùng null/0 cho tỷ giá thiếu rồi bỏ dòng khỏi đối chiếu | Có total thấp nhưng tưởng đầy đủ | Đếm dòng lỗi, giữ phần chưa tính và chặn/chấp nhận có điều kiện đúng hợp đồng |
| Join text/master nhân dòng measure | R0 thành 9 dòng hoặc nhiều hơn, tiền và quantity bị phình | Profiling cardinality theo đúng predicate trước/sau, so khóa và mỗi measure |
| Đảo dấu ở CDS rồi SAC đảo thêm lần nữa | Revenue/return có dấu sai hoặc subtotal sai | Trace FIAmount→business measure→display; thử hóa đơn và credit memo riêng |
| Chấp nhận vì net total bằng nhau | Bỏ cặp đảo R3/R4 vẫn qua | So 8 khóa, count, subtotal và dòng giải thích, không chỉ tổng |
| Xuất file bỏ currency/unit vì muốn gọn | Người nhận cộng trộn và mất phạm vi quyền | Giữ cột tham chiếu, mô tả scale và chỉ chia sẻ đúng audience/scope |

Các lỗi có thể xảy ra độc lập. Để chẩn đoán, chạy một biến đổi mỗi lần trên cùng baseline; không gom mọi lỗi vào một target rồi cố giải thích chênh bằng một con số.

## 9. Bài thực hành

### Bài 1. Chốt mapping trước khi tính total

Một CDS học tập có `TxnAmount`, `TxnCurrency`, `LocalAmount`, `LocalCurrency`, `Quantity` và `Unit`. Dữ liệu đã diễn giải semantic như sau:

| Khóa | Công ty | TxnAmount | TxnCurrency | LocalAmount | LocalCurrency | Quantity | Unit |
|---|---|---:|---|---:|---|---:|---|
| T1 | A | 100 | USD | 2.500.000 | VND | 5 | EA |
| T2 | A | −20 | USD | −500.000 | VND | −1 | EA |
| T3 | B | 30 | EUR | 810.000 | VND | 2 | KG |

Các amount trong bài tập này đã là doanh thu nghiệp vụ, không cần đổi dấu FI. Yêu cầu: lập bảng ba liên kết tham chiếu đúng cho `TxnAmount`, `LocalAmount`, `Quantity`; tính subtotal nguyên currency, total LocalAmount và quantity theo unit; nêu hai phép cộng bị cấm và một bằng chứng còn cần trước khi kết luận local amount đúng.

### Bài 2. Total đúng nhưng dữ liệu thiếu nghĩa

Dùng baseline R0 tám dòng mục 6. Target X bỏ cả R3/R4 nhưng có cùng total revenue nguyên currency và quantity ròng. Target Y giữ tám khóa nhưng projection làm R8 mất `SalesUnit`; app điền mặc định EA cho unit rỗng. Yêu cầu: lập bảng X/Y gồm số dòng, total nào có thể nhìn đúng, lỗi cần chặn, expected sửa và bằng chứng. Không thêm một lỗi join vào hai ca này.

### Bài 3. Tỷ giá thiếu và quy tắc ngày khác nhau

Dùng amount revenue USD của R6=100, R7=−10, R8=50 và revenue VND=140.000.000 như mục 6. Ba run độc lập:

- F1: đủ tỷ giá 25.000 cho mọi dòng USD.
- F2: R6/R7 dùng 25.000, R8 dùng 26.000 theo ngày dòng.
- F3: R8 không có tỷ giá bắt buộc, hai dòng còn lại dùng 25.000.

Yêu cầu: tính kết quả/giá trị đã tính của từng run, chỉ ra run nào không được công bố total hoàn chỉnh và giải thích vì sao chênh F1/F2 không tự chứng minh sai thuật toán. Nêu đủ điều kiện để tái lập quy đổi.

### Bài 4. Nghiệm thu công thức và snapshot

Một mô hình độc lập có hai công ty, cùng VND và cùng kỳ: actual A 80/plan A 100; actual B 60/plan B 40, đơn vị triệu VND. Một mô hình số dư khác có A/B cuối D1=100/50 và cuối D2=120/40. Người làm báo cáo đề nghị total tỷ lệ 115% và tổng số dư cuối D2=310 vì “cả hai trường đều có aggregation SUM”. Yêu cầu: tính kết quả đúng, viết biên bản chấp nhận/từ chối cho từng đề nghị, nêu hai bằng chứng mô hình cần kiểm và ba ca hồi quy với đầu vào/expected. Hai mô hình là hai bài toán riêng, không cộng actual vào số dư.

## 10. Câu hỏi tự kiểm tra

1. Vì sao gắn `@Semantics.amount.currencyCode` không chứng minh amount đã được quy đổi?
2. Hai công ty đều dùng trường company code currency amount. Điều đó có đủ để cộng toàn doanh nghiệp không?
3. Dòng credit memo chỉ sửa giá có quantity 0. Vì sao không thể lấy tổng các đơn giá dòng để tính đơn giá ròng?
4. Khi total có currency/unit không duy nhất hoặc hiển thị `*`, người kiểm phải làm gì trước khi xuất một con số?
5. Tại sao mất cả một cặp đảo net 0 vẫn phải FAIL khi source contract yêu cầu đầy đủ dòng chứng từ?

## 11. Đáp án gợi ý

<details>
<summary>Mở đáp án Bài thực hành</summary>

**Bài 1.** Bảng liên kết:

| Measure | Reference đúng | Vai trò và phép cộng |
|---|---|---|
| TxnAmount | TxnCurrency | Doanh thu nguyên tệ; giữ USD/EUR riêng |
| LocalAmount | LocalCurrency | Doanh thu theo tiền local đã có ở dòng; ở fixture đều VND nên được cộng sau xác minh |
| Quantity | Unit | Số lượng ròng; giữ EA/KG riêng |

Expected: USD=`100−20=80USD`, EUR=`30EUR`; LocalAmount=`2.500.000−500.000+810.000=2.810.000VND`; quantity EA=`5−1=4EA`, KG=`2KG`. Cấm cộng 80 USD+30 EUR thành 110 tiền chung và cấm cộng 4 EA+2 KG thành 6 đơn vị. Không cộng LocalAmount với TxnAmount vì vừa khác role/currency vừa có thể lặp cùng tiền. Cần trace local amount về nguồn hoặc quy tắc tỷ giá/ngày/type đã xác nhận; cùng VND trên ba hàng chưa chứng minh các giá trị được tạo đúng.

**Bài 2.**

| Target | Số dòng/khóa | Điều có thể nhìn đúng | Kết luận và expected sau sửa | Bằng chứng |
|---|---|---|---|---|
| X | 6/6 thay vì 8/8 | VND 140.000.000, USD 140, EA 19/KG 3 vì R3/R4 triệt tiêu | FAIL completeness; khôi phục R3/R4 thành 8 khóa, không sửa tiền ròng | Anti-join hai khóa thiếu và trace cặp đảo |
| Y | 8/8 | Tiền gốc vẫn đúng | FAIL metadata/unit; R8 phải KG 3; EA 19/KG 3, không EA 22 | Metadata output, tuple R8 và bảng quantity theo unit |

Không dùng total tiền để duyệt quantity. Không đổi unit của R8 thành EA chỉ để một total chạy được. Nếu unit thực tế chưa xác minh thì giữ ngoại lệ chưa rõ thay vì đoán.

**Bài 3.**

| Run | Thành phần USD quy đổi | Kết quả | Trạng thái |
|---|---:|---:|---|
| F1 | `(100−10+50)×25.000=3.500.000VND` | 143.500.000 VND | Expected hoàn chỉnh theo FX-R0 |
| F2 | `90×25.000+50×26.000=3.550.000VND` | 143.550.000 VND | Expected hoàn chỉnh theo quy tắc ngày riêng của F2 |
| F3 | `90×25.000=2.250.000VND`; còn 50 USD của R8 | Đã tính 142.250.000 VND, **không phải total hoàn chỉnh** | Chặn hoặc công bố phần chưa hoàn chỉnh theo quy trình đã duyệt |

F1/F2 chênh 50.000 vì khác hợp đồng ngày/tỷ giá cho R8. Để tái lập phải giữ amount/currency nguồn, đích VND, ngày/type/nguồn tỷ giá, logic chọn rate, điểm quy đổi/làm tròn và error handling. Thiếu rate không đồng nghĩa giao dịch bằng 0; tránh cộng giá trị 50 chưa quy đổi vào VND.

**Bài 4.** Actual total 140, plan total 140 nên tỷ lệ 100%. 115% là trung bình không trọng số sai mục tiêu. Số dư cuối D2=`120+40=160`; 310 là tổng ảnh D1+D2, không phải số dư cuối kỳ. Từ chối cả hai đề nghị và giữ expected độc lập cho hai mô hình.

Biên bản dưới đây là quyết định theo dữ kiện bài tập, chưa phải kết quả thực thi trên tenant:

| Mô hình/đề nghị | Quyết định và expected | Bằng chứng còn phải thu trước nghiệm thu triển khai | Người xác nhận |
|---|---|---|---|
| Tỷ lệ total = 115% | Từ chối; expected `(80+60)/(100+40)=100%` | Định nghĩa tử–mẫu; kết quả runtime ở subtotal A/B và total cùng kỳ/tiền/phiên bản, chứng minh tính sau tổng hợp đúng hợp đồng | Chủ chỉ tiêu và chủ query/model; QA lưu run |
| Số dư cuối D2 = 310 | Từ chối; expected `120+40=160` | Mốc as-of/reference dimensions và ảnh D2 của từng công ty; kết quả runtime không cộng D1 vào D2, xử lý ô thiếu theo quy tắc đã duyệt | Chủ số dư và chủ query/model; QA lưu run |

| Nội dung bàn giao | Phần cần kiểm |
|---|---|
| Công thức tỷ lệ | Tử/mẫu ở đúng grain/phiên bản/kỳ; phép tính tại total không cộng hoặc trung bình tỷ lệ dòng tùy ý |
| Số dư | Reference dimensions/mốc as-of và logic ảnh cuối; xử lý thiếu ngày, không dùng SUM trên thời gian |
| Người xác nhận | Chủ chỉ tiêu xác nhận nghĩa; chủ mô hình xác nhận runtime/metadata; QA lưu run chứng minh |

Ba ca hồi quy:

| Ca | Đầu vào | Expected/bằng chứng |
|---|---|---|
| RATIO-AB | A 80/100, B 60/40, cùng kỳ/VND | A 80%, B 150%, total 100%; trace tổng tử/mẫu 140/140 |
| BAL-D2 | D1 100/50, D2 120/40 | D2=160, không 310; lưu ảnh và mốc của hai công ty |
| BAL-MISSING | Giữ A/D2=120 nhưng bỏ B/D2, không có quy tắc carry-forward đã duyệt | Chưa đủ bằng chứng total D2; không tự 0, 40 hoặc 50 cho B; lưu ô thiếu và quyết định xử lý |

</details>

<details>
<summary>Mở đáp án Câu hỏi tự kiểm tra</summary>

1. Annotation khai báo trường currency tham chiếu; conversion còn cần phép tính, đồng tiền đích, ngày/type tỷ giá và xử lý lỗi. Một amount 100 USD vẫn là 100 USD sau khi chỉ gắn liên kết đúng.
2. Chưa đủ. Vai trò giống nhau có thể mang mã tiền khác nhau; còn phải thống nhất phạm vi, grain, dấu và quy đổi nếu muốn một total currency chung.
3. Đơn giá không cộng được và có dòng mẫu số 0. Trong nhóm USD/EA của fixture, tiền 90/quantity 5=18 USD/EA; giữ price adjustment trong tử số, không gán đơn giá 0 cho nó rồi tính trung bình.
4. Giữ chi tiết theo reference currency/unit, xem query/consumer xử lý và xác định có conversion hợp lệ không. Không đọc `*` như 0 hoặc bỏ mã để lấy SUM số học.
5. Net 0 chỉ che tác động tiền/lượng. Mất hai tuple làm thiếu lịch sử, số dòng và khả năng truy về chứng từ; hợp đồng 8 khóa không thể nghiệm thu bằng bản 6 khóa dù tổng giữ nguyên.

</details>

## 12. Checklist nghiệm thu hồ sơ ngữ nghĩa

- [ ] Mỗi measure có nghĩa nghiệp vụ, grain, dấu và vai trò currency/unit được chủ chỉ tiêu xác nhận.
- [ ] Metadata của đúng CDS/release cho thấy amount/quantity liên kết đúng phần tử tham chiếu còn tồn tại ở output.
- [ ] Đã kiểm giá trị currency/unit rỗng, không hợp lệ hoặc khác nhau trên dữ liệu thật/mẫu đại diện.
- [ ] Chưa cộng các tiền tệ hoặc đơn vị khác nhau khi không có hợp đồng quy đổi hợp lệ.
- [ ] Amount gốc, amount quy đổi và giá trị hiển thị được tách rõ, không dịch dấu thập phân/đổi dấu hai lần.
- [ ] Quy đổi có currency/unit đích, ngày/type/hệ số, làm tròn và error handling tái lập được.
- [ ] Ngoại lệ thiếu tỷ giá/unit có số dòng, giá trị ảnh hưởng và quyết định công bố, không bị biến thành 0 im lặng.
- [ ] Phép tổng hợp và công thức đúng theo từng chiều; tỷ lệ/đơn giá/số dư có các ca thử riêng.
- [ ] Tám khóa fixture, subtotal A/B, nhóm currency/unit và cặp đảo net 0 đã được đối chiếu, không chỉ grand total.
- [ ] Join/enrichment và replay không nhân tiền/quantity; count và distinct key cùng được kiểm.
- [ ] Query/model/SAC/export được so cùng scope, currency role, scale, cutoff và danh tính được phép.
- [ ] Hồ sơ lưu expected, run, bằng chứng, người xác nhận và phần chưa biết; không gán thử giả lập thành PASS trên tenant.

## 13. Ghi nhớ

Chú giải tốt không làm thay trách nhiệm chọn chỉ tiêu. Người đọc CDS phải bảo toàn chuỗi **trường số → tham chiếu → vai trò → grain → phép tính → tổng hợp → consumer**. Nếu một mắt xích chưa rõ, giữ nó thành ngoại lệ có chủ sở hữu; không dùng một total đúng tình cờ để đóng hồ sơ.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP đã được tra cứu cho các khái niệm dùng trong bài. Chọn đúng loại entity, release và runtime khi áp dụng; bộ R0, tỷ giá và tên trường mẫu ở đây là dữ kiện học tập, không phải cấu hình hoặc số liệu của một tenant thật.

1. [SAP ABAP Keyword Documentation — ABAP CDS: Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html): tra currency reference, xử lý amount và giới hạn các phép chuyển đổi theo loại CDS.
2. [SAP ABAP Keyword Documentation — CDS quantity field](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-quantity-field?locale=en-US&state=PRODUCTION&version=classic_2025): tra quan hệ quantity với unit key trong CDS.
3. [SAP ABAP Platform — Measures](https://help.sap.com/docs/ABAP_PLATFORM_NEW/68b9c2480c274cdcb8ef74297f302564/ed3439d1237f4739ad02385723f88e52.html): tra ngữ nghĩa amount/quantity và đơn vị của measure tính toán trong analytical query.
4. [SAP ABAP Analytics — Aggregation Steps](https://help.sap.com/docs/abap-cloud/abap-analytics/4930a72d0f794b0f99d2f66320ad39ae.html): tra thứ tự tính và quan hệ giữa standard aggregation, xử lý currency/unit và exception aggregation.
5. [SAP ABAP Keyword Documentation — CDS View Entity: Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions): tra tham số, độ chính xác và error handling của các hàm quy đổi đúng loại entity.
6. [SAP ABAP Analytics — Formula Exception Aggregation](https://help.sap.com/docs/ABAP_Cloud/abap-analytics/9c8fa069ca1f49a6bbba82aa16ea45b5.html?locale=en-US&state=PRODUCTION&version=s4_hana): tra reference dimensions và cách tổng hợp calculated measure/formula.
7. [SAP ABAP Platform — Currency Aggregation](https://help.sap.com/docs/ABAP_PLATFORM_NEW/12af290e80264faab3b1e6ac283950a2/2ac84bfd71904bdb899d59322f13b18e.html?locale=en-US&state=PRODUCTION&version=202510.001): tra cách analytical engine xử lý currency/unit không duy nhất ở kết quả tổng.
8. [SAP — Annotating Aggregate Functions in CDS](https://help.sap.com/docs/ABAP_PLATFORM_NEW/cc0c305d2fab47bd808adcad3ca7ee9d/3591dad835944d719be1c5f12b8ced98.html): tra aggregate annotation và việc giữ các giá trị có cùng ngữ nghĩa trong bối cảnh ứng dụng phân tích được tài liệu mô tả.
