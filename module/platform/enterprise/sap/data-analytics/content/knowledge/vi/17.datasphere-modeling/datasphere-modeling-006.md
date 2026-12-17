# Gán ngữ nghĩa số đo, tiền tệ và đơn vị tính

> **Trọng tâm bài học:** Gán đúng currency/unit chỉ có ý nghĩa khi giá trị đã đúng scale, mỗi measure có đúng tập dòng và phép tổng hợp phù hợp với grain. **Nguyên tắc cốt lõi:** Giữ riêng dữ liệu nguồn, binding, population và tham số quy đổi; đối chiếu khóa/payload cùng tổng theo từng đơn vị trước khi kết luận cho cả sản phẩm.

## Mục tiêu học tập

- Phân biệt measure với attribute, đơn vị kỹ thuật với đơn vị nghiệp vụ và định dạng với phép quy đổi.
- Thiết kế binding Amount with Currency và Quantity with Unit cho đúng vai trò của từng value.
- Tính riêng population tiền, lượng và pair; giữ NULL, dòng 0 và hai giao dịch hợp lệ cùng giá trị.
- Kiểm chứng SUM, ratio-of-sums và số dư snapshot ở đúng các chiều được phép tổng hợp.
- Giải thích chênh lệch do ngày tỷ giá, scale và làm tròn từng dòng hoặc sau tổng hợp bằng số liệu độc lập.
- Lập biên bản PASS/HOLD có phạm vi và cổng bằng chứng runtime/consumer chưa được kiểm.

Một cột có kiểu số chưa chắc là số đo. Một cột có nhãn USD chưa chắc chứa giá trị đã được chia đúng scale. Một số lượng có gắn KG cũng chưa chắc được phép cộng với số lượng của một loại sản phẩm khác. Gán ngữ nghĩa là nối **giá trị, đơn vị, grain, phép tổng hợp và phạm vi sử dụng** thành một hợp đồng có thể kiểm chứng, không chỉ làm cho bảng xem trước có thêm ký hiệu tiền.

Bài thuộc chương **Mô hình Datasphere**, module **SAP_DATA_ANALYTICS**: xây dựng và kiểm chứng báo cáo, kế hoạch và sản phẩm dữ liệu từ chứng từ SAP; liên kết dữ liệu đã chuẩn bị với mô hình và đường tiêu thụ. Phạm vi ở đây là ngữ nghĩa số đo trong fact và cách kiểm chứng khi đưa vào analytic model. Không dạy lại toàn bộ trích xuất, tạo connection hoặc thiết kế dimension.

**Ranh giới thực hành:** Tất cả object, chứng từ, tỷ giá, đơn vị quy ước và kết luận bên dưới là tổng hợp. Mã JavaScript chỉ tính trên hằng số và mảng trong bộ nhớ, không kết nối SAP, không gọi API, không ghi dữ liệu, không deploy hoặc công bố model. Các bước giao diện là kế hoạch thiết kế cho môi trường được phép, không phải biên bản đã thao tác tenant. Không dùng mật khẩu, token, dữ liệu khách hàng hoặc chứng từ thật.

## 1. Phân biệt các quyết định thường bị gộp làm một

### 1.1 Chọn measure hay attribute theo câu hỏi phân tích

SAP Datasphere cho phép chỉ định measure trong entity có Semantic Usage là Fact. Người thiết kế phải chủ động chọn các cột số cần phân tích, thay vì coi mọi cột số đều là measure. Tài liệu mô tả các thuộc tính của measure, trong đó có Aggregation, Semantic Type và Unit Column. [SAP: Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md).

Trong bài, `FISCAL_YEAR='2026'`, `DOCUMENT='000001'` và `ITEM='001'` là thuộc tính định danh hoặc phân loại, không phải lượng kinh tế để SUM. Đổi document thành số làm mất số 0 đầu mà vẫn không tạo ra một measure có nghĩa. `SOURCE_LINE=1` là một số đo hỗ trợ đếm dòng ở grain đã chốt; nó không thay thế khóa nghiệp vụ hay số chứng từ phân biệt.

Hãy hỏi: “Nếu bỏ một chiều khỏi bảng, con số này nên thay đổi như thế nào?” Nếu không có câu trả lời, chưa nên để mặc định SUM. Một giá bán đơn vị, một số dư cuối ngày và số tiền phát sinh đều có kiểu thập phân nhưng có quy tắc tổng hợp khác nhau.

### 1.2 Gán ý nghĩa số tiền và số lượng

Trong Data Builder, Amount with Currency đi cùng một attribute có semantic type Currency Code; Quantity with Unit đi cùng attribute Unit of Measure qua Unit Column. Các type này mô tả ý nghĩa của cột, không phải bằng chứng dữ liệu đã được quy đổi. [SAP: Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md).

Đối với sản phẩm của bài:

| Quyết định | Câu hỏi phải trả lời | Bằng chứng cần có |
|---|---|---|
| Vai trò cột | Đây là measure hay thuộc tính? | Hợp đồng chỉ tiêu, grain, khóa |
| Kiểu kỹ thuật | Cột chứa số nguyên, decimal hay mã? | Kiểu/precision/scale thực tế và kiểm miền |
| Đơn vị ngữ nghĩa | Giá trị đang mang currency, unit hoặc tỷ lệ nào? | Mapping value → đúng cột đơn vị, cùng vai trò |
| Phép tính | SUM, tỷ số sau tổng hợp hay chọn một mốc? | Expected độc lập cho nhiều mức drill |
| Trình bày | Hiển thị mấy chữ số và scale nào? | Mẫu hiển thị cùng giá trị thô |
| Quy đổi | Có tạo giá trị mới sang đơn vị khác không? | Quy tắc, tham số, reference version và đối chiếu |

Một lỗi có thể nằm ở bất kỳ hàng nào. Nhãn đúng nhưng scale sai vẫn là lỗi dữ liệu; value đúng nhưng gắn nhầm currency là lỗi ngữ nghĩa; cả hai đúng nhưng SUM giá đơn vị là lỗi phép tính.

### 1.3 Unit Column không phải cột trang trí

Attribute currency/unit vẫn thuộc cấu trúc dữ liệu và có thể được tham chiếu từ measure tương ứng. SAP phân biệt rõ chúng với các attribute khác và với key. [SAP: Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md).

Giả sử fact có cả `AMOUNT_DOCUMENT`/`CURRENCY_DOCUMENT` và `AMOUNT_COMPANY`/`CURRENCY_COMPANY`. Không được nối số tiền chứng từ với tiền tệ công ty chỉ vì công ty hiện tại thường dùng VND. Khi công ty hoặc nguồn đổi, một mapping sai vốn bị che sẽ xuất hiện thành số tiền không thể giải thích.

Giá trị, vai trò và currency phải đi thành cặp. Nếu chuyển dạng dài, grain phải chứa vai trò tiền tệ. Nếu giữ dạng rộng, từng measure phải có binding riêng. Không cộng hai vai trò với nhau như hai giao dịch mới.

## 2. Hợp đồng của LAB_SEM06 trước khi mở editor

### 2.1 Phạm vi và quy ước lưu trữ

Sản phẩm `LAB_SEM06` mô tả các dòng phát sinh tháng 11/2026 của một nguồn tổng hợp. Mỗi dòng là một item chứng từ. Tất cả dòng trong fixture dùng:

- System `LAB_S4`; client `100`; ledger `0L`; company `VN10`; fiscal year `2026`.
- Document từ `000001` đến `000012`; item `001`; các thành phần khóa đều là chuỗi.
- Grain chi tiết là `system + client + ledger + company + fiscalYear + document + item`.
- Snapshot S0 có mã `SYN_SEM06_S0`; cut `2026-12-01T02:00:00Z`; không tự suy cut từ thời gian xem trước.
- `amountMinor` đã có dấu theo hợp đồng nguồn. VND dùng scale 0; USD dùng scale 2. Đây là **hợp đồng fixture**, không phải tuyên bố cách lưu nội bộ của mọi bảng SAP.
- `qtyMilli` là số nguyên bằng số lượng nguồn nhân 1000. Ví dụ 1250 với KG là 1,250 KG; 2500000 với G là 2500 G.
- `MAT_E` là một loại hàng đếm được theo EA. `MAT_M` là một loại vật tư khối lượng. Hai loại không được gộp thành một “tổng sản lượng” vô đơn vị.
- Dấu âm là phát sinh trả lại đã chuẩn hóa; không đổi dấu thêm lần nữa khi gán semantic type.
- S1 chỉ là snapshot mới với ba sửa lỗi giả định được ghi rõ. Không sửa ngược S0 hay xem S1 là lần replay cùng ảnh.

Điểm quan trọng: `amountMinor=12345, USD` nghĩa là **123,45 USD**. Nếu đưa nguyên giá trị 12345 vào `AMOUNT_DOCUMENT` và gắn Currency Code USD thì đã phóng đại 100 lần. Việc thêm ký hiệu USD không thực hiện phép chia 100 thay người thiết kế.

Trong blueprint, `AMOUNT_DOCUMENT` phải chứa giá trị decimal theo đơn vị tiền thực; `AMOUNT_MINOR_AUDIT` có thể giữ để kiểm toán. Không cho consumer nhầm measure audit theo minor units với measure tiền tệ chính thức.

### 2.2 Dữ liệu S0 đầy đủ

Trong bảng, `NULL` là chưa có giá trị, không phải chuỗi `"NULL"` hay số 0. `id` chỉ là nhãn học tập, không thay khóa bảy trường. Cột qtyMilli có thể âm hoặc bằng 0 theo hợp đồng.

