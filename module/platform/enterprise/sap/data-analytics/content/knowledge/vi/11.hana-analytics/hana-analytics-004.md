# Kiểm tra phép ghép gây tăng dòng trên chứng từ mẫu

> **Trọng tâm bài học:** Chứng minh phép ghép làm giàu giữ nguyên từng khóa dòng chứng từ và số tiền, thay vì chỉ so tổng cuối cùng. **Nguyên tắc cốt lõi:** Kiểm tra số lần khớp, tập khóa hai chiều và tiền theo từng khóa trước khi tổng hợp; cardinality là mô tả phải đúng với dữ liệu, không phải cách khử dòng bị nhân.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết rõ một dòng nguồn đại diện cho đối tượng nghiệp vụ nào và xác định đầy đủ khóa truy vết của dòng đó.
2. Đo số dòng, số khóa nguồn, số bản ghi khớp và số tiền trước/sau từng phép ghép trên cùng tập chứng từ.
3. Tách lỗi thiếu điều kiện ghép, dữ liệu chiều không duy nhất, mất dòng và quan hệ một-nhiều hợp lệ.
4. Sửa ở đúng cấp chi tiết, thay vì dùng `DISTINCT`, chia tổng theo hệ số hoặc khai cardinality không đúng dữ liệu.
5. Lập bằng chứng nghiệm thu gồm ca bình thường, không khớp, khớp nhiều lần, số tiền bằng nhau và số tiền âm/không.

Một báo cáo có thể dùng đúng công thức `SUM`, đọc đúng cột số tiền và vẫn trả sai kết quả: phép ghép đã nhân bản dòng chứng từ trước khi phép cộng diễn ra. Lỗi này đặc biệt dễ bị bỏ qua khi người dùng chỉ xem tổng, khi báo cáo chỉ đếm khóa phân biệt, hoặc khi số âm và số dương nhân thêm bù trừ nhau.

Trong chương **HANA cho phân tích** của **SAP Data Analytics**, bài này tập trung vào việc chứng minh một phép ghép có giữ đúng cấp chi tiết và số tiền của chứng từ hay không. Kết quả cần đạt là bộ bằng chứng từ chứng từ nguồn đến dòng sau ghép, không phải một lựa chọn cardinality làm truy vấn chạy nhanh hơn nhưng che mất lỗi. Cách kiểm tra áp dụng khi xây dựng lớp HANA cho sản phẩm dữ liệu được sử dụng tiếp trong SAP Datasphere, BW/4HANA hoặc SAP Analytics Cloud; mỗi lớp vẫn phải được kiểm tra theo phạm vi dữ liệu và quyền của chính nó.

> **Phạm vi thực hành:** Toàn bộ mã chứng từ, sản phẩm và số tiền dưới đây là dữ liệu tổng hợp để học. SQL chỉ dùng `WITH` và `SELECT`, không tạo bảng, cập nhật dữ liệu, kích hoạt view hay thay đổi quyền. Các kết quả số là kết quả tính từ fixture đã công bố, không phải log chạy trên một hệ thống SAP thật. Tên cột là hợp đồng của fixture, không phải khẳng định về khóa hoặc tên trường của một bảng SAP chuẩn.

## 1. Bối cảnh và điều kiện bắt đầu

Điều kiện bắt đầu là hiểu `SELECT`, `GROUP BY`, `LEFT OUTER JOIN` và số tiền có dấu. Khi chuyển sang dữ liệu thật, cần được cấp quyền đọc đúng nguồn phân tích đã được phê duyệt, có bộ lọc nhỏ theo chứng từ/kỳ và biết phiên bản SAP HANA đang dùng. Có quyền đọc cơ sở dữ liệu không đồng nghĩa được phép bỏ qua phân quyền ứng dụng, truy cập mọi bảng nghiệp vụ hoặc chọn bất kỳ đường trích xuất nào.

Bài dùng cú pháp nền tảng trong tài liệu SAP HANA Cloud SQL Reference. Với SAP HANA Platform on-premise, phải đối chiếu SQL Reference đúng SPS và công cụ mô hình hóa của hệ thống đó trước khi áp dụng. Không suy từ ví dụ này rằng mọi tùy chọn của calculation view, CDS và mô hình Datasphere có cùng cú pháp hoặc hành vi cấu hình.

## 2. Bắt đầu từ cấp chi tiết, không bắt đầu từ tổng

### 2.1. Hợp đồng của phép ghép làm giàu

Giả sử bảng fact có một dòng cho một dòng chứng từ. Ta muốn thêm tên sản phẩm tiếng Việt, nhưng không muốn tách hoặc phân bổ số tiền sang đối tượng khác. Khi đó, hợp đồng đầu ra là:

- Mỗi khóa dòng nguồn xuất hiện đúng một lần sau phép ghép.
- Số tiền có dấu và đơn vị tiền của từng khóa không đổi.
- Không có khóa đầu ra nằm ngoài tập khóa nguồn đã chọn.
- Nếu không có tên, dòng nguồn vẫn còn; trạng thái thiếu tên được thể hiện riêng.
- Việc khớp nhiều hơn một tên là ngoại lệ cần giải quyết, không phải hai dòng nghiệp vụ mới.

Khóa của fixture là bộ sáu thành phần:

```text
(SOURCE_SYSTEM, CLIENT_ID, COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID, ITEM_ID)
```

Đây là khóa **được quy định cho ví dụ**, không phải công thức khóa dùng chung cho mọi nguồn SAP. Nguồn thực tế có thể còn ledger, loại dòng, phiên bản hoặc thành phần khác. Hãy lấy khóa và ngữ nghĩa từ hợp đồng của CDS/view/đối tượng được phép sử dụng; không suy khóa chỉ từ tên cột quen thuộc.

Không thay khóa bằng cách nối chuỗi tùy tiện, ví dụ `DOCUMENT_ID || ITEM_ID`: độ dài, dấu phân cách, `NULL` và phạm vi công ty có thể tạo va chạm hoặc bỏ sót ngữ cảnh. Trong truy vấn kiểm tra, giữ nguyên từng thành phần và `GROUP BY` trên cả bộ khóa.

### 2.2. Cơ chế tăng dòng

Gọi `m(k)` là số bản ghi bên phải thỏa **toàn bộ** điều kiện `ON` đối với dòng nguồn có khóa `k`. Nếu khóa nguồn thực sự duy nhất:

| Loại ghép | Số dòng đầu ra do khóa `k` tạo ra |
|---|---:|
| Inner join | `m(k)` |
| Left outer join | `max(1, m(k))` |

Với phép làm giàu mong đợi nhiều-một, `m(k) = 0` là thiếu dữ liệu chiều, `m(k) = 1` là khớp đơn, còn `m(k) > 1` là fan-out. Left join chỉ bảo toàn việc có mặt của dòng trái khi không khớp; nó **không bảo đảm** giữ nguyên số dòng nếu bên phải khớp nhiều lần.

Đối với phép left join giữ nguyên số tiền `a(k)`, chênh lệch tổng là:

```text
SUM_k [ a(k) * (max(1, m(k)) - 1) ]
```

Đây là lập luận trên dữ liệu của bài, không phải một cơ chế tối ưu HANA. Công thức giải thích vì sao dòng có số tiền bằng không có thể bị nhân mà tổng vẫn không đổi, và vì sao hai dòng `+40`, `-40` cùng nhân đôi có thể che lẫn lỗi. Nó không được dùng làm công thức điều chỉnh báo cáo sau khi ghép.

### 2.3. Bốn phép đo không thay thế nhau

| Phép đo | Trả lời câu hỏi gì? | Không chứng minh được điều gì? |
|---|---|---|
| `COUNT(*)` | Có bao nhiêu dòng vật lý ở bước này? | Dòng nào bị nhân hoặc mất |
| Đếm nhóm theo đầy đủ khóa nguồn | Có bao nhiêu khóa nguồn còn hiện diện? | Mỗi khóa có đúng một lần không |
| Đếm bản ghi bên phải khớp theo từng khóa | Khóa nào khớp 0, 1 hoặc nhiều lần? | Tổng tiền đã đúng đơn vị và dấu chưa |
| `SUM`, tổng dương, tổng âm, tổng trị tuyệt đối | Số tiền biến đổi thế nào? | Mọi khóa đều còn và mọi thuộc tính đều đúng |