| id | document | product | currency | amountMinor | qtyMilli | unit |
|---|---|---|---|---:|---:|---|
| R01 | 000001 | MAT_E | VND | 1200000 | 10000 | EA |
| R02 | 000002 | MAT_E | VND | -200000 | -2000 | EA |
| R03 | 000003 | MAT_E | VND | 0 | 0 | EA |
| R04 | 000004 | MAT_M | USD | 12345 | 2500000 | G |
| R05 | 000005 | MAT_M | USD | -345 | -500000 | G |
| R06 | 000006 | MAT_M | VND | 500000 | 1250 | KG |
| R07 | 000007 | MAT_M | VND | 300000 | 750000 | G |
| R08 | 000008 | MAT_E | USD | 1 | 1000 | EA |
| R09 | 000009 | MAT_E | USD | 1 | 1000 | EA |
| R10 | 000010 | MAT_E | VND | 50000 | NULL | EA |
| R11 | 000011 | MAT_E | VND | NULL | 3000 | EA |
| R12 | 000012 | MAT_E | VND | 100 | 2000 | NULL |

R08 và R09 là hai chứng từ hợp lệ khác nhau, dù bằng tiền và số lượng. DISTINCT trên các cột trình bày có thể làm mất một trong hai. R03 cũng là một dòng cần giữ để kiểm đủ khóa dù không thay tổng tiền hay số lượng.

### 2.3 Cổng theo từng measure và cổng chung của sản phẩm

Không dùng một cờ “hợp lệ” duy nhất nếu các chỉ tiêu cần tập điều kiện khác nhau. Hợp đồng lab quy định:

1. Mọi phép tính phải qua cổng định danh: khóa đủ, không rỗng, không trùng; product nằm trong tập đã biết.
2. Tiền nguyên tệ cần amount là số nguyên minor hợp lệ và currency được biết.
3. Số lượng cần qtyMilli là số nguyên hợp lệ, unit được biết và phù hợp product.
4. Đơn giá cần **cả tiền và số lượng trên cùng tập dòng**, sau khi chuẩn hóa unit trong cùng product/currency. Mẫu số tổng phải dương trong chỉ tiêu đơn giá thuần của lab.
5. Phép đổi tiền cần thêm đúng currency nguồn/đích, reference date, rate type, snapshot tỷ giá và quy tắc làm tròn.
6. Cổng đầy đủ xét toàn bộ manifest yêu cầu. Tổng của tập đủ điều kiện không được đổi tên thành tổng đầy đủ khi còn dòng chặn.

S0 do đó có ba kết luận khác nhau:

| Cổng | Dòng đủ điều kiện | Ngoại lệ | Kết luận đối với đủ 12 dòng |
|---|---:|---|---|
| Tiền nguyên tệ | 11 | R11 thiếu amount | HOLD tiền đầy đủ |
| Số lượng nguồn | 10 | R10 thiếu qty; R12 thiếu unit | HOLD số lượng đầy đủ |
| Tiền và lượng cùng dòng | 9 | R10, R11, R12 | HOLD đơn giá đầy đủ |

R12 có amount và currency đã biết, nên vẫn tính được trong tập tiền đủ điều kiện; điều đó không làm số lượng của nó hợp lệ. R11 ngược lại có số lượng hợp lệ, nhưng không được tự bù amount=0. Với sản phẩm đòi cả tiền và lượng, phải báo các ngoại lệ và giữ cổng, không tùy tiện dùng mẫu số từ tập 10 dòng với tử số từ tập 11 dòng.

## 3. Thiết kế danh mục ngữ nghĩa có thể kiểm lại

Sơ đồ dưới là chuỗi kiểm chứng của lab, không phải luồng đã chạy trên tenant. Nhánh HOLD có thể chỉ chặn một chỉ tiêu hoặc chặn toàn bộ sản phẩm tùy hợp đồng population đã ghi.

```mermaid
flowchart TD
    A["Chốt grain manifest và chỉ tiêu"] --> B["Giữ raw scale currency và unit nguồn"]
    B --> C["Tách attribute và measure cần phân tích"]
    C --> D["Lập binding value với đúng cột code"]
    D --> E["Kiểm riêng population tiền lượng và pair"]
    E --> F{"Đủ dữ liệu cho chỉ tiêu đang xét?"}
    F -- Chưa --> H["HOLD tập đầy đủ và ghi khóa ngoại lệ"]
    F -- Có --> G["Tổng hợp theo currency product unit và grain"]
    G --> I{"Có yêu cầu conversion?"}
    I -- Có --> J["Chốt date rate type reference và rounding"]
    I -- Không --> K["So khóa payload và nhóm với expected độc lập"]
    J --> K
    K --> L{"Đúng cả dữ liệu và hợp đồng ngữ nghĩa?"}
    L -- Chưa --> H
    L -- Có --> M["PASS riêng fixture; giữ cổng runtime và consumer"]
```

### 3.1 Blueprint cho fact chi tiết

Tên cột sau là thiết kế lab, không phải object chuẩn SAP. Việc ghi bảng này không tạo entity thật.

| Cột blueprint | Vai trò | Ý nghĩa và binding | Quy tắc kiểm |
|---|---|---|---|
| SYSTEM/CLIENT/LEDGER/COMPANY/YEAR/DOC/ITEM | Attribute/key | Danh tính bảy thành phần | Chuỗi không NULL, duy nhất tổ hợp |
| PRODUCT | Attribute | Phân biệt MAT_E/MAT_M | Không cộng lượng khác bản chất |
| AMOUNT_DOCUMENT | Measure | Amount with Currency → CURRENCY_DOCUMENT | Decimal đúng scale, dấu nguồn |
| CURRENCY_DOCUMENT | Attribute | Currency Code | Không đổi nhãn thay quy đổi |
| QUANTITY_SOURCE | Measure | Quantity with Unit → UNIT_SOURCE | qtyMilli/1000, giữ âm và 0 |
| UNIT_SOURCE | Attribute | Unit of Measure | EA/G/KG theo hợp đồng |
| QUANTITY_BASE | Measure | Quantity with Unit → UNIT_BASE | MAT_E: EA; MAT_M: KG |
| UNIT_BASE | Attribute | Unit of Measure | Cùng value sau quy đổi unit |
| SOURCE_LINE | Measure hỗ trợ | 1 cho mỗi dòng manifest | SUM chỉ có nghĩa ở grain chi tiết |
| SNAPSHOT_ID/RULE_VERSION | Attribute audit | Ảnh nguồn/quy tắc | Không dùng làm phát sinh mới |
| MONEY_GATE/QTY_GATE/PAIR_GATE | Attribute chất lượng | Trạng thái theo measure | Có lý do và owner |

Từ điển phải lưu cả **đơn vị kỹ thuật** và **đơn vị nghiệp vụ**. `amountMinor` và `AMOUNT_DOCUMENT` không được dùng cùng tên business. `qtyMilli` không được gắn KG trực tiếp khi nó còn là số nguyên nhân 1000.

Không đặt currency cố định VND cho `AMOUNT_DOCUMENT` vì một phần lớn fixture là VND. Cột này có cả USD. Nếu tạo measure đã quy đổi VND thì dùng tên riêng, giữ nguồn và mã VND mới; nếu chuyển dạng dài thì thêm vai trò vào grain và khóa.

Để chuyển blueprint thành một bản thiết kế Data Builder có thể kiểm, người có quyền cần xác minh trên đúng fact/output:

1. Đưa AMOUNT_DOCUMENT và QUANTITY_SOURCE vào danh sách Measures bằng Change to Measure; không đưa DOCUMENT hoặc YEAR vào đó.
2. Ở AMOUNT_DOCUMENT, chọn Semantic Type là Amount with Currency và Unit Column là CURRENCY_DOCUMENT đã mang type Currency Code.
3. Ở QUANTITY_SOURCE, chọn Quantity with Unit và UNIT_SOURCE đã mang type Unit of Measure; nếu thêm QUANTITY_BASE thì bind với UNIT_BASE, không tái dùng UNIT_SOURCE cho giá trị đã đổi sang KG.
4. Với amount phát sinh và quantity trong từng nhóm đồng nhất của lab, blueprint chọn SUM; các chiều currency/unit/product bắt buộc và cổng chất lượng vẫn phải được kiểm. Mặc định SUM không tự bảo đảm một grand total có nghĩa.
5. Đơn giá được thiết kế như chỉ tiêu dẫn xuất từ hai tổng trên cùng tập pair, không nhập giá dòng rồi đặt SUM. Kiểm công thức, aggregation và ngữ cảnh ở analytic model riêng; không suy cấu hình của lớp fact đã đủ cho mọi consumer.

Đây là phiếu thiết kế, không phải log đã bấm các menu. Trước khi công nhận hoàn tất cần đọc lại cặp measure–unit và giá trị output của bản có hiệu lực, rồi thử tối thiểu R03/R04/R05/R10/R12. Các label thực tế cần đối chiếu theo editor và release. [SAP: Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md).

### 3.2 Thử mapping bằng phản ví dụ, không chỉ đọc nhãn

Một phiếu mapping cần ví dụ cho ít nhất các lớp sau:

- USD có phần lẻ: R04 phải đọc thành 123,45 USD, không phải 12345 USD.
- Dòng trả lại: R05 giữ -3,45 USD, không thành dương vì quy tắc màu hiển thị hoặc loại chứng từ.
- Dòng bằng 0: R03 tồn tại, hiển thị zero theo hợp đồng; không bị điều kiện `amount > 0` loại đi.
- Lượng khác unit: R04 là 2500 G, R06 là 1,250 KG. Cùng một measure nguồn nhưng không cộng trực tiếp hai con số thô như cùng đơn vị.
- Lượng thiếu: R10 chưa có quantity, không mặc định 0 chỉ để hoàn thành metadata.
- Có quantity nhưng thiếu unit: R12 chưa thể quy đổi quantity, dù amount VND vẫn hiểu được.
- Hai bản hợp lệ giống số: R08/R09 phải còn hai khóa, tổng 0,02 USD chứ không phải 0,01.