Trong HANA, `COUNT(*)` đếm cả dòng có giá trị `NULL`, còn `COUNT(cột)` chỉ đếm giá trị khác `NULL` của cột đó. Vì vậy, để đếm bản ghi bên phải thực sự khớp sau left join, phải đếm một khóa bên phải đã biết là không `NULL` trong dữ liệu gốc, hoặc tạo cờ khớp rõ ràng; không đếm một nhãn mô tả vốn có thể rỗng. [SAP HANA Cloud: COUNT Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate).

## 3. Hồ sơ chứng từ mẫu và mốc đối chiếu

### 3.1. Fact trước khi ghép

Mọi dòng trong bảng này có `SOURCE_SYSTEM = ERP_A`, `CLIENT_ID = 100`, `COMPANY_CODE = 1000`, `FISCAL_YEAR = 2026`, ngày hạch toán `2026-11-30`, đơn vị tiền `EUR`. Các thành phần chung vẫn thuộc khóa và bộ lọc; chúng không biến mất chỉ vì bảng trình bày rút gọn.

| Chứng từ | Dòng | Sản phẩm | Số tiền có dấu, EUR |
|---|---|---|---:|
| 900001 | 000010 | P01 | 100.00 |
| 900001 | 000020 | P02 | 50.00 |
| 900002 | 000010 | P01 | 100.00 |
| 900003 | 000010 | P03 | -40.00 |
| 900004 | 000010 | P04 | 40.00 |
| 900005 | 000010 | P99 | 0.00 |

Mốc nguồn phải được chốt **trước** khi đọc kết quả sau ghép:

- 6 dòng, 6 khóa dòng duy nhất, 5 chứng từ.
- Tổng có dấu: `250.00 EUR`.
- Tổng phần dương: `290.00 EUR`; tổng phần âm: `-40.00 EUR`.
- Tổng trị tuyệt đối: `330.00 EUR`.
- Hai dòng `100.00 EUR` là hai dòng hợp lệ khác khóa, không phải bản sao cần loại.
- Dòng `900005/000010` có tiền bằng không vẫn là một dòng cần đối chiếu.

Không diễn giải fixture này thành bút toán cân đối đầy đủ của một chứng từ kế toán. Nó là một tập dòng nguồn phân tích có số tiền đã mang dấu, dùng để kiểm tra phép ghép. Nếu nguồn thật cung cấp riêng số tiền và chỉ báo Nợ/Có, cần chốt quy tắc dấu trước khi so sánh, không suy từ dấu của ví dụ.

### 3.2. Bảng tên sản phẩm

Bên phải có cùng hệ thống nguồn `ERP_A`, client `100`:

| Sản phẩm | Ngôn ngữ | Tên |
|---|---|---|
| P01 | vi | Máy bơm |
| P01 | en | Pump |
| P02 | vi | Van |
| P02 | en | Valve |
| P03 | vi | Phụ kiện |
| P03 | en | Accessory |
| P04 | vi | Dịch vụ |
| P04 | en | Service |

Không có tên cho P99. Trong fixture, mã ngôn ngữ là `vi` và `en`; đây không phải cam kết về mã ngôn ngữ vật lý của một hệ thống SAP cụ thể. Khi dùng nguồn thật, cần ánh xạ đúng miền giá trị của trường ngôn ngữ hoặc tham số ngôn ngữ mà nguồn công bố.

Khóa tên mong đợi là `(SOURCE_SYSTEM, CLIENT_ID, PRODUCT_ID, LANGUAGE_CODE)`. Nếu chỉ ghép theo sản phẩm trong cùng hệ thống/client, mỗi dòng P01–P04 khớp hai tên. Kết quả không phải hai giao dịch, mà là một giao dịch được trình bày hai lần theo hai ngôn ngữ.

### 3.3. Sơ đồ kiểm tra

```mermaid
flowchart TD
    A["Chọn tập chứng từ và phạm vi quyền"] --> B["Chốt khóa dòng và mốc nguồn"]
    B --> C["Kiểm tra tính duy nhất của nguồn"]
    C --> D["Ghép thêm đúng một quan hệ"]
    D --> E["Đo số khớp theo từng khóa nguồn"]
    E --> F{"Có khóa khớp nhiều lần?"}
    F -- Có --> G["Truy vết dòng phải và sửa điều kiện hoặc cấp chi tiết"]
    F -- Không --> H["Kiểm tra khóa không khớp và khóa bị mất"]
    G --> D
    H --> I["Đối chiếu từng khóa, tiền tệ và tổng có dấu"]
    I --> J["Thử thêm hoặc bỏ thuộc tính chiều trên truy vấn"]
    J --> K["Ghi bằng chứng và quyết định nghiệm thu"]
```

Với chuỗi nhiều phép ghép, thực hiện lại từ bước D cho từng quan hệ. Không ghép đồng thời năm chiều rồi chỉ so tổng cuối, vì khi đó rất khó xác định cạnh nào tạo bản sao đầu tiên.

## 4. Thực hành chỉ đọc: tái hiện lỗi bằng một câu lệnh

Câu lệnh sau tự chứa fixture trong CTE và đọc từ `DUMMY`; không cần tạo đối tượng trong database. Thực hiện trong môi trường học được cho phép và đối chiếu cú pháp với phiên bản thực tế. Tất cả số tiền trong ví dụ có cùng EUR, kiểu `DECIMAL(15,2)` ở nguồn; không có chuyển đổi ngoại tệ hay hệ số đơn vị.

`j_bad` cố ý thiếu ngôn ngữ trong điều kiện ghép. `j_ok` thêm điều kiện ngôn ngữ vào `ON`, giữ lại dòng P99 không có tên. HANA mô tả join và điều kiện `ON` trong [SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html).

```sql
WITH f0 AS (
    SELECT '900001' AS "DOCUMENT_ID", '000010' AS "ITEM_ID",
           'P01' AS "PRODUCT_ID", CAST(100 AS DECIMAL(15,2)) AS "AMOUNT"
    FROM DUMMY
    UNION ALL SELECT '900001', '000020', 'P02', 50 FROM DUMMY
    UNION ALL SELECT '900002', '000010', 'P01', 100 FROM DUMMY
    UNION ALL SELECT '900003', '000010', 'P03', -40 FROM DUMMY
    UNION ALL SELECT '900004', '000010', 'P04', 40 FROM DUMMY
    UNION ALL SELECT '900005', '000010', 'P99', 0 FROM DUMMY
), f AS (
    SELECT 'ERP_A' AS "SOURCE_SYSTEM", '100' AS "CLIENT_ID",
           '1000' AS "COMPANY_CODE", '2026' AS "FISCAL_YEAR",
           f0."DOCUMENT_ID", f0."ITEM_ID", f0."PRODUCT_ID",
           TO_DATE('2026-11-30', 'YYYY-MM-DD') AS "POSTING_DATE",
           'EUR' AS "CURRENCY", f0."AMOUNT"
    FROM f0
), t0 AS (
    SELECT 'P01' AS "PRODUCT_ID", 'vi' AS "LANGUAGE_CODE",
           'Máy bơm' AS "PRODUCT_TEXT" FROM DUMMY
    UNION ALL SELECT 'P01', 'en', 'Pump' FROM DUMMY
    UNION ALL SELECT 'P02', 'vi', 'Van' FROM DUMMY
    UNION ALL SELECT 'P02', 'en', 'Valve' FROM DUMMY
    UNION ALL SELECT 'P03', 'vi', 'Phụ kiện' FROM DUMMY
    UNION ALL SELECT 'P03', 'en', 'Accessory' FROM DUMMY
    UNION ALL SELECT 'P04', 'vi', 'Dịch vụ' FROM DUMMY
    UNION ALL SELECT 'P04', 'en', 'Service' FROM DUMMY
), t AS (
    SELECT 'ERP_A' AS "SOURCE_SYSTEM", '100' AS "CLIENT_ID",
           t0."PRODUCT_ID", t0."LANGUAGE_CODE", t0."PRODUCT_TEXT"
    FROM t0
), j_bad AS (
    SELECT f.*, t."LANGUAGE_CODE" AS "TEXT_LANGUAGE",
           t."PRODUCT_TEXT",
           CASE WHEN t."PRODUCT_ID" IS NULL THEN 0 ELSE 1 END AS "MATCHED"
    FROM f
    LEFT OUTER JOIN t
      ON f."SOURCE_SYSTEM" = t."SOURCE_SYSTEM"
     AND f."CLIENT_ID" = t."CLIENT_ID"
     AND f."PRODUCT_ID" = t."PRODUCT_ID"
), j_ok AS (
    SELECT f.*, t."LANGUAGE_CODE" AS "TEXT_LANGUAGE",
           t."PRODUCT_TEXT",
           CASE WHEN t."PRODUCT_ID" IS NULL THEN 0 ELSE 1 END AS "MATCHED"
    FROM f
    LEFT OUTER JOIN t
      ON f."SOURCE_SYSTEM" = t."SOURCE_SYSTEM"
     AND f."CLIENT_ID" = t."CLIENT_ID"
     AND f."PRODUCT_ID" = t."PRODUCT_ID"
     AND t."LANGUAGE_CODE" = 'vi'
)
SELECT 'BASELINE' AS "STAGE", "CURRENCY", COUNT(*) AS "N_ROWS",
       CAST(NULL AS BIGINT) AS "N_NO_TEXT",
       SUM("AMOUNT") AS "NET_AMOUNT",
       SUM(CASE WHEN "AMOUNT" > 0 THEN "AMOUNT" ELSE 0 END) AS "POS_AMOUNT",
       SUM(CASE WHEN "AMOUNT" < 0 THEN "AMOUNT" ELSE 0 END) AS "NEG_AMOUNT",
       SUM(ABS("AMOUNT")) AS "ABS_AMOUNT"
FROM f
GROUP BY "CURRENCY"
UNION ALL
SELECT 'JOIN_BAD', "CURRENCY", COUNT(*),
       SUM(CASE WHEN "MATCHED" = 0 THEN 1 ELSE 0 END),
       SUM("AMOUNT"),
       SUM(CASE WHEN "AMOUNT" > 0 THEN "AMOUNT" ELSE 0 END),
       SUM(CASE WHEN "AMOUNT" < 0 THEN "AMOUNT" ELSE 0 END),
       SUM(ABS("AMOUNT"))
FROM j_bad
GROUP BY "CURRENCY"
UNION ALL
SELECT 'JOIN_OK', "CURRENCY", COUNT(*),
       SUM(CASE WHEN "MATCHED" = 0 THEN 1 ELSE 0 END),
       SUM("AMOUNT"),
       SUM(CASE WHEN "AMOUNT" > 0 THEN "AMOUNT" ELSE 0 END),
       SUM(CASE WHEN "AMOUNT" < 0 THEN "AMOUNT" ELSE 0 END),
       SUM(ABS("AMOUNT"))
FROM j_ok
GROUP BY "CURRENCY";
```

Kết quả kỳ vọng; thứ tự ba dòng không được bảo đảm nếu không có `ORDER BY`:

| STAGE | CURRENCY | N_ROWS | N_NO_TEXT | NET_AMOUNT | POS_AMOUNT | NEG_AMOUNT | ABS_AMOUNT |
|---|---|---:|---:|---:|---:|---:|---:|
| BASELINE | EUR | 6 | NULL, chưa áp dụng | 250.00 | 290.00 | -40.00 | 330.00 |
| JOIN_BAD | EUR | 11 | 1 | 500.00 | 580.00 | -80.00 | 660.00 |
| JOIN_OK | EUR | 6 | 1 | 250.00 | 290.00 | -40.00 | 330.00 |

Có 5 dòng nguồn có tên, mỗi dòng bị nhân đôi trong `j_bad`, cộng một dòng không khớp: `5 × 2 + 1 = 11`. Không được kết luận toàn bộ kết quả có hệ số nhân hai, vì dòng P99 chỉ xuất hiện một lần. Tổng tiền tình cờ nhân hai vì số tiền của P99 là 0, không phải vì phép ghép có hệ số đồng nhất.

## 5. Truy vết tới từng khóa và chứng minh nguyên nhân

### 5.1. Xác nhận nguồn không tự có trùng khóa

Trong các truy vấn ở mục 5, **giữ nguyên phần `WITH` từ CTE `f0` đến hết CTE `j_ok` của mục 4**, rồi thay toàn bộ khối `SELECT` cuối cùng bằng truy vấn cần kiểm tra. CTE chỉ có hiệu lực trong một câu lệnh; không chạy riêng đoạn `SELECT` và mong `f` hay `j_bad` là bảng đã được lưu.

```sql
SELECT "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
       "DOCUMENT_ID", "ITEM_ID", COUNT(*) AS "N_SOURCE_ROWS"
FROM f
GROUP BY "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
         "DOCUMENT_ID", "ITEM_ID"
HAVING COUNT(*) <> 1;
```

Kỳ vọng: không có dòng. Nếu truy vấn này trả kết quả trên nguồn thật, chưa thể quy toàn bộ lỗi cho phép ghép. Phải xác định nguồn có trùng thật, khóa đang thiếu thành phần, hay dữ liệu đang ở cấp chi tiết khác. Không khử trùng nguồn bằng cách bỏ tùy ý một dòng rồi mới ghi nhận mốc đối chiếu.

### 5.2. Đếm số dòng sau ghép trên từng khóa nguồn

```sql
SELECT "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
       "DOCUMENT_ID", "ITEM_ID", "CURRENCY",
       COUNT(*) AS "N_OUTPUT_ROWS",
       SUM("MATCHED") AS "N_RIGHT_MATCHES",
       MIN("AMOUNT") AS "SOURCE_AMOUNT_IN_THIS_FIXTURE",
       SUM("AMOUNT") AS "AMOUNT_AFTER_JOIN"
FROM j_bad
GROUP BY "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
         "DOCUMENT_ID", "ITEM_ID", "CURRENCY"
HAVING COUNT(*) > 1;
```

Kỳ vọng có đúng 5 khóa lỗi:

| Chứng từ/dòng | N_OUTPUT_ROWS | N_RIGHT_MATCHES | Số tiền gốc | Sau ghép |
|---|---:|---:|---:|---:|
| 900001/000010 | 2 | 2 | 100.00 | 200.00 |
| 900001/000020 | 2 | 2 | 50.00 | 100.00 |
| 900002/000010 | 2 | 2 | 100.00 | 200.00 |
| 900003/000010 | 2 | 2 | -40.00 | -80.00 |
| 900004/000010 | 2 | 2 | 40.00 | 80.00 |

`MIN(AMOUNT)` trong truy vấn này chỉ là cách hiển thị lại số tiền gốc **vì fixture đã chứng minh nguồn duy nhất và join không biến đổi cột AMOUNT**. Nó không phải quy tắc sửa số tiền, không dùng để chọn một dòng thắng trong dữ liệu nguồn xung đột. Với nguồn thật, đối chiếu với bản ghi nguồn bằng đầy đủ khóa vẫn là bằng chứng chính.

Thay `FROM j_bad` bằng `FROM j_ok`, kỳ vọng không có khóa có nhiều dòng. Nhưng phép kiểm này một mình chưa chứng minh có đủ 6 khóa; một inner join làm mất dòng cũng có thể không trả khóa trùng nào.

### 5.3. Đếm khóa hiện diện và liệt kê không khớp

Đếm khóa bằng một bảng dẫn xuất, không dùng `COUNT(DISTINCT AMOUNT)` hay chỉ đếm số chứng từ:

```sql
SELECT COUNT(*) AS "N_SOURCE_KEYS_PRESENT"
FROM (
    SELECT "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
           "DOCUMENT_ID", "ITEM_ID"
    FROM j_bad
    GROUP BY "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
             "DOCUMENT_ID", "ITEM_ID"
) k;
```