Không có quy tắc nào trong danh sách yêu cầu lấy dữ liệu thật. Các phản ví dụ có thể thử bằng fixture; khả năng thực thi và cách consumer hiển thị phải kiểm riêng khi có môi trường được phép.

### 3.3 Không biến bài thành hướng dẫn tạo quyền hoặc phát hành

Data Builder và analytic model có yêu cầu quyền riêng. Mô hình semantic đúng không có nghĩa người dùng được xem mọi dòng. Khi thử nghiệm thật, chỉ nhờ người có vai trò phù hợp xác minh object, phiên bản và phạm vi; không mở rộng quyền, bỏ Data Access Control hoặc bật công bố để làm bài “đạt”.

Analytic model cung cấp lớp phân tích trên fact và có cách xem trước dạng phân tích. Save và Deploy là hai mốc khác nhau; preview của thiết kế chưa xác nhận consumer đang dùng đúng bản runtime. [SAP: Creating an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/creating-an-analytic-model-e5fbe9e.md).

## 4. Phép tổng hợp phải phù hợp với ý nghĩa

### 4.1 Tiền phát sinh cộng được trong cùng currency và vai trò

Đối với S0, tiền đủ điều kiện có tổng:

- VND: `1200000 - 200000 + 0 + 500000 + 300000 + 50000 + 100 = 1850100` minor VND, tức 1850100 VND.
- USD: `12345 - 345 + 1 + 1 = 12002` minor USD, tức 120,02 USD.

Không có tổng “1862102 tiền”. Hai số nguyên minor không cùng đơn vị; chia tất cả cho 100 cũng sai vì VND của fixture dùng scale 0. Kể cả khi consumer có cách hiển thị hỗn hợp, người nghiệm thu vẫn phải chứng minh business contract chứ không suy từ hình thức một ô tổng.

Các số trên chỉ thuộc tập 11 dòng đã biết tiền. Chúng chưa bao gồm giá trị của R11. Kết luận đúng là “tổng tập tiền đã biết; một dòng chưa xác định”, không phải “tổng toàn bộ là 1850100 VND và 120,02 USD”.

### 4.2 Số lượng nguồn giữ riêng unit; lượng chuẩn giữ riêng bản chất

S0 có lượng đủ điều kiện:

| Product/unit nguồn | Tổng qtyMilli | Số lượng theo đơn vị nguồn | Ghi chú |
|---|---:|---:|---|
| MAT_E/EA | 13000 | 13 EA | Có R11; chưa có lượng R10/R12 |
| MAT_M/G | 2750000 | 2750 G | 2500 - 500 + 750 |
| MAT_M/KG | 1250 | 1,250 KG | Riêng R06 |

Chuẩn hóa G → KG trong lab cho `2750/1000 + 1,250 = 4,000 KG`. Sau đó có hai nhóm lượng chuẩn: MAT_E/EA=13 và MAT_M/KG=4. Không cộng 13+4 thành “17 đơn vị sản lượng”. Product được giữ vì quy đổi đơn vị không chứng minh các vật tư có cùng ý nghĩa cộng được.

Tài liệu conversion measure cho unit yêu cầu dữ liệu hỗ trợ thích hợp và nhấn mạnh việc đổi giữa các đơn vị cùng loại đo, ví dụ kg/g. Đây khác với đổi hộp của một sản phẩm thành cái theo định mức đóng gói riêng. Các phương án xử lý lỗi conversion cũng phải được xét, không coi kết quả NULL hay giữ nguyên là thành công. [SAP: Create a Conversion Measure for Units](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-conversion-measure-for-units-965ce56.md).

Oracle của bài chỉ hỗ trợ chính xác EA, KG và G theo hợp đồng; nó không là thư viện chuyển mọi UoM của SAP. Độ phân giải lượng đích là 0,001 KG. Nếu số liệu G không biểu diễn đúng ở độ phân giải đó, oracle chặn thay vì làm tròn ngầm.

### 4.3 Đơn giá là tỷ số, không phải tổng các giá dòng

Với tập pair S0, VND/MAT_E có R01, R02, R03:

- Tiền = 1000000 VND.
- Lượng = 8 EA.
- Đơn giá thuần theo hợp đồng = `1000000/8 = 125000 VND/EA`.

Lấy trung bình giá hai dòng có lượng khác 0 cho `(120000 + 100000)/2 = 110000 VND/EA`, không bằng tỷ số tổng. R03 có 0/0 nên không được tự cho giá 0 rồi đưa vào trung bình. Credit R02 có tiền và lượng cùng âm, nên giá dòng 100000 không có nghĩa cần đổi dấu giá thêm lần nữa.

Trong các nhóm pair khác của S0:

| Currency/product/unit chuẩn | Tiền theo đơn vị thực | Lượng chuẩn | Tỷ số tiền/lượng |
|---|---:|---:|---:|
| VND/MAT_E/EA | 1000000 VND | 8 EA | 125000 VND/EA |
| USD/MAT_E/EA | 0,02 USD | 2 EA | 0,01 USD/EA |
| VND/MAT_M/KG | 800000 VND | 2 KG | 400000 VND/KG |
| USD/MAT_M/KG | 120,00 USD | 2 KG | 60 USD/KG |

Đừng lấy tổng tiền từ cổng money và tổng lượng từ cổng qty để chia: hai tập đó khác nhau. Hợp đồng của lab chỉ cho tỷ số khi mẫu số tổng dương; net quantity bằng 0 hoặc âm giữ UNDEFINED/HOLD cho chỉ tiêu đơn giá này, không tự dùng mẫu số 1 hay lấy trị tuyệt đối. Một sản phẩm khác có thể quy định giá trả hàng riêng, nhưng cần một chỉ tiêu khác với điều kiện rõ ràng.

Calculated measure trong analytic model cho phép biểu thức trên measure, trong đó tài liệu có ví dụ Amount/Quantity. Công thức phải được kiểm ở từng mức drill, bao gồm mẫu số bằng 0 và tập dòng tham gia; không chỉ chép tên công thức rồi kết luận đúng. [SAP: Create a Calculated Measure](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-calculated-measure-cf6bd08.md).

Không tự bịa semantic type “Price per KG”. Amount with Currency chỉ mô tả phần tiền của đơn giá; denominator unit, product, công thức và điều kiện chia vẫn cần được thể hiện trong thiết kế, tên chỉ tiêu và các chiều bắt buộc.

### 4.4 Số dư và tỷ lệ không được hưởng SUM chỉ vì là số

Xét bảng tồn kho tổng hợp riêng, không cộng với fact giao dịch S0:

| Date | Store | Product | Qty | Unit |
|---|---|---|---:|---|
| 2026-11-29 | A | MAT_E | 100 | EA |
| 2026-11-29 | B | MAT_E | 80 | EA |
| 2026-11-30 | A | MAT_E | 120 | EA |
| 2026-11-30 | B | MAT_E | 70 | EA |

Tồn toàn hệ thống ngày 29 là 180 EA; ngày 30 là 190 EA. Tổng 370 EA qua hai snapshot không phải tồn cuối tháng. Một rule “lấy cuối” còn cần chiều ngày, mức chi tiết và cách xử lý thiếu mốc cho từng store. Không dùng MAX(quantity) như tên khác của LAST: B cuối kỳ là 70 nhưng MAX là 80.

Tài liệu analytic model phân biệt standard aggregation với exception aggregation và nêu trình tự standard aggregation → formula → exception aggregation. Ví dụ tồn kho cần xét chiều thời gian. Không lấy hành vi của một query khác làm mặc định cho measure đang thiết kế. [SAP: Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md).

Với tỷ lệ, giữ tử số và mẫu số. Hai bộ phận có hoàn thành 1/2 và 9/10: trung bình hai tỷ lệ là 70%, nhưng tỷ lệ chung là 10/12 ≈83,3333%. Định dạng Percent không quyết định nên dùng số 0,833333 hay số 83,3333 làm giá trị lưu; hợp đồng phải nói rõ để tránh nhân 100 lần nữa.

## 5. Tách định dạng, đổi scale và quy đổi thật

### 5.1 Ba thao tác không tương đương

1. Hiển thị 1200000 VND thành “1,20 triệu VND” chỉ thay cách trình bày.
2. Chuyển 12345 minor USD thành 123,45 USD đổi biểu diễn theo scale nguồn đã chốt, không phải ngoại hối.
3. Chuyển 123,45 USD thành VND tạo một giá trị kinh tế theo bộ tham số tỷ giá, không phải đổi nhãn.

Sự phân biệt tương tự áp dụng cho qtyMilli, G và KG. “2500000” trong cột audit, “2500 G” trong số lượng nguồn và “2,500 KG” trong số lượng chuẩn có cùng căn cứ nhưng không cùng giá trị số để nhập trực tiếp vào một measure.

Định dạng decimal không khôi phục độ chính xác đã bị làm tròn từ trước. Nếu pipeline đã làm USD 123,45 thành 123, SAP Datasphere không thể suy ngược 0,45 chỉ bằng Semantic Type. Cần phát hiện ở đối chiếu nguồn, không giải thích là khác format.

### 5.2 Tỷ giá lab là hằng số tổng hợp có ngữ cảnh

Bài dùng đúng một bảng tỷ giá học tập `SYN_RATE_M1`, quy ước yết trực tiếp VND trên một USD:

| Client | Source | Target | Reference date | Rate type | Giá trị lab |
|---|---|---|---|---|---:|
| 100 | USD | VND | 2026-11-30 | M_LAB | 25150 VND/USD |
| 100 | USD | VND | 2026-12-01 | M_LAB | 25100 VND/USD |

Không coi M_LAB là cấu hình chuẩn SAP, không dùng tỷ giá này cho báo cáo tài chính thật. Không giả định đảo cặp chỉ cần đổi nhãn. Trong fixture chỉ hỗ trợ hai rate nói trên, VND→VND đồng nhất và không có tìm tỷ giá chéo hay chọn gần nhất.

Các tham số target currency, reference date và exchange rate type có thể được điều khiển bằng variable trong conversion measure của analytic model. Giá trị variable cần được giữ trong manifest nghiệm thu để hai phép đọc không dùng hai bối cảnh khác nhau. [SAP: Use Variables for Conversion](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/use-variables-for-conversion-0379a7c.md).

Khi áp dụng thật, trước hết xác minh khả năng conversion, các object tỷ giá được hỗ trợ và dữ liệu tham chiếu trong đúng space. Gán Currency Code không tự tạo bảng tỷ giá. Không tự tạo/import/share dữ liệu chuyển đổi trong bài này. Tương tự, SAP có cơ chế chuẩn bị T006* cho conversion unit; việc có bảng được share không thay yêu cầu các object phù hợp của space nhận. [SAP: Enabling Unit Conversion with T006* Tables and Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enabling-unit-conversion-with-t006-tables-and-views-15e095d.md).

### 5.3 Chốt làm tròn tại đâu, bằng quy tắc nào

Lab chọn làm tròn số tiền quy đổi **từng dòng** về VND nguyên, nửa đơn vị ra xa 0. Ví dụ +251,5 →252 và -251,5 →-252. Đây là chính sách học tập có tên `LINE_HALF_AWAY_VND0`, không khẳng định là mặc định mọi engine SAP.

Tại reference date 30/11:

| id USD | USD theo đơn vị thực | VND chính xác trước làm tròn | VND sau làm tròn từng dòng |
|---|---:|---:|---:|
| R04 | 123,45 | 3104767,5 | 3104768 |
| R05 | -3,45 | -86767,5 | -86768 |
| R08 | 0,01 | 251,5 | 252 |
| R09 | 0,01 | 251,5 | 252 |
| Tổng | 120,02 | 3018503 | 3018504 |

Nếu cộng 120,02 USD trước rồi quy đổi/làm tròn một lần thì nhận 3018503 VND. Chênh lệch một VND không phải lý do tùy tiện nâng tolerance hoặc ghi đè expected. Nó chỉ ra hai hợp đồng làm tròn khác nhau. Chọn một hợp đồng, lưu cả subtotal chính xác nếu cần, rồi kiểm theo đúng hợp đồng đó.

Không làm tròn từng giá đơn vị trước khi tính lại doanh thu. Đơn giá là chỉ tiêu dẫn xuất; đối chiếu amount gốc và quantity gốc vẫn là căn cứ. Cũng không dùng sai số hiển thị để che khác currency, thiếu khóa hoặc conversion chưa có rate.

### 5.4 Thiếu rate hoặc unit không được biến thành số 0 hợp lệ

Nếu conversion trả NULL, cần biết đó là do nguồn NULL, thiếu rate, cặp không hỗ trợ, thiếu quyền hay lỗi query. Giữ cột nguồn và reason, không dùng `COALESCE(converted,0)` để làm total dễ cộng. Nếu chính sách kỹ thuật giữ unconverted, không gắn đồng loạt target VND cho các dòng vẫn là USD.

Một bảng “converted total” chỉ được công bố khi đã kiểm đầy đủ population: đủ số dòng cần đổi, đúng cặp nguồn–đích, đúng tham số và có status riêng từng dòng. `SUM` bỏ qua NULL có thể tạo tổng trông bình thường nhưng chưa đầy đủ.

## 6. Oracle độc lập trong bộ nhớ

Mã dưới tự chứa fixture và expected. Chạy bằng JavaScript hỗ trợ BigInt, chẳng hạn Node.js; không cần package, không đọc file, không có network, không ghi bảng hoặc filesystem. Các số nguyên trong input là miền lab, không phải kiểu dữ liệu HANA được phát hiện tự động.

`moneyOK`, `quantityOK` và `pair` kiểm ba tập khác nhau. Hàm tổng trả chuỗi số nguyên để không mất chính xác qua Number; đơn giá trả tử/mẫu thay vì làm tròn sớm. Có kiểm cả âm, 0, NULL, thiếu unit, key trùng, mất dòng 0, binding sai, rate sai và định dạng hiển thị không thay raw.