Cả `j_bad` và `j_ok` đều có 6 khóa nguồn hiện diện. Vì vậy, chỉ đếm khóa phân biệt sẽ bỏ qua việc `j_bad` có 11 dòng và tổng 500 EUR. Chỉ đếm chứng từ còn kém nhạy hơn: cả hai vẫn có 5 chứng từ.

Liệt kê không khớp:

```sql
SELECT "SOURCE_SYSTEM", "CLIENT_ID", "COMPANY_CODE", "FISCAL_YEAR",
       "DOCUMENT_ID", "ITEM_ID", "PRODUCT_ID", "CURRENCY", "AMOUNT"
FROM j_ok
WHERE "MATCHED" = 0;
```

Kỳ vọng chỉ `900005/000010`, P99, `0.00 EUR`. `PRODUCT_TEXT IS NULL` không phải lúc nào cũng đồng nghĩa không khớp: có thể có bản ghi chiều nhưng nhãn của nó là `NULL`. Cờ `MATCHED` của ví dụ dựa trên `PRODUCT_ID` bên phải vốn không `NULL`, nên phân biệt được hai trường hợp đó.

### 5.4. Xem chính các dòng bên phải tạo bản sao

```sql
SELECT "DOCUMENT_ID", "ITEM_ID", "PRODUCT_ID", "AMOUNT",
       "TEXT_LANGUAGE", "PRODUCT_TEXT", "MATCHED"
FROM j_bad
WHERE "DOCUMENT_ID" = '900001' AND "ITEM_ID" = '000010'
ORDER BY "TEXT_LANGUAGE";
```

Kỳ vọng hai dòng cùng số tiền 100 EUR, một tên tiếng Anh và một tên tiếng Việt. Đây là bằng chứng rằng điều kiện ghép đang cho phép hai ngôn ngữ đi vào cùng một dòng nghiệp vụ, không phải chứng từ nguồn có hai dòng 100 EUR cùng khóa.

Tiếp theo, kiểm tra tính duy nhất của bên phải **sau khi áp dụng đúng phạm vi dùng để ghép**:

```sql
SELECT "SOURCE_SYSTEM", "CLIENT_ID", "PRODUCT_ID", "LANGUAGE_CODE",
       COUNT(*) AS "N_TEXT_ROWS"
FROM t
WHERE "LANGUAGE_CODE" = 'vi'
GROUP BY "SOURCE_SYSTEM", "CLIENT_ID", "PRODUCT_ID", "LANGUAGE_CODE"
HAVING COUNT(*) > 1;
```

Kỳ vọng không có dòng. Hai tên khác ngôn ngữ không phải dữ liệu trùng nếu khóa chiều có ngôn ngữ; lỗi ban đầu là thiếu điều kiện ghép, không phải cần xóa tên tiếng Anh.

## 6. Sản phẩm mẫu: báo cáo làm giàu và hồ sơ nghiệm thu

Nhóm xây báo cáo chi tiết bán hàng bằng EUR cần thêm tên sản phẩm cho người xem tiếng Việt. Trước khi sửa, báo cáo có 11 dòng và tổng 500 EUR; nguồn đã chốt là 6 dòng, 250 EUR. Sản phẩm đầu-cuối gồm câu lệnh tự chứa ở mục 4, các truy vấn chứng minh ở mục 5 và hồ sơ kết luận ở mục 9.4. Đầu vào là đúng 6 dòng fact cùng 8 tên sản phẩm ở mục 3; phép sửa duy nhất từ `j_bad` sang `j_ok` là bổ sung ngôn ngữ vào `ON`, không lọc bỏ chứng từ hay điều chỉnh số tiền.

**Bảng đầu ra hoàn chỉnh của phép làm giàu:** Sáu dòng dưới đây cùng mang `ERP_A/100/1000/2026` trong bốn thành phần khóa đầu, ngày `2026-11-30` và tiền tệ `EUR`. Bảng rút gọn cách trình bày, không rút gọn khóa khi thực hiện kiểm tra.

| DOCUMENT_ID | ITEM_ID | PRODUCT_ID | PRODUCT_TEXT | MATCHED | AMOUNT, EUR |
|---|---|---|---|---:|---:|
| 900001 | 000010 | P01 | Máy bơm | 1 | 100.00 |
| 900001 | 000020 | P02 | Van | 1 | 50.00 |
| 900002 | 000010 | P01 | Máy bơm | 1 | 100.00 |
| 900003 | 000010 | P03 | Phụ kiện | 1 | -40.00 |
| 900004 | 000010 | P04 | Dịch vụ | 1 | 40.00 |
| 900005 | 000010 | P99 | `NULL` | 0 | 0.00 |

**Điều kiện chấp nhận kiểm chứng được:**

- **Đủ và không nhân dòng:** Given bộ khóa nguồn sáu thành phần đã duy nhất, When chạy `j_ok`, Then có đúng 6 dòng/6 khóa, mọi khóa xuất hiện đúng một lần và đối chiếu hai chiều không có khóa thiếu/thừa.
- **Giữ chỉ tiêu:** Given mọi dòng cùng EUR và không quy đổi, When so từng khóa và tổng theo dấu, Then chênh lệch tiền từng khóa bằng 0; tổng ròng/dương/âm/trị tuyệt đối lần lượt là 250/290/-40/330 EUR.
- **Ngoại lệ vẫn quan sát được:** Given P99 không có tên, When làm giàu, Then khóa `900005/000010` còn nguyên với `MATCHED = 0` và `PRODUCT_TEXT = NULL`; giao diện có thể đổi nhãn hiển thị nhưng không đổi khóa hoặc cờ chất lượng.
- **Không chấp nhận sửa hời hợt:** Given biến thể độc lập có hai tên P01/vi ở mục 6.2, When chạy lại, Then phép kiểm phải phát hiện 8 dòng/450 EUR và chặn kết luận giữ grain; không được phát hành trạng thái đạt chỉ vì đã lọc ngôn ngữ.

Các kết quả trên là đầu ra kỳ vọng được tính từ fixture, không phải xác nhận đã chạy HANA. Từ đó, nhóm đưa ra các quyết định thiết kế và lý do sau:

| Quyết định | Lý do và bằng chứng | Điều không được làm |
|---|---|---|
| Giữ grain một dòng chứng từ | Khóa sáu thành phần của `f` duy nhất; đây là báo cáo chi tiết giao dịch | Đổi grain thành chứng từ rồi làm mất chi tiết dòng |
| Ghép theo hệ thống, client, sản phẩm và một ngôn ngữ | Một khóa nguồn đang khớp hai dòng chỉ khác ngôn ngữ | Xóa ngôn ngữ khác khỏi bảng dùng chung |
| Đặt điều kiện ngôn ngữ trong `ON` của left join | Thiếu tên không được làm mất dòng nguồn | Đẩy bộ lọc tên sang `WHERE` mà không đánh giá tác động |
| Giữ dòng không khớp và cờ chất lượng | P99 phải còn để truy vết và theo dõi thiếu tên | Tự đổi thành inner join để bảng nhìn sạch |
| Chỉ cân nhắc metadata cardinality sau khi có kiểm chứng | Dữ liệu trong đúng phạm vi phải đáp ứng quan hệ đã khai | Dùng `n..1` như thao tác khử trùng |

**Ngoại lệ đã biết:** P99 chưa có tên tiếng Việt. Với hợp đồng học tập này, có thể chấp nhận phép làm giàu ở trạng thái “đúng số dòng, đúng số tiền, còn một ngoại lệ thiếu tên” nếu bên sử dụng đồng ý. Không được báo “dữ liệu chiều đầy đủ” hoặc “không còn lỗi dữ liệu”. Trên báo cáo, có thể hiển thị nhãn thay thế như “Chưa có tên”, nhưng vẫn giữ mã P99 và cờ không khớp để không biến nhiều sản phẩm thiếu tên thành một thành viên không thể truy vết.

### 6.1. Tại sao chuyển bộ lọc sang WHERE làm mất dòng?