```javascript
'use strict';
const fail = m => { throw new Error(m); };
const assert = (ok, m) => { if (!ok) fail(m); };
const same = (a,b,m) => assert(JSON.stringify(a) === JSON.stringify(b), m);
const clone = x => structuredClone(x);
const scale = Object.freeze({VND:0,USD:2});
const rows = [
 ['R01','000001','MAT_E','VND',1200000,10000,'EA'],
 ['R02','000002','MAT_E','VND',-200000,-2000,'EA'],
 ['R03','000003','MAT_E','VND',0,0,'EA'],
 ['R04','000004','MAT_M','USD',12345,2500000,'G'],
 ['R05','000005','MAT_M','USD',-345,-500000,'G'],
 ['R06','000006','MAT_M','VND',500000,1250,'KG'],
 ['R07','000007','MAT_M','VND',300000,750000,'G'],
 ['R08','000008','MAT_E','USD',1,1000,'EA'],
 ['R09','000009','MAT_E','USD',1,1000,'EA'],
 ['R10','000010','MAT_E','VND',50000,null,'EA'],
 ['R11','000011','MAT_E','VND',null,3000,'EA'],
 ['R12','000012','MAT_E','VND',100,2000,null]
].map(([id,document,product,currency,amountMinor,qtyMilli,unit]) => ({
 id,system:'LAB_S4',client:'100',ledger:'0L',company:'VN10',
 fiscalYear:'2026',document,item:'001',product,currency,
 amountMinor,qtyMilli,unit
}));
const keyFields = ['system','client','ledger','company','fiscalYear','document','item'];
const key = r => JSON.stringify(keyFields.map(f=>r[f]));
const int = Number.isSafeInteger;
function validate(rs) {
 const seen = new Set();
 for (const r of rs) {
  assert(keyFields.every(f=>typeof r[f]==='string' && r[f].trim()!==''),'KEY');
  assert(!seen.has(key(r)),'DUPLICATE_KEY'); seen.add(key(r));
  assert(['MAT_E','MAT_M'].includes(r.product),'PRODUCT');
  assert(Object.hasOwn(scale,r.currency),'CURRENCY');
  assert(r.amountMinor===null || int(r.amountMinor),'AMOUNT_TYPE');
  assert(r.qtyMilli===null || int(r.qtyMilli),'QUANTITY_TYPE');
  assert(r.unit===null || ['EA','G','KG'].includes(r.unit),'UNIT');
  if (r.unit!==null) {
   assert(r.product==='MAT_E' ? r.unit==='EA' : ['G','KG'].includes(r.unit),'UNIT_PRODUCT');
  }
 }
 return rs;
}
const moneyOK = r => r.amountMinor!==null;
const quantityOK = r => r.qtyMilli!==null && r.unit!==null;
const pair = r => moneyOK(r) && quantityOK(r);
function groups(rs, groupFn, valueFn) {
 const out = new Map();
 for (const r of rs) {
  const g = groupFn(r); out.set(g,(out.get(g)||0n)+valueFn(r));
 }
 return Object.fromEntries([...out].sort(([a],[b])=>a.localeCompare(b))
  .map(([g,v])=>[g,v.toString()]));
}
const money = rs => groups(rs.filter(moneyOK),r=>r.currency,r=>BigInt(r.amountMinor));
const quantity = rs => groups(rs.filter(quantityOK),r=>r.product+'/'+r.unit,r=>BigInt(r.qtyMilli));
function baseQuantity(r) {
 assert(quantityOK(r),'MISSING_QUANTITY_OR_UNIT');
 if (r.unit==='EA') return {unit:'EA',milli:BigInt(r.qtyMilli)};
 if (r.unit==='KG') return {unit:'KG',milli:BigInt(r.qtyMilli)};
 assert(r.unit==='G','UNSUPPORTED_UNIT');
 assert(BigInt(r.qtyMilli)%1000n===0n,'TARGET_QUANTITY_PRECISION');
 return {unit:'KG',milli:BigInt(r.qtyMilli)/1000n};
}
const baseTotals = rs => groups(rs.filter(quantityOK),
 r=>r.product+'/'+baseQuantity(r).unit,r=>baseQuantity(r).milli);
function prices(rs) {
 const buckets = new Map();
 for (const r of rs.filter(pair)) {
  const q = baseQuantity(r); const g=r.currency+'/'+r.product+'/'+q.unit;
  const b=buckets.get(g)||{a:0n,q:0n};
  b.a+=BigInt(r.amountMinor); b.q+=q.milli; buckets.set(g,b);
 }
 return Object.fromEntries([...buckets].sort(([a],[b])=>a.localeCompare(b))
  .map(([g,b])=>[g,{amountMinor:b.a.toString(),quantityMilli:b.q.toString(),
   price:b.q>0n ? (b.a*1000n).toString()+'/'+
    (b.q*10n**BigInt(scale[g.split('/')[0]])).toString() : null}]));
}
const rates = [
 {client:'100',from:'USD',to:'VND',date:'2026-11-30',type:'M_LAB',n:25150n,d:1n},
 {client:'100',from:'USD',to:'VND',date:'2026-12-01',type:'M_LAB',n:25100n,d:1n}
];
function roundHalfAway(n,d) {
 assert(d>0n,'DENOMINATOR');
 const sign=n<0n?-1n:1n; const a=n<0n?-n:n;
 return sign*((a+d/2n)/d);
}
function convert(r,{client='100',date='2026-11-30',type='M_LAB',to='VND'}={}) {
 assert(moneyOK(r),'MISSING_AMOUNT'); assert(to==='VND','TARGET_CURRENCY');
 if (r.currency==='VND') return {value:BigInt(r.amountMinor),currency:to};
 const hit=rates.filter(x=>x.client===client && x.from===r.currency && x.to===to
  && x.date===date && x.type===type);
 assert(hit.length===1,'RATE_NOT_UNIQUE_OR_MISSING');
 const x=hit[0];
 return {value:roundHalfAway(BigInt(r.amountMinor)*x.n,
  10n**BigInt(scale[r.currency])*x.d),currency:to};
}
const convertedTotal = (rs,p) => rs.filter(moneyOK)
 .reduce((s,r)=>s+convert(r,p).value,0n).toString();
function readback(expected,actual) {
 validate(expected); validate(actual);
 const e=new Map(expected.map(r=>[key(r),r]));
 const a=new Map(actual.map(r=>[key(r),r]));
 let missing=0,extra=0,changed=0;
 const payload = r => JSON.stringify([r.product,r.currency,r.amountMinor,r.qtyMilli,r.unit]);
 for(const [k,r] of e) { if(!a.has(k)) missing++; else if(payload(r)!==payload(a.get(k))) changed++; }
 for(const k of a.keys()) if(!e.has(k)) extra++;
 return {missing,extra,changed};
}
function rejects(fn,m) {
 let rejected=false; try { fn(); } catch { rejected=true; }
 assert(rejected,m);
}
validate(rows);
same(rows.filter(moneyOK).length,11,'S0_MONEY_COUNT');
same(rows.filter(quantityOK).length,10,'S0_QUANTITY_COUNT');
same(rows.filter(pair).length,9,'S0_PAIR_COUNT');
same(money(rows),{USD:'12002',VND:'1850100'},'S0_MONEY');
same(quantity(rows),{'MAT_E/EA':'13000','MAT_M/G':'2750000','MAT_M/KG':'1250'},'S0_QUANTITY');
same(baseTotals(rows),{'MAT_E/EA':'13000','MAT_M/KG':'4000'},'S0_BASE');
same(prices(rows),{
 'USD/MAT_E/EA':{amountMinor:'2',quantityMilli:'2000',price:'2000/200000'},
 'USD/MAT_M/KG':{amountMinor:'12000',quantityMilli:'2000',price:'12000000/200000'},
 'VND/MAT_E/EA':{amountMinor:'1000000',quantityMilli:'8000',price:'1000000000/8000'},
 'VND/MAT_M/KG':{amountMinor:'800000',quantityMilli:'2000',price:'800000000/2000'}
},'S0_PRICE');
const s1=clone(rows);
s1.find(r=>r.id==='R10').qtyMilli=2000;
s1.find(r=>r.id==='R11').amountMinor=150000;
s1.find(r=>r.id==='R12').unit='EA';
validate(s1);
same(s1.filter(pair).length,12,'S1_PAIR_COUNT');
same(money(s1),{USD:'12002',VND:'2000100'},'S1_MONEY');
same(baseTotals(s1),{'MAT_E/EA':'17000','MAT_M/KG':'4000'},'S1_BASE');
same(prices(s1)['VND/MAT_E/EA'],{
 amountMinor:'1200100',quantityMilli:'15000',price:'1200100000/15000'
},'S1_EA_PRICE');
same(convertedTotal(rows),'4868604','S0_CONVERSION_KNOWN_ONLY');
same(convertedTotal(s1),'5018604','S1_LINE_ROUND');
same(roundHalfAway(12002n*25150n,100n).toString(),'3018503','GROUP_ROUND');
same(convertedTotal(s1,{date:'2026-12-01'}),'5012602','OTHER_DATE_NOT_SAME_CONTEXT');
same(s1.filter(r=>r.currency==='USD').map(r=>convert(r).value.toString()),
 ['3104768','-86768','252','252'],'USD_LINE_ROUND');
same(roundHalfAway(-503n,2n).toString(),'-252','NEGATIVE_HALF');
rejects(()=>convert(s1[3],{date:'2026-12-02'}),'MISSING_RATE');
rejects(()=>convert(s1[3],{client:'200'}),'WRONG_CLIENT');
rejects(()=>convert(s1[3],{type:'OTHER'}),'WRONG_TYPE');
rejects(()=>convert(rows[10]),'NULL_AMOUNT_NOT_ZERO');
const duplicate=clone(s1); duplicate.push(clone(duplicate[0]));
rejects(()=>validate(duplicate),'DUPLICATE_DETECTED');
const badUnit=clone(s1); badUnit[3].unit='EA';
rejects(()=>validate(badUnit),'INCOMPATIBLE_UNIT');
const badKey=clone(s1); badKey[0].document=null;
rejects(()=>validate(badKey),'NULL_KEY');
const tiny=clone(s1[3]); tiny.qtyMilli=2500001;
rejects(()=>baseQuantity(tiny),'PRECISION_NOT_SILENTLY_ROUNDED');
const lostZero=s1.filter(r=>r.id!=='R03');
same(money(lostZero),money(s1),'ZERO_LOSS_INVISIBLE_MONEY');
same(baseTotals(lostZero),baseTotals(s1),'ZERO_LOSS_INVISIBLE_QUANTITY');
same(readback(s1,lostZero),{missing:1,extra:0,changed:0},'ZERO_LOSS_KEY');
const compensation=clone(s1); compensation[0].amountMinor+=100;
compensation[1].amountMinor-=100;
same(money(compensation),money(s1),'COMPENSATING_TOTALS');
same(readback(s1,compensation),{missing:0,extra:0,changed:2},'PAYLOAD_COMPARE');
const wrongCurrency=clone(s1); wrongCurrency[3].currency='VND';
assert(JSON.stringify(money(wrongCurrency))!==JSON.stringify(money(s1)),'BINDING_TOTALS');
same(readback(s1,wrongCurrency),{missing:0,extra:0,changed:1},'BINDING_PAYLOAD');
const zeroDen=clone(s1.filter(r=>['R01','R02'].includes(r.id)));
zeroDen[0].qtyMilli=2000;
same(prices(zeroDen)['VND/MAT_E/EA'].price,null,'ZERO_DENOMINATOR');
const before=JSON.stringify(s1);
const display=Number(money(s1).VND)/1000000;
same(display,2.0001,'DISPLAY_MILLION_ONLY');
same(JSON.stringify(s1),before,'DISPLAY_NOT_MUTATION');
same(readback(s1,clone(s1).reverse()),{missing:0,extra:0,changed:0},'ORDER_IRRELEVANT');
console.log('S0 money11 quantity10 pair9; USD12002/VND1850100 minor');
console.log('S1 pair12; USD12002/VND2000100 minor; EA17/KG4');
console.log('S1 converted line5018604 VND; group5018603 VND');
console.log('ALL_SYNTHETIC_SEMANTIC_ASSERTIONS_PASSED');
```

### 6.1 Đọc kết quả mà không vượt quá điều đã kiểm

Oracle cố ý không gọi database; tên cổng và rate lookup là thiết kế lab. PASS nghĩa là các invariant của fixture đã được tính và các ca âm đã bị phát hiện. Nó chưa chứng minh SAP runtime hỗ trợ chính xác biểu thức nào, đã bind Unit Column đúng trên object thật, hay story có đúng filter/quyền.

Một phép thử âm chỉ có giá trị khi thật sự làm cổng thất bại. Code không chỉ in thông báo “phải lỗi”; nó assert lỗi khi thiếu rate/client/type và khi dữ liệu không biểu diễn được ở precision đích. Tuy vậy `rejects` trong đoạn minh họa chỉ kiểm có lỗi, không phải hệ thống mã lỗi sản phẩm; khi đưa vào test thật cần match loại lỗi mong đợi để không tính lỗi hạ tầng như PASS nghiệp vụ.

Expected dùng hằng số nhập độc lập; phép đọc lại so đủ key và payload. Không so thứ tự vật lý của mảng vì đó không phải một phần hợp đồng. Nhưng không được lấy DISTINCT payload trước so sánh, vì R08/R09 là hai khóa khác nhau cần bảo toàn.

### 6.2 Những phần chưa được oracle mô hình hóa

- Decimal engine HANA, kiểu precision thực tế, overflow và cách client làm tròn/format.
- Quy tắc lưu nội bộ hoặc external format của từng nguồn SAP, TCURX, shift/scale và các cấu hình tỷ giá thật.
- Currency conversion phức tạp: tỷ giá gián tiếp, triangulation, nhân/chia factor và ngày hiệu lực nhiều dòng.
- Đổi đơn vị có offset, unit tùy product, định mức bao gói hoặc phép đổi không biểu diễn được trong độ phân giải lab.
- Exception aggregation của một analytic model thật, ngữ cảnh query, filter và audience.
- Sự đầy đủ của trích xuất và độ mới của snapshot ngoài các hằng số đã cung cấp.

Vì vậy không cài nguyên hàm conversion BigInt này lên SAP hay dùng nó làm phương án thay cơ chế chuẩn. Mục đích là tạo expected nhỏ, rõ, có thể kiểm bằng tay trước khi chấp nhận một triển khai.

## 7. Từ bản thiết kế đến hồ sơ kiểm chứng

### 7.1 Chốt cổng trước khi sửa object thật

Trong môi trường được cấp quyền, người phụ trách cần giữ liên kết giữa hợp đồng đã duyệt và đúng version object. Trình tự đề xuất là:

1. Xác nhận fact đang có đúng grain và nguồn đã được đối chiếu; không sửa semantic để che lỗi dòng.
2. Ghi inventory cột: giá trị raw, đơn vị kỹ thuật, giá trị nghiệp vụ, cột code và vai trò.
3. Chốt measure/attribute, aggregate và binding từng measure; kiểm lớp nguồn với lớp analytic model, không suy một lớp đúng thì mọi lớp đúng.
4. Lập expected tại detail và ít nhất hai mức drill, bao gồm mất chiều currency/unit, nhóm có trả lại và zero denominator.
5. Nếu cần conversion, bổ sung reference data/version, tham số, làm tròn, error handling và nơi kiểm converted population.
6. Nhờ người có quyền thực hiện thay đổi trong sandbox phù hợp; bài này không thực hiện bước đó.
7. Đọc lại definition có hiệu lực và output; so đủ key/payload/nhóm và trạng thái chất lượng.
8. Kiểm riêng đường consumer cùng audience, filters và variables. Không mượn quyền cao hơn để làm số liệu khớp.
9. Lưu biên bản có phạm vi, giới hạn, owner và điều kiện kiểm lại; không công bố toàn bộ khi chỉ một tập con đạt.

Trong bài chỉ làm các bước thiết kế, tính expected và so fixture. Các mã run, version tenant và bằng chứng runtime chưa có phải ghi NOT_EXECUTED/UNKNOWN, không tự điền ID mẫu như một quan sát thật.

### 7.2 S0 sang S1: sửa có căn cứ, không sửa cho khớp tổng

S1 dùng mã `SYN_SEM06_S1` và ba xác nhận tổng hợp:

- R10: quantity xác nhận là 2 EA, nên qtyMilli=2000.
- R11: amount xác nhận là 150000 VND, không đổi quantity 3 EA.
- R12: unit xác nhận là EA, không đổi amount 100 VND hay quantity 2.

Không chọn ba giá trị vì muốn đạt một target tổng. Đây là dữ kiện giả định của bài để người học có thể kiểm tra một lần nghiệm thu lại. Trong công việc thật phải có nguồn/chủ sở hữu xác nhận; chưa có thì giữ HOLD, không suy unit từ product hoặc amount từ đơn giá trung bình.

S1 vẫn có 12 dòng/12 khóa. Các cổng tiền, lượng và pair đều đủ 12. Expected:

| Chỉ tiêu S1 | Giá trị | Điều kiện hiểu đúng |
|---|---:|---|
| Tiền VND nguyên tệ | 2000100 VND | VND scale0, gồm R11 đã xác nhận |
| Tiền USD nguyên tệ | 120,02 USD | 12002 minor USD |
| MAT_E/EA chuẩn | 17 EA | Không cộng với KG |
| MAT_M/KG chuẩn | 4 KG | Chuẩn hóa đúng G/KG |
| VND/MAT_E pair | 1200100 VND / 15 EA | Đơn giá 80006,666… VND/EA |
| USD/MAT_E pair | 0,02 USD / 2 EA | 0,01 USD/EA |
| VND/MAT_M pair | 800000 VND / 2 KG | 400000 VND/KG |
| USD/MAT_M pair | 120 USD / 2 KG | 60 USD/KG |
| Quy đổi từng dòng về VND | 5018604 VND | Date30/11, M_LAB, line half-away |
| Quy đổi sau tổng USD | 5018603 VND | Một hợp đồng khác, không thay expected trên |

Tại reference date 01/12, tổng line-rounded thành 5012602 VND. Không kết luận conversion lỗi chỉ vì khác kết quả 30/11; trước hết so manifest tham số. Nhưng nếu yêu cầu 30/11 mà actual dùng 01/12 thì đó là sai hợp đồng, không phải lựa chọn tương đương.

## 8. Sản phẩm mẫu: hồ sơ ngữ nghĩa LAB_SEM06 từ S0 đến S1

Chuỗi đầu-cuối là: nhận S0 và hợp đồng nguồn → lập từ điển binding → tính ba population và giữ HOLD đầy đủ → nhận ba xác nhận giả định để tạo manifest S1 → đối chiếu đủ khóa/payload và các nhóm → tính conversion theo đúng tham số → lưu hai kết luận riêng và bàn giao phần runtime chưa kiểm. Sản phẩm không chỉ là một ô tổng mà là bộ mapping, expected và phiếu quyết định có thể tái lập.

Một gói bàn giao của lab gồm từ điển mapping, bảng S0/S1, các tổng theo nhóm, bằng chứng oracle và phiếu sau. Giữ phiếu S0 riêng: S1 PASS trong bộ nhớ không đổi S0 thành dữ liệu đầy đủ.

```text
Artifact: LAB_SEM06 / SYNTHETIC / IN_MEMORY
Scope: LAB_S4; client100; ledger0L; VN10; fiscalYear2026; month11
Grain: system+client+ledger+company+year+document+item
Snapshot S0: SYN_SEM06_S0; 12 rows/12 keys
  Money eligible11; quantity eligible10; paired9
  Missing: R11 amount; R10 quantity; R12 unit
  Known money: VND1850100; USD12002 minor
  Decision: HOLD for full money, quantity and paired product
Snapshot S1: SYN_SEM06_S1; 12 rows/12 keys
  Corrections: R10 qtyMilli2000; R11 amountMinor150000; R12 unitEA
  Money/quantity/paired: 12/12/12
  Money: VND2000100; USD12002 minor
  Base quantity: MAT_E17EA; MAT_M4KG
  Conversion: targetVND; date2026-11-30; M_LAB; SYN_RATE_M1
  Rounding: LINE_HALF_AWAY_VND0
  Expected converted total: VND5018604
  Decision: PASS fixture S1 under this exact contract
SAP runtime / conversion objects / analytic consumer: NOT_EXECUTED
Downstream real publication: HOLD until authorized evidence exists
```

Vì sao chọn thiết kế này?

- Tách cổng theo measure để không đưa amount thiếu thành zero hay quantity thiếu thành một mẫu số giả.
- Giữ amount nguyên tệ và lượng nguồn bên cạnh kết quả chuẩn để giải thích scale, dấu và từng phần conversion.
- Giữ product/currency/unit trong nhóm để không dùng một tổng vô nghĩa che tính không cộng được.
- Tính tỷ số từ hai aggregate trên cùng population để tránh trung bình giá dòng và tránh mismatch tử/mẫu.
- Lưu tham số và rounding policy như một phần hợp đồng để chênh lệch một đơn vị có lời giải, không thành tolerance tùy ý.

Nhánh ngoại lệ: thiếu bất kỳ xác nhận R10/R11/R12 thì không tạo S1 đủ điều kiện; thiếu rate thì cổng converted riêng HOLD dù tiền nguyên tệ đã đạt. Nếu metadata đúng nhưng chỉ có preview top-N, chưa thể chứng nhận đủ population. Nếu readback truy cập ít dòng hơn do audience khác, đối chiếu context trước, không bỏ bảo vệ truy cập.

Các tiêu chí sau khép kín gói bàn giao; mỗi hàng là một ca độc lập trên fixture, không phải yêu cầu chạy hay sửa tenant.

| Given — Dữ kiện | When — Phép kiểm trong bộ nhớ | Then — Kết luận đúng phạm vi |
|---|---|---|
| S0 đủ 12 khóa, có ba giá trị thiếu như mục 2 | Kiểm population từng measure và raw–value/binding theo blueprint | Money 11 / quantity 10 / pair 9; giữ HOLD đầy đủ, báo riêng R10/R11/R12; không đổi NULL thành 0 |
| Ba xác nhận giả định của S1, không thay các dòng khác | So đủ 12 key/payload với expected độc lập rồi tính nhóm currency/product/unit | Money/quantity/pair 12; VND 2000100 / USD 12002 minor, EA 17 / KG 4; PASS riêng dữ liệu fixture S1 |
| S1, SYN_RATE_M1, date 30/11, M_LAB và LINE_HALF_AWAY_VND0 | Đổi từng dòng USD rồi cộng với VND nguyên tệ | Tổng 5018604 VND; nếu dùng group-round 5018603 phải nhận là hợp đồng khác, không nới tolerance |
| Candidate độc lập chỉ xóa R03 hoặc chỉ sửa bù amount của R01/R02 | So khóa/payload, không chỉ tổng tiền và lượng | Thiếu 1 khóa ở ca Z hoặc sai 2 payload ở ca C; HOLD dù các tổng vẫn khớp |
| Pair VND/MAT_E có net quantity 0, hoặc bảng tồn có hai snapshot | Kiểm miền của phép chia và chiều thời gian trước tổng hợp | Giá UNDEFINED/HOLD theo lab; tồn cuối ngày 30 là 190 EA, không dùng SUM 370 hoặc MAX 200 |
| Oracle S1 đạt nhưng chỉ có ảnh preview 5,02 triệu | Đọc phạm vi bằng chứng thực có, không tự tạo run/version/audience | PASS fixture; SAP runtime/consumer chưa kiểm, downstream HOLD và nêu owner/bằng chứng cần bổ sung |

## Lỗi thường gặp và cách sửa