Nếu tạo left join không lọc ngôn ngữ, sau đó thêm:

```sql
WHERE t."LANGUAGE_CODE" = 'vi'
```

thì dòng P99 có giá trị ngôn ngữ phía phải là `NULL` và không thỏa điều kiện. Với fixture, kết quả còn 5 dòng, 5 khóa, 4 chứng từ nhưng tổng vẫn 250 EUR vì dòng bị mất có tiền 0. Như vậy, “tổng đã về đúng” không chứng minh phép sửa đã đúng.

Khi cần giữ mọi dòng nguồn, dùng điều kiện ngôn ngữ trong `ON` như `j_ok`. Viết `WHERE LANGUAGE_CODE = 'vi' OR LANGUAGE_CODE IS NULL` sau một phép ghép không lọc cũng không thay thế hoàn toàn: sản phẩm chỉ có tên `en` đã được ghép thành dòng có ngôn ngữ `en`, không tạo thêm dòng `NULL`, nên vẫn bị loại.

Nếu nghiệp vụ thực sự chỉ cần các giao dịch có tên tiếng Việt, đó là **một tập dữ liệu mới với tiêu chí loại trừ rõ ràng**. Khi ấy phải công bố số khóa và số tiền bị loại, không so nó với mốc nguồn đầy đủ rồi gọi chênh lệch là lỗi join đã được sửa.

### 6.2. Nếu đã lọc ngôn ngữ nhưng vẫn khớp hai lần

Xét **biến thể độc lập**, bắt đầu lại từ fixture gốc: thêm một bản ghi `ERP_A/100/P01/vi` thứ hai vào dữ liệu tên học tập. Không cộng dồn biến thể này với những biến thể sau. Đây là tình huống giả định trên CTE, không phải yêu cầu chèn dữ liệu vào bảng thật.

P01 xuất hiện ở hai dòng nguồn có tiền 100 EUR. Khi `j_ok` ghép với hai tên `vi` cho P01, kết quả thành 8 dòng, tổng 450 EUR, tổng dương 490 EUR, tổng âm -40 EUR, trị tuyệt đối 530 EUR. Thêm điều kiện ngôn ngữ không đủ vì tính duy nhất của khóa tên tiếng Việt đã bị vi phạm.

Phải xác định hai dòng tên là dữ liệu nạp lặp, hai phiên bản, hai khoảng hiệu lực hay hai loại mô tả khác nhau. Nếu có quy tắc ưu tiên được chủ dữ liệu phê duyệt, áp dụng quy tắc đó ở lớp chuẩn hóa và kiểm tra lại duy nhất; nếu chưa có, ghi ngoại lệ và chặn công bố là quan hệ nhiều-một. `MIN(PRODUCT_TEXT)`, `MAX(PRODUCT_TEXT)` hoặc lấy một dòng theo thứ tự không có căn cứ chỉ làm kết quả có vẻ ổn định, không chứng minh đó là tên đúng.

### 6.3. Hiệu lực theo thời gian là một phần của điều kiện nghiệp vụ

Đối với thuộc tính có lịch sử, chỉ ghép mã và ngôn ngữ có thể ghép cả phiên bản cũ và mới. Ví dụ độc lập: P01 có một phiên bản hiệu lực `[2026-01-01, 2026-07-01)` và phiên bản kế tiếp `[2026-07-01, 2027-01-01)`. Với quy ước khoảng nửa mở của ví dụ, ngày `2026-07-01` chỉ thuộc phiên bản thứ hai.

Điều kiện minh họa, chỉ áp dụng nếu hợp đồng nguồn quy định đúng kiểu và quy ước này:

```sql
AND f."POSTING_DATE" >= d."VALID_FROM"
AND f."POSTING_DATE" <  d."VALID_TO"
```

Đây là đoạn điều kiện cho một chiều lịch sử giả định `d`, **không phải** cột có trong CTE tên sản phẩm mục 4. Nếu nguồn dùng ngày kết thúc bao gồm, timestamp/múi giờ hoặc kết thúc mở bằng `NULL`, phải viết điều kiện theo hợp đồng đó; không sao chép bất đẳng thức một cách máy móc.

Trước khi dùng, cần quyết định báo cáo cần tên tại ngày hạch toán hay tên hiện hành. Hai khoảng hiệu lực chồng nhau tại ngày tham chiếu vẫn có thể tạo `m(k) > 1`; thêm ngày vào `ON` không tự giải quyết dữ liệu chồng lấn. Lấy ngẫu nhiên phiên bản mới nhất cũng không đúng nếu yêu cầu là tái hiện lịch sử tại ngày chứng từ.

## 7. Khi quan hệ một-nhiều là thật: không ép về nhiều-một

### 7.1. Hai bảng con của cùng chứng từ

Xét ca độc lập chỉ dùng chứng từ 900001. Bảng dòng hóa đơn có hai dòng 100 và 50 EUR, tổng 150 EUR. Một bảng thanh toán học tập có hai lần thanh toán của chứng từ, 90 và 60 EUR, tổng 150 EUR. Khóa của dòng hóa đơn khác khóa của lần thanh toán.

Ghép hai bảng con chỉ bằng khóa chứng từ tạo bốn tổ hợp:

| Dòng hóa đơn | Số tiền hóa đơn | Lần thanh toán | Số tiền thanh toán |
|---|---:|---|---:|
| 000010 | 100 | PAY01 | 90 |
| 000010 | 100 | PAY02 | 60 |
| 000020 | 50 | PAY01 | 90 |
| 000020 | 50 | PAY02 | 60 |

Nếu cộng cả hai cột trên bảng đã ghép, mỗi tổng đều thành 300 EUR thay vì 150 EUR. Không có dòng nào trùng toàn bộ, nên `SELECT DISTINCT` trên cả bốn cột không loại được lỗi. Cả hai quan hệ từ header xuống hai bảng con đều hợp lệ một-nhiều, nhưng ghép các bảng con với nhau đã tạo nhiều-nhiều ở grain mới.

### 7.2. Chọn giải pháp theo câu hỏi phân tích

- Nếu cần báo cáo **một dòng/chứng từ**, tổng hợp độc lập hóa đơn và thanh toán lên đầy đủ khóa chứng từ, có đơn vị tiền tương thích, rồi mới ghép hai kết quả. Khi đó chứng từ 900001 có hóa đơn 150 EUR, thanh toán 150 EUR và một dòng đầu ra.
- Nếu cần **một dòng/dòng hóa đơn**, có thể gắn tổng thanh toán chứng từ để tham khảo, nhưng 150 EUR sẽ lặp trên hai dòng hóa đơn. Chỉ tiêu thanh toán ở cấp chứng từ không được cộng cơ học xuống cấp dòng rồi lên lại; phải dùng mô hình/biện pháp tổng hợp phù hợp hoặc hiển thị ở khu vực riêng.
- Nếu cần phân bổ thanh toán tới từng dòng hóa đơn, phải có liên kết nghiệp vụ hoặc quy tắc phân bổ được duyệt. Việc ghép theo header không tự tạo quan hệ phân bổ đúng. Nếu giả định phân bổ theo tỷ lệ giá trị 100:50, tổng 150 EUR được phân 100 và 50 EUR; đó là **chỉ tiêu phân bổ suy ra**, không phải bằng chứng PAY01 hoặc PAY02 thực sự đã tất toán riêng dòng nào.
- Nếu chỉ cần biết chứng từ có thanh toán hay không, dùng kiểm tra tồn tại ở đúng khóa thay vì nhân các dòng chi tiết. Vẫn phải quy định trạng thái, thời điểm và phạm vi thanh toán được coi là hợp lệ.

Không dùng một hệ số `COUNT` chung để chia các tổng sau phép ghép. Hệ số có thể khác theo chứng từ, có chứng từ chưa thanh toán, có số tiền âm và có bảng con thứ ba làm tăng thêm số tổ hợp. Sửa quan hệ hoặc grain luôn đi trước sửa cách hiển thị tổng.

## 8. Cardinality trong HANA: khai báo sau bằng chứng