| Biểu hiện | Vì sao nguy hiểm | Phép kiểm và hướng sửa |
|---|---|---|
| Mọi cột số đều trở thành SUM measure | Cộng năm, số chứng từ hoặc mã định danh | Đối chiếu vai trò với grain/câu hỏi; giữ mã là attribute |
| Gắn USD lên amountMinor chưa chia scale | R04 thành 12345 USD thay 123,45 | So cặp raw–value thực bằng hàng có phần lẻ |
| Gắn currency công ty cho amount chứng từ | Nhãn VND che dòng USD | Kiểm binding theo từng vai trò và trường nguồn |
| Đổi toàn bộ currency thành VND, giữ value | Không thực hiện conversion | Giữ nguồn, tạo measure đích riêng và so rate manifest |
| Cộng G và KG trực tiếp | Sai lượng dù hai unit cùng là khối lượng | Tách source unit; quy đổi theo rule và precision đã duyệt |
| Cộng EA và KG sau chuẩn hóa | Quy đổi vật lý không tạo cùng bản chất | Giữ product/loại lượng; không sinh grand total vô đơn vị |
| Chia tổng tiền đủ điều kiện cho tổng lượng tập khác | Giá có vẻ hợp lý nhưng population lệch | So danh sách key tham gia tử/mẫu, dùng pair gate |
| AVG giá dòng hoặc SUM giá đơn vị | Credit, zero và trọng số làm sai kết quả | Tính lại ratio of sums trong nhóm phù hợp |
| SUM snapshot tồn qua nhiều ngày | Đếm cùng trạng thái nhiều lần | Chốt date grain và exception rule; kiểm từng store |
| NULL thành zero hoặc rate thiếu bị SUM bỏ qua | Một tổng xanh nhưng dữ liệu chưa đủ | Báo reject count/keys, giữ source và status conversion |
| Chênh 1 VND được “sửa” bằng tolerance | Có thể là khác rounding grain | So line-vs-group rule, không đổi expected để khớp |
| Count/tổng khớp nên bỏ đối chiếu payload | Hai amount sai bù nhau hoặc mất dòng 0 | So khóa/payload hai chiều và ca zero độc lập |

Để điều tra, đi từ dữ liệu thô → giá trị đã chuẩn scale → metadata binding → aggregate → conversion/format → consumer context. Không đổi tất cả lớp cùng lúc; khi đó dù số liệu khớp cũng không biết điều gì đã sửa lỗi.

## Bài thực hành

Chỉ dùng dữ liệu tổng hợp trong bài. Các ca độc lập; không cộng dồn thay đổi của bài trước vào bài sau. Có thể tính trên giấy hoặc chạy oracle trong bộ nhớ. Không phát lệnh vào SAP hoặc lấy dữ liệu thật để hoàn thành bài.

### Bài 1. Lập phiếu ngữ nghĩa và cổng S0

**Đầu vào:** Bảng S0, scale VND0/USD2, qtyMilli và cổng ở mục 2.3.

**Đầu ra:** Phân loại YEAR, DOCUMENT, amountMinor, AMOUNT_DOCUMENT, currency, quantity và SOURCE_LINE. Nêu binding cho hai measure value nghiệp vụ. Lập ba population tiền/lượng/pair, số dòng và nhãn ngoại lệ; tính tổng tiền đã biết riêng currency. Viết kết luận không gọi tổng tập con là tổng đầy đủ.

### Bài 2. Chỉ tiền khớp vẫn chưa đủ

**Đầu vào:** S1 đúng. Ca Z chỉ xóa R03. Ca C chỉ tăng R01 amountMinor 100 và giảm R02 amountMinor 100. Giữ các cột khác nguyên vẹn.

**Đầu ra:** Count, tổng VND/USD, tổng lượng chuẩn và missing/extra/changed cho từng ca. Chỉ rõ cổng bắt lỗi dù tổng không đổi. Không dùng DISTINCT trước so sánh.

### Bài 3. Tính đơn giá và kiểm mẫu số

**Đầu vào:** Pair S0 của nhóm VND/MAT_E/EA. Sau đó xét ca Q độc lập: chỉ thay quantity R01 từ 10 EA thành 2 EA, R02 vẫn -2 EA.

**Đầu ra:** Tính giá dòng R01/R02, tỷ số tổng, trung bình giá dòng; giải thích R03 0/0. Với Q, kết luận có được đưa 0 vào price để bảng có tổng hay không. Phân biệt đơn vị của amount, quantity và price.

### Bài 4. Conversion không phải đổi nhãn

**Đầu vào:** S1 và SYN_RATE_M1; target VND, reference date 30/11, M_LAB. Chính sách line half-away VND0. Một báo cáo khác đưa 5018603, báo cáo thứ ba đưa 5012602; một dòng thiếu rate bị thay0.

**Đầu ra:** Tính bốn kết quả USD từng dòng và tổng quy đổi chung. Nêu nguồn có thể của hai số khác, bằng chứng cần đọc trước khi kết luận lỗi. Giải thích vì sao thay rate thiếu bằng 0 không phải phương án nghiệm thu hợp lệ.

### Bài 5. Lượng nguồn, lượng chuẩn và tồn cuối kỳ

**Đầu vào:** S0 cho quantity; bảng tồn kho mục 4.4 là tập riêng. Một candidate gắn KG cho toàn qtyMilli và một candidate khác lấy MAX(quantity) từng store làm tồn cuối kỳ.

**Đầu ra:** Lập tổng source unit, lượng chuẩn EA/KG và danh sách chưa rõ. Tính tồn ngày29/ngày30, tổng sai qua ngày và tổng MAX sai. Nêu hai lý do không có một phép SUM duy nhất giải quyết cả lượng phát sinh lẫn snapshot tồn.

### Bài 6. Viết biên bản có giới hạn

**Đầu vào:** S1/oracle đều khớp; chưa có definition runtime, conversion reference thực tế, query consumer hoặc audience manifest. Có ảnh chụp một bảng preview hiển thị “5,02 triệu VND”.

**Đầu ra:** Một phiếu ngắn ghi đúng những gì đạt, chưa đạt và owner/bằng chứng cần bổ sung. Nêu lý do ảnh 5,02 triệu không chứng minh chính xác 5018604, không chứng minh line rounding, không chứng minh đủ 12 khóa và không cho phép công bố thật.

<details>
<summary>Đáp án gợi ý cho sáu bài thực hành</summary>

**Bài 1.** YEAR/DOCUMENT là attribute; amountMinor là giá trị audit theo minor, chưa gắn trực tiếp như tiền theo đơn vị thực. AMOUNT_DOCUMENT là Amount with Currency → CURRENCY_DOCUMENT; QUANTITY_SOURCE là Quantity with Unit → UNIT_SOURCE, value=qtyMilli/1000. SOURCE_LINE=1 dùng đếm ở grain chi tiết, không là số document distinct. Money có 11 dòng, loại R11; quantity có 10 dòng, loại R10/R12; pair có 9 dòng, loại R10/R11/R12. Tiền đã biết VND=1850100 và USD=12002 minor. Cả ba yêu cầu đủ 12 dòng còn HOLD; không tự thay NULL hoặc đơn vị.

**Bài 2.** Z: 11 dòng, missing=1 tại R03, extra=0, changed=0; tiền S1 vẫn VND=2000100 và USD=12002 minor, lượng EA=17 và KG=4 không đổi. C: 12 dòng, missing=0, extra=0, changed=2 ở R01/R02; các tổng tiền/lượng cũng không đổi. Cả hai HOLD do khóa hoặc payload. Count không bắt C; tổng không bắt cả Z lẫn C.

**Bài 3.** Giá R01=120000 VND/EA, R02=(-200000)/(-2)=100000 VND/EA. Trung bình không trọng số là 110000, tỷ số tổng là 125000. R03 giữ trong chi tiết nhưng 0/0 không xác định. Ca Q có net quantity=0 và amount=1000000; price=null/UNDEFINED theo lab, không ép 0 hoặc chia 1. Một “giá” cần cả currency và denominator unit; gán Currency Code chưa diễn tả đầy đủ phần /EA.

**Bài 4.** R04=3104768, R05=-86768, R08=252, R09=252 VND; phần USD sau quy đổi là 3018504, cộng VND nguyên tệ 2000100 thành 5018604. Số 5018603 tương ứng group-round sau tổng USD; 5012602 tương ứng date 01/12 của fixture. Cần kiểm toàn manifest date/type/rate/rounding grain và readback từng dòng, không đoán nguyên nhân chỉ từ tổng. Rate thiếu không có giá trị số hợp lệ; giữ HOLD converted, không biến thành 0 hoặc đổi nhãn VND cho giá trị USD.

**Bài 5.** S0 nguồn có EA=13, G=2750, KG=1,250; chuẩn có MAT_E=13 EA và MAT_M=4 KG; R10 thiếu quantity, R12 thiếu unit. Dán KG lên qtyMilli vừa sai scale vừa sai bản chất; chuyển G/KG cần phép đổi và độ chính xác, không đổi code. Tồn ngày 29=180, ngày 30=190; SUM mọi snapshot=370 sai cho tồn cuối kỳ. SUM MAX theo store=120+80=200, không phải 190. Dòng phát sinh cộng theo kỳ khác với trạng thái theo ngày; unit đồng nhất cũng chưa đủ quyết định tổng hợp theo thời gian.

**Bài 6.** Phiếu ghi PASS fixture S1, 12 key, tiền/quantity/pair đủ 12, tổng và tham số đúng theo lab; SAP runtime/definition/consumer/reference thật NOT_EXECUTED hoặc UNKNOWN, downstream HOLD. Cần người có quyền cung cấp definition/version có hiệu lực, reference/variables, readback đủ scope và consumer cùng audience. Format 5,02 triệu chỉ làm tròn hiển thị; nhiều giá trị, nhiều tập dòng và hai hợp đồng line/group có thể cùng hiển thị như vậy. Không được tự deploy hoặc mở quyền để biến phiếu thành PASS tenant.

</details>

## Câu hỏi tự kiểm tra

Tự trả lời bảy câu trước khi mở phần gợi ý; các câu tập trung vào lý do thiết kế, không thay bộ bài thực hành tính toán.

1. Vì sao một thuộc tính số như YEAR không tự trở thành measure, trong khi SOURCE_LINE=1 có thể dùng đếm ở grain đã chốt?
2. Khi đổi QUANTITY_SOURCE sang QUANTITY_BASE theo KG, vì sao không thể giữ binding với UNIT_SOURCE nếu nguồn gồm cả G và KG?
3. R12 được tính trong tổng tiền S0 nhưng không thuộc quantity/pair. Điều đó có mâu thuẫn không, và điều kiện nào mới cho phép gọi một tổng là đầy đủ?
4. Đơn giá và số dư cuối kỳ cùng là số decimal. Vì sao không thể xử lý cả hai bằng SUM mặc định hoặc thay SUM bằng MAX?
5. Hai tổng conversion khác nhau đúng 1 VND có đủ để kết luận lỗi dữ liệu không? Vì sao display giống nhau cũng không chứng minh hai phép tính tương đương?
6. Nếu một consumer trả ít dòng hơn preview, vì sao không nên vội sửa semantic hoặc mượn quyền cao hơn để làm hai phía khớp?
7. Oracle đã chặn rate thiếu và key trùng. Nó còn chưa chứng minh điều gì về engine, reference data và hành vi thực của SAP?

<details>
<summary>Đáp án gợi ý cho bảy câu hỏi tự kiểm tra</summary>

**Câu 1.** Vai trò phụ thuộc câu hỏi và phép tổng hợp có nghĩa, không chỉ data type. YEAR phân loại thời gian; SUM năm không đo lượng kinh tế. SOURCE_LINE có hợp đồng một đơn vị cho mỗi dòng nên tổng có nghĩa ở đúng grain, nhưng không bằng số document distinct nếu một chứng từ có nhiều item hoặc cùng dòng bị nhân.

**Câu 2.** Giá trị mới đã đổi cơ sở đo. Giữ G ở code trong khi value đã là KG tạo cặp value–unit sai, có thể dẫn đến đổi thêm lần nữa khi consumer xử lý. Phải tạo UNIT_BASE và bind riêng, giữ nguyên value/code nguồn để đối chiếu.

**Câu 3.** Không mâu thuẫn vì từng measure có population điều kiện riêng: R12 có amount/currency đã biết nhưng thiếu unit cho lượng. Tổng tiền tập đã biết vẫn không đầy đủ do R11 thiếu amount. Muốn gọi tổng đầy đủ phải chứng minh tất cả dòng trong manifest cần cho chỉ tiêu đó đã đạt, không lấy count của chỉ tiêu khác thay bằng chứng.

**Câu 4.** Đơn giá phải lấy tiền và lượng trên cùng tập pair, trong nhóm đơn vị/currency phù hợp, rồi chia khi mẫu số hợp lệ. Số dư là trạng thái tại mốc, cần chọn ngày và rule theo store trước tổng. MAX chọn số lớn nhất chứ không chọn mốc cuối; kiểu decimal và nhãn đơn vị không quyết định được thứ tự này.

**Câu 5.** Chưa đủ. Trước hết so date/type/reference và grain/quy tắc làm tròn; trong fixture line-round và group-round đã có hai expected khác nhau. Hai giá trị có thể hiển thị cùng 5,02 triệu vì format bỏ độ chính xác, nên phải so raw, tham số và population. Nếu actual dùng sai hợp đồng đã chốt thì vẫn là lỗi, không lấy độ nhỏ của chênh lệch làm lý do bỏ qua.

**Câu 6.** Hai phía có thể khác audience, filter, variable, snapshot hoặc phiên bản runtime. Cần gắn đúng context và bằng chứng được phép trước khi so, không biến hạn chế truy cập thành dữ liệu thiếu hoặc vô hiệu hóa bảo vệ. Nếu chưa chứng minh cùng phạm vi, ghi UNKNOWN/HOLD cho đối chiếu consumer, giữ kết quả fixture riêng.

**Câu 7.** Oracle chỉ tính miền nhỏ đã khai báo trong bộ nhớ và kiểm có lỗi ở các ca âm. Nó chưa kiểm cú pháp/precision/overflow của HANA, binding có hiệu lực, bảng/reference conversion thật, error type cụ thể, exception aggregation hoặc filter/quyền của consumer. PASS không phải bằng chứng đã chạy SAP hay được phép phát hành.

</details>

## Checklist nghiệm thu

- [ ] Hợp đồng chỉ tiêu, manifest/cut và grain bảy khóa đã rõ; mã chuỗi và số 0 đầu được giữ nguyên.
- [ ] Mỗi cột có vai trò measure/attribute phù hợp, không cộng YEAR/DOCUMENT hoặc nhầm SOURCE_LINE với document distinct.
- [ ] Giá trị raw và giá trị nghiệp vụ có đơn vị kỹ thuật/scale rõ; USD 12345 minor đọc đúng 123,45 USD, qtyMilli không gắn thẳng như lượng thực.
- [ ] Mỗi Amount with Currency và Quantity with Unit bind đúng cột code cùng vai trò; QUANTITY_BASE không tái dùng UNIT_SOURCE sai nghĩa.
- [ ] Money 11 / quantity 10 / pair 9 của S0 có khóa ngoại lệ riêng; NULL không bị đổi thành 0 và tổng tập con không được gọi là đầy đủ.
- [ ] R03 bằng 0 cùng R08/R09 hợp lệ đều được giữ; so đủ khóa/payload hai chiều, có ca mất dòng 0 và sửa tiền bù tổng.
- [ ] Tổng tiền tách currency; lượng tách product/unit và quy đổi G/KG theo precision được duyệt, không cộng EA với KG.
- [ ] Đơn giá dùng hai tổng trên cùng pair population; zero/net-negative denominator giữ UNDEFINED/HOLD theo hợp đồng, không SUM hoặc AVG giá dòng.
- [ ] Snapshot tồn giữ ngày/store và rule cuối kỳ; expected 180/190 được tách khỏi SUM 370 và MAX 200.
- [ ] Conversion có source/target/date/type/reference/rounding/error policy; line 5018604 và group 5018603 của S1 không bị coi cùng hợp đồng.
- [ ] Ba sửa lỗi S1 có xác nhận giả định và manifest riêng; đủ 12 khóa, VND 2000100 / USD 12002 minor, EA 17 / KG 4, giữ nguyên HOLD của S0.
- [ ] Phiếu phân biệt PASS fixture với SAP runtime/definition/consumer chưa kiểm; chỉ dùng bằng chứng đúng audience, không mở quyền, chạy/deploy hoặc bịa ID thật.

## 9. Tóm tắt điều cần giữ khi chuyển sang mô hình thật

Một measure có thể được đọc theo cấu trúc: **đo cái gì, trên mỗi dòng nào, giá trị lưu bằng đơn vị kỹ thuật nào, gắn với currency/unit nào, được tổng hợp theo các chiều nào, theo tham số và audience nào**. Thiếu một phần thì con số đẹp trên màn hình chưa đủ nghĩa.

Trước khi bàn giao, tự kiểm: có giữ đủ khóa và dòng 0 không; có tách số tiền nguyên tệ, lượng nguồn và kết quả quy đổi không; tử/mẫu có cùng population không; rounding và NULL có hợp đồng không; các tổng đã được kiểm độc lập ngoài màn hình chưa. Nếu chưa có bằng chứng thì ghi đúng phần chưa biết thay vì tạo một số mặc định.

Kết quả bài là thiết kế và kiểm chứng dữ liệu tổng hợp. Mục tiêu không phải tuyên bố đã tạo model mà là giúp người học nhận ra một binding hay aggregation sai bằng một phản ví dụ nhỏ, giải thích được sai lệch từ chứng từ đến chỉ tiêu và biết giữ cổng khi chưa đủ bằng chứng.

## Tài liệu tham khảo

Các tài liệu SAP chính thức sau được mở và đối chiếu ngày **17/12/2026**. Tên menu và khả năng hỗ trợ cần kiểm lại theo release, loại space, editor và consumer thực tế. Fixture, code, rate M_LAB, precision, chính sách rounding, nhãn cổng và biên bản là thiết kế học tập, không phải SLA, cấu hình kế toán hay dữ liệu chuẩn SAP.

1. [Specify Measures to Analyze](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-measures-to-analyze-33f7f29.md): measure trong Fact, thuộc tính kỹ thuật/ngữ nghĩa và default aggregation.
2. [Specify Semantic Types for Measures and Attributes](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-semantic-types-for-measures-and-attributes-f7272c0.md): Amount with Currency, Quantity with Unit và cột code tương ứng.
3. [Specify Attributes as Keys, Units, and Other Characteristics](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/specify-attributes-as-keys-units-and-other-characteristics-cedc59c.md): thuộc tính định danh, key, currency/unit và text.
4. [Creating an Analytic Model](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/creating-an-analytic-model-e5fbe9e.md): lớp phân tích, preview và sự khác biệt design/runtime.
5. [Create a Calculated Measure](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-calculated-measure-cf6bd08.md): expression, exception aggregation và format.
6. [Aggregation and Exception Aggregation](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/aggregation-and-exception-aggregation-88ca394.md): thứ tự tính và tổng hợp theo chiều ngoại lệ.
7. [Create a Conversion Measure for Units](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/create-a-conversion-measure-for-units-965ce56.md): điều kiện unit conversion, target unit và xử lý lỗi.
8. [Use Variables for Conversion](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/use-variables-for-conversion-0379a7c.md): target currency, reference date, rate type hoặc target unit qua variables.
9. [Enabling Unit Conversion with T006* Tables and Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Modeling-Data-in-the-Data-Builder/enabling-unit-conversion-with-t006-tables-and-views-15e095d.md): chuẩn bị object hỗ trợ theo space, khác việc chỉ gắn semantic code.