Cardinality mô tả số bản ghi có thể khớp giữa hai phía. Trong SQL Reference HANA Cloud, `ONE` cho phép 0 hoặc 1 bản ghi khớp, còn `EXACT ONE` yêu cầu đúng 1; không nên đánh đồng “tối đa một” với “luôn có một”. Tên cấu hình trên calculation view có thể dùng ký hiệu khác, nên phải đọc theo công cụ và phiên bản đang dùng. [SAP HANA Cloud: SELECT Statement, join cardinality](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html).

Khai cardinality không phải thao tác chọn một trong hai tên, không xóa bản ghi trùng và không thay thế kiểm tra dữ liệu. Fixture sửa bằng `j_ok` có nhiều dòng fact cùng tham chiếu một tên P01, còn P99 có thể không khớp tên; quan hệ mong đợi là nhiều dòng fact tới **tối đa một** tên trong phạm vi đã lọc. Chỉ nhìn một chứng từ có một sản phẩm không đủ suy ra phía fact cũng duy nhất.

HANA có thể bỏ thực hiện một số phép ghép khi truy vấn và cấu hình cho phép. Cardinality không phản ánh dữ liệu có thể làm kết quả thay đổi khi có hoặc không có join pruning, nên phải thử cả truy vấn chỉ lấy measure lẫn truy vấn có thuộc tính bên phải. [SAP HANA Cloud: Setting Join Cardinality](https://help.sap.com/docs/HANA_CLOUD_DATABASE/4466fb5b5e3f4388a00b44aad5a4bffa/setting-join-cardinality), [Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings).

Một bộ kiểm tra tối thiểu đối với mô hình triển khai gồm:

1. Chỉ lấy tổng EUR trong cùng phạm vi chứng từ.
2. Lấy tổng theo mã sản phẩm.
3. Lấy tổng theo mã sản phẩm và tên tiếng Việt.
4. Drill xuống đầy đủ khóa chứng từ/dòng và giữ cả không khớp.
5. Thử một sản phẩm có nhiều dòng fact và một sản phẩm thiếu tên.
6. Chạy lại sau đợt nạp thay đổi dữ liệu chiều hoặc thay đổi mô hình.

Nếu tổng đổi chỉ vì thêm cột mô tả, đó là dấu hiệu cần kiểm tra quan hệ/aggregation/metadata, không phải chứng minh HANA cộng sai. Cần thu thập truy vấn, tham số, cấu hình liên quan và kết quả theo khóa trước khi kết luận. Không bật/tắt pruning hay thêm hint chỉ để làm một truy vấn về đúng số.

Bài không yêu cầu đổi cardinality, integrity constraint hoặc greedy pruning trên hệ thống. Những tùy chọn tối ưu này có điều kiện và phạm vi riêng; không coi việc thử đúng fixture là quyền áp dụng thay đổi lên mô hình dùng chung. SAP cũng lưu ý đề xuất cardinality dựa trên dữ liệu tại thời điểm đề xuất, vì vậy bằng chứng trên một mẫu không thay thế kiểm soát dữ liệu các lần nạp sau. [SAP Learning: Optimizing Joins](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/optimizing-joins_c2a47077-c573-4ca3-95e2-be564528354d).

## 9. Quy trình kiểm tra trên nguồn được phép sử dụng

### 9.1. Chốt phạm vi có thể so sánh

Ghi cùng hệ thống/client/công ty, kỳ hoặc ngày, bộ chứng từ, loại tiền, phiên bản dữ liệu và tài khoản/phạm vi quyền cho mốc nguồn và kết quả. Nếu một phía xem nhiều công ty hơn hoặc có quyền rộng hơn, chênh lệch có thể là khác phạm vi chứ chưa chắc là fan-out.

Nguồn sống cũng có thể thay đổi giữa hai câu lệnh. Dùng snapshot/batch hoặc cơ chế nhất quán được môi trường hỗ trợ và được cho phép; nếu chưa có, ghi thời điểm và biến động có thể xảy ra, không khẳng định đã chứng minh nhất quán chỉ bằng hai truy vấn cách nhau một khoảng thời gian. Không khóa bảng nghiệp vụ hoặc thay đổi mức cô lập trên hệ thống dùng chung khi chưa được phê duyệt.

### 9.2. Đặt phép đo trước aggregation

Kiểm tra tại nút trước join, ngay sau join và sau aggregation. Nếu chỉ nhìn nút đã nhóm theo sản phẩm, một phép ghép sai có thể chỉ để lộ số tiền tăng mà không còn các bản sao để truy vết. Giữ đầy đủ khóa kỹ thuật/nghiệp vụ cần thiết trong bản kiểm tra được cấp quyền, dù báo cáo cuối không hiển thị các khóa đó.

Với nhiều loại tiền, luôn nhóm theo trường tiền tương ứng; không cộng 100 EUR với 100 USD thành “200”. Nếu dùng số tiền quy đổi, đối chiếu riêng chỉ tiêu nguồn và chỉ tiêu quy đổi với cùng tỷ giá/ngày quy đổi/quy tắc làm tròn. Trong fixture này không có quy đổi, nên kỳ vọng chênh lệch tiền chính xác bằng 0.00 EUR, không viện dẫn một ngưỡng dung sai để bỏ qua bản sao.

### 9.3. Tìm cả dòng thừa và dòng thiếu

Sau khi đã xác nhận khóa nguồn duy nhất, cần đối chiếu hai chiều:

- Khóa nguồn không xuất hiện ở đầu ra: mất dòng do join hoặc bộ lọc.
- Khóa đầu ra không có trong tập nguồn: lệch phạm vi, union sai hoặc khóa truy vết bị biến đổi.
- Khóa đầu ra có hơn một dòng: nhân bản hoặc chủ động đổi grain chưa được công bố.
- Khóa có một dòng nhưng số tiền/tiền tệ khác nguồn: biến đổi chỉ tiêu, nhầm cột hoặc quy tắc dấu.
- Khóa có một dòng và đúng tiền nhưng sai tên: ghép nhầm thành viên chiều, vẫn là lỗi dù tất cả tổng đều đúng.

Nếu dùng `NOT EXISTS` để tìm khóa thiếu/thừa, so sánh từng thành phần khóa và quy định cách xử lý `NULL` theo hợp đồng. Không tự thay mọi `NULL` bằng cùng một mã rồi ghép, vì có thể tạo các kết nối giả giữa những bản ghi không xác định.

### 9.4. Hồ sơ kết luận mẫu

| Hạng mục | Bằng chứng từ fixture | Kết luận |
|---|---|---|
| Nguồn | 6 dòng, 6 khóa; truy vấn trùng khóa rỗng | Đủ điều kiện dùng làm mốc |
| Join ban đầu | 11 dòng, 6 khóa, 500 EUR | Fan-out; 5 khóa khớp hai ngôn ngữ |
| Join sửa | 6 dòng, 6 khóa, 250 EUR | Giữ grain và tiền trong fixture |
| Tách dấu | Dương 290, âm -40, trị tuyệt đối 330 EUR | Khớp mốc nguồn |
| Không khớp | P99, chứng từ 900005, dòng 000010 | Một ngoại lệ thiếu tên còn tồn tại |
| Quyền và hệ thống thật | Chưa kết nối/chưa chạy | Không có kết luận vận hành SAP thật |
| Phạm vi khẳng định | Fixture, một ngôn ngữ, một loại tiền | Không khẳng định toàn bộ dữ liệu lịch sử duy nhất |

Hồ sơ thực tế nên lưu tên/phiên bản đối tượng được đọc, SQL hoặc bước mô hình, giá trị tham số, thời điểm/batch, tài khoản hoặc vai trò kiểm thử, tổng theo tiền tệ và danh sách khóa ngoại lệ trong nơi được phép. Không đưa chứng từ thật hoặc thông tin cá nhân sang log, công cụ ngoài hay tệp chia sẻ vượt quá phạm vi được cấp quyền.

## Lỗi thường gặp và cách sửa

| Lỗi | Dấu hiệu / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Thiếu ngôn ngữ trong join tên | Một khóa nguồn có cả `vi` và `en` | Khóa tên có thành phần ngôn ngữ; thiếu điều kiện làm 5 dòng fact khớp hai lần, tổng thành 500 EUR. | Chốt ngôn ngữ, kiểm tra khóa tên trong phạm vi đó |
| Thiếu hệ thống/client/công ty hoặc thành phần khóa khác | Cùng mã nhưng thuộc phạm vi khác vẫn khớp | Khóa chỉ duy nhất trong phạm vi nguồn; thiếu phạm vi có thể gán nhầm chiều dù tổng trông đúng. | Dùng hợp đồng khóa thật; không mặc định mã là toàn cục |
| Chỉ so tổng ròng | Tổng có thể giữ nguyên dù `+40` và `-40` cùng bị nhân | Số dương và âm nhân thêm bù trừ, còn dòng bằng không có thể mất mà không đổi tổng. | Đối chiếu số dòng, từng khóa, tổng dương/âm/trị tuyệt đối |
| Chỉ đếm khóa phân biệt | `j_bad` vẫn có đủ 6 khóa | Đếm khóa không đo số lần xuất hiện; bản sao vẫn làm sai chỉ tiêu cộng được. | Đếm số lần mỗi khóa xuất hiện và số khớp bên phải |
| `SUM(DISTINCT AMOUNT)` | Hai dòng hợp lệ 100 EUR bị tính một lần | DISTINCT áp dụng lên giá trị số tiền, không lên khóa; tổng còn 150 thay vì 250 EUR. | Giữ cả hai dòng theo khóa; sửa quan hệ trước khi cộng |
| `SELECT DISTINCT` để dọn kết quả | Không dọn được khi thuộc tính bên phải khác; thêm cột lại đổi số dòng | Bản sao khác thuộc tính chiều không phải dòng trùng toàn bộ; kết quả phụ thuộc các cột được chiếu. | Xác định bản sao sinh ở join nào và sửa grain/điều kiện |
| Lọc cột phải trong `WHERE` sau left join | P99 biến mất nhưng tổng vẫn 250 EUR | NULL của phía phải không thỏa phép so sánh trong WHERE; một khóa nguồn bị loại âm thầm. | Xem lại hợp đồng giữ dòng, đặt lọc làm giàu trong `ON` |
| Khai `n..1` cho dữ liệu thật sự nhiều-nhiều | Tổng có thể khác khi thêm tên vào truy vấn | Metadata sai có thể cho optimizer bỏ join không tương đương, làm measure phụ thuộc hình dạng truy vấn. | Kiểm chứng rồi sửa mô hình/metadata; không ép quan hệ |
| Ghép hai bảng con qua header | Hóa đơn 150 và thanh toán 150 thành hai tổng 300 | Hai quan hệ một-nhiều tạo tích 2 × 2; cả hóa đơn và thanh toán bị cộng lặp. | Tổng hợp độc lập đúng grain hoặc phân bổ có quy tắc |
| Dùng `MIN`, `MAX` hay chọn một dòng bất kỳ | Có một tên duy nhất nhưng không chứng minh là tên đúng | Thứ tự chữ hoặc giá trị cực trị không biểu diễn quy tắc chọn phiên bản; báo cáo có thể gán sai tên. | Cần quy tắc nghiệp vụ và xử lý ngoại lệ dữ liệu |
| Bỏ kiểm tra sau nạp | Mẫu cũ đúng nhưng đợt nạp mới tạo hai tên cùng khóa | Quan hệ có thể đổi theo dữ liệu mới; đề xuất hoặc kiểm tra một thời điểm không bảo đảm lần nạp sau. | Đưa kiểm tra duy nhất và độ phủ vào kiểm soát chất lượng |

`SUM(DISTINCT AMOUNT)` trên ngay nguồn fixture cho `100 + 50 - 40 + 40 + 0 = 150 EUR`, trong khi tổng đúng là 250 EUR. Khác biệt là nó khử giá trị tiền bằng nhau, không khử bản ghi theo khóa chứng từ. Chênh lệch này tự chứng minh cách “sửa” đó làm mất một giao dịch hợp lệ.

## Bài thực hành

Các biến thể dưới đây **độc lập**, luôn trở lại fixture gốc trước mỗi bài. Không tự thêm bản ghi vào hệ thống thật; chỉ sửa biểu diễn CTE trong môi trường học hoặc tính trực tiếp từ bảng dữ liệu.

### Bài 1. Chỉ kiểm tra tổng đã đủ chưa?

Dùng fixture gốc, một người sửa báo cáo bằng cách giữ lại các dòng có tên `vi` trong `WHERE` sau left join. Hãy nêu số dòng, số khóa dòng, số chứng từ và tổng EUR còn lại. Quyết định có nghiệm thu phép làm giàu theo hợp đồng mục 2 không, và chỉ ra chứng từ cần truy vết.

<details>
<summary>Tự đối chiếu bài 1</summary>

Còn 5 dòng, 5 khóa dòng, 4 chứng từ và tổng 250 EUR. Chứng từ 900005/dòng 000010 có P99 không khớp tên nên bị loại; số tiền 0 khiến tổng không thay đổi. Không nghiệm thu vì hợp đồng giữ mọi dòng nguồn đã bị vi phạm. Đưa lọc ngôn ngữ vào `ON`, giữ cờ không khớp và ghi nhận ngoại lệ thiếu tên, rồi kiểm tra lại đủ 6 khóa.

</details>

### Bài 2. Một tên trùng khóa gây lệch bao nhiêu?

Chỉ thêm một bản ghi tên `P01/vi` thứ hai trong cùng ERP_A/client 100 vào fixture học tập, rồi thực hiện phép ghép đã lọc `vi` trong `ON`. Tính số dòng, tổng có dấu, tổng dương, tổng âm và tổng trị tuyệt đối. Viết tên các trường cần nhóm để phát hiện lỗi bên phải.

<details>
<summary>Tự đối chiếu bài 2</summary>

P01 có hai dòng fact, mỗi dòng 100 EUR; mỗi dòng nhận thêm một bản sao. Kết quả là 8 dòng, tổng 450 EUR, tổng dương 490 EUR, tổng âm -40 EUR và tổng trị tuyệt đối 530 EUR. Nhóm bảng tên theo `SOURCE_SYSTEM, CLIENT_ID, PRODUCT_ID, LANGUAGE_CODE` sau khi chọn phạm vi ngôn ngữ, dùng `HAVING COUNT(*) > 1`; nhóm P01/vi có 2 bản ghi. Không chọn ngẫu nhiên một tên mà chưa biết nguyên nhân trùng và quy tắc ưu tiên.

</details>

### Bài 3. Tổng đúng nhưng cả số dương lẫn số âm đều sai

Bắt đầu lại từ fixture gốc, thêm một tên `vi` thứ hai cho P03 và một tên `vi` thứ hai cho P04, không thêm tên cho P01. Dùng left join lọc `vi`. Tính bốn tổng và số dòng; giải thích vì sao đếm khóa phân biệt cũng không phát hiện lỗi.

<details>
<summary>Tự đối chiếu bài 3</summary>

Kết quả có 8 dòng, vẫn 6 khóa nguồn và tổng có dấu vẫn 250 EUR. Tổng dương thành 330 EUR, tổng âm thành -80 EUR, tổng trị tuyệt đối thành 410 EUR. Hai bản sao thêm có tiền +40 và -40 nên bù trừ ở tổng ròng. Sáu khóa phân biệt vẫn hiện diện nên cần đếm số lần từng khóa xuất hiện; 900003/000010 và 900004/000010 đều có 2 dòng đầu ra.

</details>

### Bài 4. Cứu hai tổng khi ghép các bảng con

Chứng từ 900001 có hai dòng hóa đơn 100 và 50 EUR, hai lần thanh toán 90 và 60 EUR. Người dùng cần một bảng một dòng/chứng từ gồm tổng hóa đơn và tổng thanh toán. Nêu kết quả sai khi ghép hai bảng con trực tiếp, thiết kế sửa phù hợp và giải thích vì sao tổng hợp riêng thanh toán rồi ghép xuống từng dòng hóa đơn vẫn chưa cho phép cộng cột thanh toán.

<details>
<summary>Tự đối chiếu bài 4</summary>

Ghép trực tiếp theo header tạo 4 tổ hợp, tổng hóa đơn 300 và tổng thanh toán 300 EUR. Phải tổng hợp độc lập từng bảng về đầy đủ khóa chứng từ và đơn vị tiền phù hợp, kiểm tra mỗi bên có một dòng/chứng từ, sau đó ghép: một dòng với hai tổng đều 150 EUR. Nếu chỉ tổng hợp thanh toán rồi ghép xuống hai dòng hóa đơn, 150 EUR thanh toán xuất hiện hai lần; cộng cột này vẫn sai thành 300 EUR. Muốn xuống cấp dòng phải có chỉ tiêu không cộng lặp hoặc quy tắc phân bổ được công bố.

</details>

### Bài 5. Có nên chọn cardinality theo một mẫu đúng?

Mẫu 6 dòng đã cho kết quả đúng sau sửa. Một đề xuất là khai “luôn đúng một tên”, bỏ cờ không khớp và không chạy lại kiểm tra sau nạp. Hãy nêu ít nhất ba lý do không chấp nhận đề xuất đó và một thử nghiệm bổ sung khi triển khai mô hình HANA.

<details>
<summary>Tự đối chiếu bài 5</summary>

P99 đang không có tên nên “luôn đúng một” đã sai ngay trong fixture; tối đa một khác đúng một. Mẫu nhỏ không chứng minh mọi mã hoặc mọi kỳ đều duy nhất, và đợt nạp sau có thể thêm phiên bản/trùng khóa. Bỏ cờ còn che mất ngoại lệ độ phủ đang biết. Cần thử truy vấn chỉ measure và truy vấn thêm mã/tên chiều trong cùng phạm vi, đối chiếu từng khóa và tổng, đồng thời đưa kiểm tra duy nhất/không khớp vào kiểm soát sau nạp. Không tự thay metadata trên mô hình dùng chung khi chưa qua quy trình phê duyệt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao left join có thể cho 11 dòng từ 6 dòng nguồn dù không làm mất dòng nào?
2. Nếu `COUNT(*) = 6` và tổng bằng 250 EUR thì đã đủ kết luận giữ nguyên mọi khóa chưa?
3. Tại sao không đếm `PRODUCT_TEXT` để khẳng định có bao nhiêu dòng chiều khớp?
4. Vì sao `COUNT(DISTINCT DOCUMENT_ID)` là phép kiểm yếu đối với bài này?
5. Khoảng hiệu lực nửa mở khác khoảng có ngày cuối bao gồm ở điểm nào tại ranh giới?
6. Khi hai dòng có cùng AMOUNT 100 EUR, dựa vào đâu để quyết định giữ cả hai?
7. Kết quả đúng trên fixture có chứng minh báo cáo thật đã giữ đúng phân quyền không?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Năm dòng nguồn khớp hai tên tạo 10 dòng, một dòng P99 không khớp vẫn tạo một dòng phía trái. Bảo toàn sự hiện diện không đồng nghĩa bảo toàn số lần xuất hiện.
2. Chưa. Có thể vừa mất một khóa vừa nhân khóa khác, hoặc ghép nhầm thuộc tính mà số tiền không đổi; cần so tập khóa hai chiều, số lần mỗi khóa xuất hiện và giá trị từng khóa.
3. Một dòng chiều có thể khớp nhưng nhãn là `NULL`, nên đếm nhãn sẽ đánh đồng thiếu nhãn với không có dòng chiều. Dùng khóa bên phải không `NULL` hoặc cờ khớp theo hợp đồng.
4. Một chứng từ có nhiều dòng và DOCUMENT_ID còn có phạm vi hệ thống/client/công ty/năm. Đếm riêng số chứng từ không phát hiện các dòng bị nhân trong cùng chứng từ, thậm chí không phải khóa chứng từ đầy đủ trong nhiều nguồn.
5. Với `[từ, đến)`, điểm `đến` không thuộc khoảng trước và có thể là điểm bắt đầu của khoảng sau. Nếu cả hai đầu đều bao gồm, ngày ranh giới cần được bố trí theo quy tắc khác để không đồng thời khớp hai phiên bản; luôn theo hợp đồng nguồn.
6. Dựa vào khóa và ngữ nghĩa giao dịch, không dựa vào giá trị tiền. Hai dòng 900001/000010 và 900002/000010 khác khóa nên đều phải được tính.
7. Không. Fixture tổng hợp không có phân quyền thật; triển khai cần so trong cùng phạm vi quyền đã được cấp và kiểm tra tài khoản/role phù hợp, không lấy tài khoản rộng quyền thay cho bằng chứng người dùng cuối.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi grain đầu vào, grain đầu ra và đầy đủ khóa theo hợp đồng nguồn.
- [ ] Đã xác nhận nguồn duy nhất theo khóa hoặc ghi rõ vì sao không thể dùng nó làm mốc.
- [ ] Đã chốt cùng tập chứng từ, snapshot/batch, phạm vi quyền và đơn vị tiền.
- [ ] Đã đo trước/sau từng join, không chỉ trên aggregation cuối.
- [ ] Đã kiểm tra số dòng, số khóa hiện diện và số lần từng khóa xuất hiện.
- [ ] Đã xác định riêng không khớp, khớp một lần và khớp nhiều lần bằng khóa/cờ thích hợp.
- [ ] Đã truy được ít nhất một khóa lỗi tới chính các dòng bên phải gây fan-out.
- [ ] Đã so tập khóa hai chiều, không chỉ đối chiếu tổng ròng.
- [ ] Đã so tiền theo từng khóa, từng loại tiền, phần dương, phần âm và trị tuyệt đối.
- [ ] Đã thử số tiền bằng nhau khác khóa, số âm, số không và thành viên thiếu mô tả.
- [ ] Đã kiểm tra ngôn ngữ, hiệu lực, phạm vi mã và các loại bản ghi theo nguồn thực tế.
- [ ] Đã giải quyết quan hệ một-nhiều bằng đúng grain hoặc quy tắc nghiệp vụ, không ép cardinality.
- [ ] Đã kiểm tra metadata và hình dạng truy vấn khi thêm/bỏ thuộc tính chiều, nếu có mô hình triển khai.
- [ ] Đã ghi ngoại lệ còn lại, giới hạn mẫu và điều kiện chạy lại sau nạp/thay đổi.
- [ ] Đã phân biệt kết quả tính trên fixture với kết quả thực thi và nghiệm thu hệ thống SAP thật.

## Tài liệu tham khảo

1. [SAP HANA Cloud, SAP HANA Database SQL Reference Guide — SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): cú pháp join, điều kiện và ý nghĩa cardinality; chọn đúng phiên bản tài liệu cho hệ thống.
2. [SAP HANA Cloud — COUNT Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate): phân biệt đếm dòng và đếm giá trị khác `NULL`.
3. [SAP HANA Cloud, Performance Guide for Developers — Setting Join Cardinality](https://help.sap.com/docs/HANA_CLOUD_DATABASE/4466fb5b5e3f4388a00b44aad5a4bffa/setting-join-cardinality): mối liên hệ giữa metadata cardinality, dữ liệu và khả năng bỏ phép ghép.
4. [SAP HANA Cloud — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings): ví dụ kết quả measure bị ảnh hưởng khi khai báo không phản ánh dữ liệu.
5. [SAP Learning — Optimizing Joins](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/optimizing-joins_c2a47077-c573-4ca3-95e2-be564528354d): bài học tối ưu join trong mô hình HANA Cloud và lưu ý về đề xuất cardinality tại một thời điểm.

Các phép tính, bảng chứng từ, biến thể và tiêu chí nghiệm thu trong bài là bài tập tự xây dựng. Tài liệu SAP cung cấp ngữ nghĩa SQL và điều kiện tối ưu; không được diễn giải chúng thành xác nhận rằng fixture đã được thực thi trên tenant hoặc rằng nguồn triển khai cụ thể đã được SAP chứng nhận cho cách truy cập bất kỳ.
