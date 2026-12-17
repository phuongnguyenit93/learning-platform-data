# Xử lý giá trị rỗng, kiểu số và độ chính xác khi tổng hợp

> **Trọng tâm bài học:** Kiểm chứng tổng tiền HANA bằng cả số tiền, số dòng có giá trị, số dòng thiếu và trạng thái công bố, thay vì chỉ nhìn một ô tổng. **Nguyên tắc cốt lõi:** Giữ nguyên dấu vết của giá trị thiếu, chọn miền số đủ lớn trước khi tính và chốt cấp cùng chế độ làm tròn trước khi đối chiếu với chứng từ SAP.

## Mục tiêu học tập

- Phân biệt `NULL`, chuỗi trống, số không, nhóm toàn thiếu và nhóm không có dòng.
- Chọn kiểu số đầu vào, kiểu trung gian và kiểu đầu ra theo giới hạn nghiệp vụ.
- Giải thích chênh lệch do ép kiểu, làm tròn hoặc thay thế giá trị thiếu.
- Viết truy vấn đọc để đồng thời trả tổng tiền và chỉ báo tính đầy đủ.
- Đặt kiểm thử đối chiếu giữa kết quả HANA, mô hình trung gian và báo cáo tiêu thụ.

## 1. Một tổng đúng phải có cả giá trị và bằng chứng

Trong báo cáo SAP, con số `0` có thể là giao dịch bằng không, các bút toán bù trừ nhau hoặc một giá trị thay thế đã che mất dữ liệu thiếu. Con số `180.01` cũng chưa đủ để kết luận báo cáo đúng: cần biết đã cộng bao nhiêu dòng, bỏ qua dòng nào, dùng loại tiền nào và làm tròn ở cấp nào.

Bài này tập trung vào các phép tổng hợp trên SAP HANA trong chuỗi dữ liệu từ chứng từ SAP đến mô hình phân tích và báo cáo. Một bộ kết quả đủ điều kiện đối chiếu phải mang theo cả giá trị và bằng chứng kiểm soát; phần mục tiêu học tập ở đầu bài là các khả năng cần chứng minh bằng fixture.

**Phạm vi thực hành:** toàn bộ dữ liệu dưới đây là dữ liệu tổng hợp phục vụ học tập, không phải bảng hay chứng từ thật. Các đoạn SQL chỉ dùng `SELECT`, CTE và `DUMMY`, không tạo bảng, không ghi hoặc sửa dữ liệu. Kết quả là giá trị kỳ vọng được tính từ fixture, **không phải bằng chứng đã chạy trên một tenant HANA**. Khi thử trong môi trường được phép, cần ghi rõ phiên bản HANA, truy vấn và kết quả thực tế.

Tham chiếu chính là SAP HANA SQL Reference cho HANA Platform 2.0 SPS 08 và SAP HANA Cloud SQL Reference, với các trang có phiên bản được nêu trong phần tài liệu. Không lấy quy tắc của SAP HANA Data Lake, ABAP hay công thức trên giao diện để mặc nhiên thay cho ngữ nghĩa HANA SQL.

### 1.1. Luồng kiểm soát từ dòng chứng từ đến tổng được duyệt

```mermaid
flowchart TD
    A["Dòng chứng từ và phạm vi đã được phép"] --> B["Kiểm tra khóa, số dòng, currency và số tiền thiếu"]
    B --> C{"Khóa và phạm vi hợp lệ?"}
    C -->|Không| X["Dừng công bố và lập phiếu ngoại lệ"]
    C -->|Có| D["Chọn DECIMAL hoặc BIGINT đủ miền trước tổng hợp"]
    D --> E["Cộng phần đã biết theo COMPANY và CURRENCY"]
    E --> F["Giữ LINE_COUNT, KNOWN_COUNT và MISSING_COUNT"]
    F --> G{"Mọi dòng của nhóm có số tiền?"}
    G -->|Không| H["Tổng duyệt NULL; giữ tổng phần biết và cờ thiếu"]
    G -->|Có| I["Làm tròn đúng cấp và chế độ đã chốt"]
    H --> J["Đối chiếu metadata và trạng thái tại lớp tiêu thụ"]
    I --> J
    J --> K{"Khớp hợp đồng và bằng chứng?"}
    K -->|Không| X
    K -->|Có| L["Công bố nhóm đủ điều kiện; lưu truy vấn và bằng chứng"]
```

Nhánh thiếu tiền vẫn có thể cho ra tổng phần đã biết, nhưng không được nhập nhằng với tổng duyệt. Nhánh sai khóa hoặc sai phạm vi phải dừng sớm: thay kiểu số hay làm tròn không sửa được tập chứng từ sai.

## 2. “Rỗng” không phải một trạng thái duy nhất

### 2.1. Phân loại trước khi sửa dữ liệu

| Trạng thái | Ví dụ | Ý nghĩa phải xác minh | Cách xử lý phù hợp |
|---|---|---|---|
| Giá trị 0 hợp lệ | `AMOUNT = 0.000` | Đã biết số tiền và giá trị là không | Giữ nguyên, tính vào số dòng đã có tiền |
| Giá trị số bị thiếu | `AMOUNT IS NULL` | Chưa biết, không áp dụng hoặc lỗi luồng dữ liệu | Giữ dấu thiếu và mã nguyên nhân; không tự đổi thành 0 |
| Chuỗi dài bằng không | `RAW_AMOUNT = ''` | Trường văn bản chưa được điền | Phân loại ở lớp tiếp nhận, chưa coi là số |
| Chuỗi chỉ có khoảng trắng | `RAW_AMOUNT = '   '` | Có ký tự nhưng thiếu thông tin có ích | Chuẩn hóa theo hợp đồng nguồn và giữ dấu vết |
| Văn bản không chuyển đổi được | `RAW_AMOUNT = '12x.50'` | Dữ liệu sai định dạng | Tách lỗi chuyển đổi, không gán số 0 |
| Không có dòng chứng từ | Không có bản ghi của công ty/kỳ | Có thể không phát sinh, chưa tải hoặc bị lọc quyền | Kiểm tra phạm vi và độ đầy đủ của lần tải trước khi kết luận |
| Thiếu kết quả ghép | Không tìm thấy bản ghi phía phải của `LEFT JOIN` | Có thể thiếu bảng tra hoặc sai khóa ghép | Dùng khóa phía phải để phân biệt với một giá trị đo thật sự bị thiếu |

`NULL` biểu thị sự vắng mặt của giá trị, không phải một giá trị tiền. Khi kiểm tra thiếu, dùng `IS NULL` hoặc `IS NOT NULL`, không dùng `= NULL`. Một điều kiện so sánh thông thường với toán hạng `NULL` không trở thành `TRUE`; vì thế bộ lọc có thể loại dòng mà người viết không chủ ý loại. Xem [Data Types của HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/data-types).

Với `RAW_AMOUNT` dạng văn bản, chỉ có thể thống nhất quy tắc đổi chuỗi trống/khoảng trắng thành trạng thái thiếu sau khi hiểu nguồn. Không xóa dấu chấm, dấu phẩy hoặc ký hiệu âm một cách máy móc: `'1,234'` có thể mang ý nghĩa khác nhau theo định dạng nguồn. Một bản ghi cần lưu riêng giá trị gốc, kết quả chuyển đổi và lý do bị loại.

**Không coi một nhánh `CASE` là bảo đảm an toàn để ép kiểu một chuỗi sai.** SAP nêu rõ thứ tự đánh giá các biểu thức có thể gây lỗi trong `CASE` không được bảo đảm theo cách người viết nhìn thấy. Vì vậy, không dùng mẫu “nếu trông giống số thì `CAST`, ngược lại 0” làm cơ chế kiểm soát lỗi chuyển đổi. Hãy dùng luồng kiểm tra/chuyển đổi được hỗ trợ trong môi trường thực tế, có đầu ra lỗi riêng. Các fixture trong bài đã có kiểu số hợp lệ và không cần mẹo bảo vệ đó. Xem [Expressions, phần Case Expressions](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20a4389775191014b5a6bf2ccc0df2ed.html).

### 2.2. Tổng hợp không tự chứng minh tính đầy đủ

Cần phân biệt `COUNT(*)` và `COUNT(AMOUNT)`. Biểu thức thứ nhất đếm dòng; biểu thức thứ hai chỉ đếm giá trị tiền khác `NULL`. Vì thế:

`missing_amount_count = COUNT(*) - COUNT(AMOUNT)`

Công thức này áp dụng khi mỗi dòng đầu vào chính là một dòng chứng từ cần kiểm tra. Sau `LEFT JOIN`, một dòng mở rộng do không có bản ghi phía phải vẫn làm `COUNT(*)` tăng; lúc đó cần đếm khóa chứng từ phía phải, không dùng `COUNT(*)` như thể đã có giao dịch. Xem [COUNT Function (Aggregate), HANA Platform 2.0 SPS 08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html).

Trong các kiểm thử HANA SQL ở bài này, `SUM(AMOUNT)` cộng các giá trị đã có; nhóm chỉ chứa `NULL` cho tổng `NULL`. Với tổng hợp vô hướng, không có `GROUP BY`, tập đầu vào rỗng vẫn cho một dòng kết quả: số đếm bằng 0 và tổng bằng `NULL`. Có `GROUP BY` trên đầu vào rỗng thì không hình thành nhóm, nên không có dòng kết quả. Đây là các ca cần chạy xác nhận riêng, không suy từ một ô trống trên báo cáo. Tài liệu [SUM Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate) là điểm tham chiếu của phép tổng; tài liệu SAP về [aggregate trong CDS view entity](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/ABENCDS_AGGREGATE_FUNCTIONS_V2.html) cũng nêu việc các giá trị null không tham gia tính, nhưng các kiểu trả về của CDS không được dùng thay cho bảng kiểu của HANA SQL.

Đổi `NULL` thành 0 là **một quyết định nghiệp vụ**, không chỉ là cách làm ô báo cáo đẹp hơn. Nếu một khoản chiết khấu không áp dụng được quy định bằng 0, có thể tạo trường đã chuẩn hóa theo quy tắc đó. Nếu số tiền chứng từ bị thiếu do lỗi tải, thay bằng 0 sẽ biến lỗi thành doanh thu thấp hơn mà không báo động.

## 3. Chọn kiểu số bằng giới hạn, không bằng số chữ số đang hiển thị

### 3.1. Kiểu số không đồng nghĩa với định dạng

| Nhu cầu | Lựa chọn nên xem xét | Điểm cần kiểm tra |
|---|---|---|
| Số lượng nguyên, số đếm | `INTEGER` hoặc `BIGINT` theo giới hạn | Tổng có thể vượt giới hạn dù từng dòng vẫn hợp lệ |
| Số tiền cần đối chiếu theo đơn vị thập phân | `DECIMAL(p,s)` khai báo rõ | Cần đủ chữ số phần nguyên và phần lẻ ở mọi bước |
| Đo lường hoặc tính toán chấp nhận sai số gần đúng | `REAL` hoặc `DOUBLE` khi hợp đồng cho phép | Không dùng phép bằng tuyệt đối làm kiểm tra số học gần đúng |
| Mã tài khoản, mã chứng từ có số 0 đầu | Kiểu ký tự | Đây là mã định danh, không phải số để tổng hợp |

Với `DECIMAL(p,s)`, `p` là tổng số chữ số, `s` là số chữ số sau dấu thập phân; phần nguyên có `p-s` chữ số. `DECIMAL(15,3)` có 12 chữ số phần nguyên. HANA hỗ trợ precision tối đa 38 cho kiểu fixed-point này. Viết `DECIMAL` không kèm `p,s` không có cùng ý nghĩa với một kiểu tiền fixed-point đã được chốt. `REAL` và `DOUBLE` dùng biểu diễn nhị phân, nên những số thập phân như 0.1 không nhất thiết được biểu diễn chính xác. Xem [Numeric Data Types, HANA Platform](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/4ee2f261e9c44003807d08ccc2e249ac.html).

Các chữ số bị mất ở một bước trước không thể được khôi phục bằng cách đổi sang `DECIMAL` ở cuối. Tương tự, hiển thị hai chữ số thập phân không bảo đảm mô hình đang tính bằng hai chữ số, cũng không bảo đảm nguồn chỉ có hai chữ số.

### 3.2. Kiểm tra kiểu của phép tổng, không chỉ kiểu cột

Các quy tắc sau được chốt theo **HANA Platform 2.0 SPS 08**, bảng `SUM` trong mục Expressions và trang SUM của cùng bộ SQL Reference; không coi đây là bảo đảm kiểu trả về bất biến cho mọi phiên bản HANA Cloud:

- `SUM(INTEGER)` trả `INTEGER`, không tự coi đó là `BIGINT`.
- Với đầu vào `DECIMAL(p,s)`, scale được giữ; precision kết quả đi theo các ngưỡng 18, 28 hoặc 38 tương ứng với `p ≤ 18`, `18 < p ≤ 28` và `28 < p ≤ 38`.
- Vì vậy, `SUM` của `DECIMAL(15,3)` có kiểu `DECIMAL(18,3)` trong phạm vi tham chiếu này, không phải mặc định `DECIMAL(38,3)`.

Cần kiểm tra lại metadata kết quả trên phiên bản triển khai, nhất là khi biểu thức đầu vào đã có phép nhân, phép chia, `CASE` hoặc phép chuyển kiểu. Xem [SUM Function (Aggregate), HANA Platform 2.0 SPS 08](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/03958a1eb0ad4950b00dedd8fdda475a.html?version=2.0.08) và [Expressions, bảng Result type of numeric aggregate expressions](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20a4389775191014b5a6bf2ccc0df2ed.html?version=2.0.08).

Ví dụ đọc an toàn để cộng hai số nguyên lớn:

```sql
WITH X AS (
    SELECT CAST(1500000000 AS INTEGER) AS N FROM DUMMY
    UNION ALL
    SELECT CAST(1500000000 AS INTEGER) FROM DUMMY
)
SELECT SUM(CAST(N AS BIGINT)) AS TOTAL_N
FROM X;
```

Giá trị kỳ vọng là `3000000000`, vượt mức tối đa `2147483647` của `INTEGER`. Ép **đầu vào** sang `BIGINT` giải quyết giới hạn của phép tổng ở ví dụ này. Mẫu `CAST(SUM(N) AS BIGINT)` không bảo vệ được một `SUM(N)` đã vượt giới hạn bên trong. `BIGINT` vẫn có giới hạn, không phải số nguyên vô hạn.

### 3.3. Lập ngân sách chữ số

Giả sử hợp đồng phân tích quy định:

- Mỗi dòng tiền có trị tuyệt đối nhỏ hơn `10^12` và tối đa 3 chữ số thập phân.
- Một nhóm có tối đa `10^7` dòng.
- Mọi dòng trong nhóm đã cùng loại tiền và cùng phạm vi nghiệp vụ.

Khi đó, cận bảo thủ cho trị tuyệt đối tổng là nhỏ hơn `10^19`, dựa trên tổng trị tuyệt đối các dòng. Cần ít nhất 19 chữ số phần nguyên và 3 chữ số phần lẻ, tức tối thiểu 22 chữ số tổng cộng theo cận này. Chọn đầu vào tổng hợp `DECIMAL(28,3)` cho phép 25 chữ số phần nguyên, có phần dự phòng. Phải kiểm thử cả kiểu đầu ra của view, connector và công cụ tiêu thụ, không chỉ biểu thức SQL.

Đây là ví dụ thiết kế, không phải khuyến nghị áp dụng `DECIMAL(28,3)` cho mọi chỉ tiêu SAP. Nếu có nhân tỷ giá, giá thành, phân bổ hoặc chia tỷ lệ, cần lập thêm cận cho **biểu thức trung gian**. Một `CAST` bao quanh kết quả phép nhân không cứu được phép nhân đã mất phần lẻ hoặc vượt giới hạn trước đó. Không dựa vào việc số dương và số âm tình cờ triệt tiêu để cho rằng không thể có vấn đề về miền giá trị.

## 4. Làm tròn là một phần của định nghĩa chỉ tiêu

### 4.1. Chốt cả thời điểm và quy tắc

Hai quy tắc sau không tương đương:

- **Theo dòng:** làm tròn từng khoản rồi mới cộng.
- **Theo nhóm:** cộng giá trị đầy đủ trước, sau đó làm tròn tổng.

Với hai dòng `100.005` và quy tắc `ROUND_HALF_UP` đến 2 chữ số:

| Cách tính | Phép tính bằng số thập phân | Kết quả |
|---|---|---:|
| Làm tròn từng dòng | `100.01 + 100.01` | 200.02 |
| Cộng rồi làm tròn | `ROUND(200.010, 2)` | 200.01 |

Không có kết quả nào tự động là “số đúng theo SAP” khi chưa biết chỉ tiêu đang đối chiếu là giá trị dòng đã hạch toán hay kết quả tính toán ở cấp nhóm. Nếu chứng từ nguồn đã chốt từng dòng ở mức cent, báo cáo phải đối chiếu với giá trị đã chốt đó; không tự tái tạo số tiền từ một công thức chi tiết khác rồi đổi cấp làm tròn.

SAP HANA có nhiều chế độ `ROUND`. Trong bài, `ROUND_HALF_UP` được ghi rõ để xử lý điểm giữa theo hướng ra xa số không; chẳng hạn `1.005 → 1.01` và `-1.005 → -1.01` ở 2 chữ số. Với `ROUND_HALF_EVEN`, `1.005 → 1.00`. Không đổi chế độ chỉ để làm mất chênh lệch đối chiếu. Xem [ROUND Function (Numeric), HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=en-US) và [HANA SQL and System Views Reference, phần ROUND](https://help.sap.com/doc/9b40bf74f8644b898fb07dabdd2a36ad/1.0.12/en-US/SAP_HANA_SQL_and_System_Views_Reference_en.pdf#page=82).

### 4.2. Ép scale không thay cho làm tròn

`TO_DECIMAL` chuyển kiểu; khi bỏ bớt chữ số phần lẻ, không nên coi đó là yêu cầu làm tròn thương mại. Tài liệu SAP minh họa việc cắt phần lẻ khi chuyển đổi. Muốn làm tròn theo hợp đồng, hãy viết bước `ROUND` tường minh trước khi chuyển sang kiểu đầu ra hẹp hơn. Xem [TO_DECIMAL Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/to-decimal-function-data-type-conversion).

```sql
SELECT
    TO_DECIMAL(
        CAST('123.459' AS DECIMAL(12,3)), 12, 2
    ) AS CONVERT_ONLY,
    TO_DECIMAL(
        ROUND(
            CAST('123.459' AS DECIMAL(12,3)),
            2,
            ROUND_HALF_UP
        ),
        12,
        2
    ) AS EXPLICIT_ROUND
FROM DUMMY;
```

Giá trị kỳ vọng tương ứng là `123.45` và `123.46`. Các giá trị chuỗi ở đây là hằng số hợp lệ do bài cung cấp, không phải văn bản nhập tự do.

Cũng tránh làm tròn nhiều lần: theo quy tắc half-up, `1.0049` làm tròn thẳng đến 2 chữ số là `1.00`; làm tròn đến 3 chữ số thành `1.005` rồi tiếp tục đến 2 chữ số lại thành `1.01`. Vì vậy, cần ghi rõ nơi nào chỉ định dạng hiển thị, nơi nào thực sự thay đổi giá trị số.

## 5. Sản phẩm mẫu: báo cáo có số nhưng chưa đủ điều kiện công bố

### 5.1. Hợp đồng của fixture

Một lần tải giả lập có 8 dòng, mỗi `LINE_ID` là một dòng chứng từ duy nhất, không có bản sao. Mỗi dòng có công ty, loại tiền và số tiền đã mang dấu. Bài không giả lập cấu trúc bảng SAP chuẩn, không suy luận thêm quy tắc đảo dấu.

Các giả định của **riêng fixture**:

1. Dữ liệu thuộc cùng kỳ báo cáo và cùng phạm vi đã được cấp quyền.
2. `AMOUNT` có kiểu `DECIMAL(15,3)`; `NULL` là số tiền bị thiếu do chất lượng dữ liệu, không phải “không áp dụng”.
3. Nhóm báo cáo là `COMPANY, CURRENCY`. Không cộng USD với EUR.
4. Số tiền tính toán được cộng ở độ chính xác 3 chữ số, sau đó half-up đến 2 chữ số ở cấp nhóm.
5. Chỉ công bố tổng được duyệt nếu mọi dòng của nhóm đều có số tiền; được phép hiển thị tổng phần đã biết kèm nhãn chưa đầy đủ.
6. Hai chữ số đầu ra là quy ước của fixture USD/EUR này, không phải quy tắc chung cho mọi loại tiền hoặc mọi trường tiền trong SAP.

| LINE_ID | COMPANY | CURRENCY | AMOUNT |
|---|---|---|---:|
| L01 | C100 | USD | 100.005 |
| L02 | C100 | USD | 100.005 |
| L03 | C100 | USD | -20.000 |
| L04 | C100 | USD | `NULL` |
| L05 | C200 | USD | `NULL` |
| L06 | C200 | USD | `NULL` |
| L07 | C300 | USD | 0.000 |
| L08 | C100 | EUR | 50.000 |

Dòng L01 và L02 có cùng số tiền nhưng là hai dòng hợp lệ. `SUM(DISTINCT AMOUNT)` không phải cách khử trùng chứng từ: nó sẽ loại một giá trị tiền bằng nhau dù khóa khác nhau. Khi cần loại bản sao, phải có quy tắc theo khóa và phiên bản dữ liệu, không theo sự bằng nhau của measure.

### 5.2. Truy vấn trả cả tổng và cờ chất lượng

Chạy nguyên khối sau trong công cụ SQL được cấp phép, không cần tạo đối tượng dữ liệu:

```sql
WITH F AS (
    SELECT 'L01' AS LINE_ID, 'C100' AS COMPANY,
           'USD' AS CURRENCY,
           CAST('100.005' AS DECIMAL(15,3)) AS AMOUNT
    FROM DUMMY
    UNION ALL
    SELECT 'L02', 'C100', 'USD',
           CAST('100.005' AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L03', 'C100', 'USD',
           CAST('-20.000' AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L04', 'C100', 'USD',
           CAST(NULL AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L05', 'C200', 'USD',
           CAST(NULL AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L06', 'C200', 'USD',
           CAST(NULL AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L07', 'C300', 'USD',
           CAST('0.000' AS DECIMAL(15,3)) FROM DUMMY
    UNION ALL
    SELECT 'L08', 'C100', 'EUR',
           CAST('50.000' AS DECIMAL(15,3)) FROM DUMMY
),
G AS (
    SELECT
        COMPANY,
        CURRENCY,
        COUNT(*) AS LINE_COUNT,
        COUNT(AMOUNT) AS KNOWN_AMOUNT_COUNT,
        COUNT(*) - COUNT(AMOUNT) AS MISSING_AMOUNT_COUNT,
        SUM(CAST(AMOUNT AS DECIMAL(28,3))) AS KNOWN_AMOUNT_RAW
    FROM F
    GROUP BY COMPANY, CURRENCY
)
SELECT
    COMPANY,
    CURRENCY,
    LINE_COUNT,
    KNOWN_AMOUNT_COUNT,
    MISSING_AMOUNT_COUNT,
    KNOWN_AMOUNT_RAW,
    CAST(
        ROUND(KNOWN_AMOUNT_RAW, 2, ROUND_HALF_UP)
        AS DECIMAL(28,2)
    ) AS KNOWN_AMOUNT_ROUNDED,
    CASE
        WHEN MISSING_AMOUNT_COUNT = 0 THEN
            CAST(
                ROUND(KNOWN_AMOUNT_RAW, 2, ROUND_HALF_UP)
                AS DECIMAL(28,2)
            )
        ELSE CAST(NULL AS DECIMAL(28,2))
    END AS APPROVED_TOTAL,
    CASE
        WHEN KNOWN_AMOUNT_COUNT = 0 THEN 'ALL_MISSING'
        WHEN MISSING_AMOUNT_COUNT > 0 THEN 'INCOMPLETE'
        ELSE 'COMPLETE'
    END AS DATA_STATE
FROM G
ORDER BY COMPANY, CURRENCY;
```

Bảng kết quả kỳ vọng theo giá trị số, không bắt buộc giống cách client định dạng số:

| COMPANY | CURRENCY | LINE_COUNT | KNOWN_AMOUNT_COUNT | MISSING_AMOUNT_COUNT | KNOWN_AMOUNT_RAW | KNOWN_AMOUNT_ROUNDED | APPROVED_TOTAL | DATA_STATE |
|---|---|---:|---:|---:|---:|---:|---:|---|
| C100 | EUR | 1 | 1 | 0 | 50.000 | 50.00 | 50.00 | COMPLETE |
| C100 | USD | 4 | 3 | 1 | 180.010 | 180.01 | `NULL` | INCOMPLETE |
| C200 | USD | 2 | 0 | 2 | `NULL` | `NULL` | `NULL` | ALL_MISSING |
| C300 | USD | 1 | 1 | 0 | 0.000 | 0.00 | 0.00 | COMPLETE |

Có 8 dòng nguồn, 5 dòng có số tiền và 3 dòng thiếu. Các tổng theo nhóm bảo toàn các số đếm này. **Không tạo grand total tiền xuyên cả bảng**, vì có hai loại tiền và còn các nhóm thiếu. C100/USD có tổng phần đã biết `100.005 + 100.005 - 20.000 = 180.010`; đây không phải tổng đầy đủ của 4 dòng.

Hai trường tổng được tách riêng có chủ đích:

- `KNOWN_AMOUNT_ROUNDED` phục vụ điều tra phần dữ liệu đã biết.
- `APPROVED_TOTAL` tuân thủ chính sách công bố của fixture.
- `DATA_STATE` phải đi cùng giá trị đo đến lớp tiêu thụ; không giấu nó trong một tooltip chỉ người xây báo cáo mới biết.

C100/EUR có trạng thái `COMPLETE` chỉ trong phạm vi fixture và các kiểm tra đã nêu. Trong hệ thống thực, số đếm không thiếu tiền chưa chứng minh rằng lần tải đã lấy đủ chứng từ, không trùng khóa hoặc không sai quyền truy cập.

### 5.3. Quyết định thiết kế, ngoại lệ và nghiệm thu đầu-cuối

Sản phẩm của case là bộ truy vấn tự chứa ở mục 5.2, bảng kỳ vọng bốn nhóm và quyết định công bố theo từng nhóm. Người học đối chiếu chúng với bộ bằng chứng ở mục 7 trước khi đưa measure sang lớp báo cáo. Bốn quyết định thiết kế quan trọng là:

1. **Một dòng theo LINE_ID, không theo giá trị tiền.** L01 và L02 cùng 100.005 nhưng khác khóa, nên cả hai phải được giữ. Quyết định này chặn cách sửa sai bằng `SUM(DISTINCT AMOUNT)` và tạo đường truy ngược từ tổng về chứng từ.
2. **Nhóm theo cả COMPANY và CURRENCY.** Hai nhóm C100/USD và C100/EUR có cùng công ty nhưng khác đơn vị tiền, nên không được cộng thành một số. Quyết định này giữ đúng ý nghĩa và khóa của output, thay vì trông chờ nhãn currency ở UI.
3. **Mở rộng kiểu trước SUM và làm tròn đúng một lần.** `SUM(CAST(AMOUNT AS DECIMAL(28,3)))` giữ ba chữ số nguồn; chỉ sau tổng mới half-up đến hai chữ số theo hợp đồng fixture. Việc chọn 28 không phải mặc định cho mọi dữ liệu: cận ở mục 3.3 và metadata đầu ra phải được kiểm chứng riêng.
4. **Tách giá trị quan sát với quyền công bố.** `KNOWN_AMOUNT_RAW` và `KNOWN_AMOUNT_ROUNDED` phục vụ điều tra; `APPROVED_TOTAL` chỉ có số khi không còn dòng thiếu. Giữ `DATA_STATE` cùng measure ngăn báo cáo biến một tổng chưa đủ thành doanh thu đã duyệt.

**Nhánh ngoại lệ:** C200/USD có hai dòng nhưng toàn bộ số tiền thiếu, nên cả tổng thô lẫn tổng duyệt vẫn là `NULL`, trạng thái `ALL_MISSING`. C300/USD có một dòng 0 thật, nên `APPROVED_TOTAL=0.00` và `COMPLETE`. Một công ty không có dòng không tự sinh thêm nhóm trong truy vấn này; muốn hiện danh mục công ty đầy đủ phải thiết kế `LEFT JOIN` và đếm khóa chứng từ như mục 6.2, không giả lập một giao dịch thiếu tiền.

| Điều kiện đầu vào (Given) | Xử lý (When) | Kết quả bắt buộc (Then) |
|---|---|---|
| Fixture gốc, C100/USD có L04 thiếu tiền | Tổng hợp và áp dụng cổng công bố | 4 dòng, 3 có tiền, 1 thiếu; phần biết 180.01; tổng duyệt `NULL`; `INCOMPLETE` |
| Fixture gốc, C300/USD có một số tiền 0.000 hợp lệ | Tổng hợp cùng quy tắc | 1 dòng, 1 có tiền, 0 thiếu; tổng duyệt 0.00; `COMPLETE` |
| Biến thể độc lập: L04 được sửa có căn cứ thành 10.000, các dòng khác giữ nguyên | Chạy lại đúng phạm vi và kiểm tra tính đầy đủ | Riêng C100/USD có 4 giá trị tiền, tổng thô 190.010, tổng duyệt 190.01; các nhóm khác không đổi |
| Biến thể độc lập: số tiền của L04 vẫn chưa biết nhưng UI đề nghị thay bằng 0 | Kiểm tra hợp đồng công bố | Từ chối thay đổi measure; giữ `NULL`, cờ thiếu và phiếu điều tra L04 |

Không áp dụng đồng thời hai biến thể trong bảng. Khi có kết quả runtime, phiếu nghiệm thu ghi phiên bản HANA, snapshot, bộ lọc, truy vấn, metadata quan sát, bảng thực tế, chênh lệch so với kỳ vọng và người xác nhận nghiệp vụ. Khi chưa có tenant được phép, chỉ đánh dấu phần tính toán fixture là đã kiểm tra; phần runtime vẫn chờ xác nhận.

## 6. Kiểm chứng riêng các góc khuất của NULL và số không

### 6.1. COALESCE trước và sau SUM giải những việc khác nhau

`COALESCE` trả biểu thức khác `NULL` đầu tiên trong danh sách; các biểu thức phải so sánh được về kiểu. Nó không tự biết lý do dữ liệu thiếu. Xem [COALESCE Function, HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/coalesce-function-miscellaneous).

Với một tập đầu vào, so sánh ba biểu thức:

| Dữ liệu đầu vào | `SUM(A)` | `SUM(COALESCE(A, 0))` | `COALESCE(SUM(A), 0)` |
|---|---:|---:|---:|
| 10, `NULL` | 10 | 10 | 10 |
| `NULL`, `NULL` | `NULL` | 0 | 0 |
| 0 | 0 | 0 | 0 |
| Không dòng, tổng hợp vô hướng | `NULL` | `NULL` | 0 |

Để kiểm tra dòng cuối bằng truy vấn tự chứa:

```sql
WITH X AS (
    SELECT CAST(NULL AS DECIMAL(15,3)) AS A
    FROM DUMMY
    WHERE 1 = 0
)
SELECT
    COUNT(*) AS ROW_COUNT,
    COUNT(A) AS VALUE_COUNT,
    SUM(A) AS RAW_SUM,
    SUM(COALESCE(A, CAST(0 AS DECIMAL(15,3)))) AS ROW_DEFAULT_SUM,
    COALESCE(SUM(A), CAST(0 AS DECIMAL(18,3))) AS FINAL_DEFAULT_SUM
FROM X;
```

Kỳ vọng: `ROW_COUNT=0`, `VALUE_COUNT=0`, hai tổng đầu là `NULL`, tổng cuối là `0`. Để kiểm tra trường hợp toàn thiếu, bỏ `WHERE 1 = 0`; lúc đó có 1 dòng và `ROW_DEFAULT_SUM=0`. Không gắn `GROUP BY` rồi mong vẫn nhận được một dòng của nhóm không tồn tại.

Bảng trên giải thích tại sao chỉ nhìn tổng bằng 0 không thể phân biệt ba trạng thái: chưa có dữ liệu, dữ liệu toàn thiếu và dữ liệu thật sự bằng không. Nếu UI cần hiển thị dấu gạch cho dữ liệu thiếu, hãy thực hiện ở lớp hiển thị, không thay đổi measure thành số 0 trong dữ liệu nền.

Việc thay thiếu thành 0 còn ảnh hưởng mẫu số của chỉ tiêu khác. Với `10, NULL`, trung bình của các giá trị đã biết là 10; trung bình sau khi thay thiếu bằng 0 là 5. Phải nêu rõ mẫu số đang là số dòng nghiệp vụ hay số giá trị đã quan sát, không truyền một quy tắc thay thế của `SUM` sang mọi phép tổng hợp.

### 6.2. NULL phát sinh từ LEFT JOIN không chứng minh số tiền nguồn bị thiếu

Giả sử đã có một bảng danh mục công ty và ghép trái sang chứng từ. Với một công ty không có dòng khớp:

- `COUNT(*)` sau ghép có thể là 1 do dòng mở rộng.
- `COUNT(F.LINE_ID)` bằng 0 nếu khóa chứng từ phía phải vốn không `NULL`.
- `COUNT(F.AMOUNT)` bằng 0.
- Không thể kết luận có 1 chứng từ thiếu số tiền từ `COUNT(*) - COUNT(F.AMOUNT)`.

Muốn đếm số tiền thiếu của các chứng từ **thực sự tồn tại**, dùng `COUNT(F.LINE_ID) - COUNT(F.AMOUNT)` trong điều kiện đã xác nhận khóa phía phải không thiếu và phép ghép không nhân bản dòng. Nếu muốn phân biệt cả thiếu bảng tra lẫn thiếu số tiền nguồn, cần giữ hai cờ khác nhau. Chỉnh `COALESCE` không thể sửa được một phép ghép sai khóa.

## 7. Đối chiếu số liệu từ nguồn đến báo cáo

### 7.1. Bộ bằng chứng tối thiểu

Khi kết quả HANA được đưa qua CDS, SAP Datasphere, BW/4HANA hoặc SAP Analytics Cloud, không chỉ chụp ảnh tổng cuối. Với từng điểm kiểm soát liên quan, cần ghi:

| Nội dung | Bằng chứng cần lưu |
|---|---|
| Phạm vi | Công ty, kỳ, loại tiền, bộ lọc, người/role kiểm thử, thời điểm hoặc snapshot dữ liệu |
| Mức hạt | Khóa dòng chứng từ hoặc khóa nhóm, quy tắc khử trùng và xử lý hủy/đảo |
| Tính đầy đủ | Số dòng, số giá trị có tiền, số thiếu, số lỗi chuyển đổi, trạng thái lần tải |
| Kiểu số | Precision/scale cột vào, biểu thức trung gian, cột ra và metadata tại điểm tiêu thụ |
| Ngữ nghĩa | Tiền có dấu, currency/unit, cấp tổng hợp, cấp và chế độ làm tròn |
| Giá trị | Tổng đầy đủ chưa làm tròn nếu có, tổng hiển thị, tổng được duyệt và chênh lệch |
| Ngoại lệ | Khóa bị ảnh hưởng, lý do, người xử lý và điều kiện mở lại công bố |

Bảng này là thiết kế kiểm soát cho bài học, không khẳng định mọi connector đều giữ hoặc làm mất cùng một kiểu số. Hãy kiểm tra mapping của đường kết nối thực tế. Nếu báo cáo thiếu dòng do phân quyền, xử lý trong đúng phạm vi quyền đã cấp; không dùng tài khoản rộng hơn để làm tổng “khớp” rồi công bố cho người không có quyền xem phần dữ liệu đó.

### 7.2. Tìm nguyên nhân theo thứ tự có thể chứng minh

1. **Khớp phạm vi và snapshot.** Hai lần tải khác nhau hoặc hai bộ quyền khác nhau chưa phải cùng một tập đối chiếu.
2. **Khớp khóa và số dòng.** Tìm mất dòng, nhân dòng do join, bản sao và phiên bản chứng từ.
3. **Khớp số thiếu/lỗi.** Một tổng phần đã biết có thể trông hợp lý dù còn thiếu.
4. **Khớp loại tiền và đơn vị.** Chưa cùng currency/unit thì chưa có một tổng có nghĩa để so.
5. **Khớp kiểu và biểu thức.** Tìm chỗ bị đưa qua kiểu gần đúng hoặc scale bị thu hẹp.
6. **Khớp cấp làm tròn.** Tính riêng chênh lệch do theo dòng so với theo nhóm.
7. **Sau cùng mới khớp định dạng hiển thị.** Hai ô giống nhau không chứng minh giá trị nền giống nhau.

Với chỉ tiêu tiền fixed-point đã thống nhất quy tắc, fixture này yêu cầu chênh lệch chính xác bằng 0 ở đúng scale đối chiếu. Không tự cho dung sai `0.01` để bỏ qua một lần làm tròn sai. Với một chỉ tiêu gần đúng được phép, có thể định nghĩa tiêu chí riêng dạng `|actual - expected| ≤ max(epsilon_abs, epsilon_rel × |expected|)`; hai epsilon phải được chốt theo ý nghĩa nghiệp vụ, đơn vị và cận sai số, không dùng để che lỗi dữ liệu thiếu.

## Lỗi thường gặp và cách sửa

| Cách làm sai / biểu hiện | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Đổi mọi `NULL` thành 0 trước tổng rồi hiển thị nhóm đầy đủ | Mất dấu thiếu; C100/USD trông có tổng hợp lệ dù L04 chưa biết | Giữ tiền gốc, số thiếu và cờ chất lượng; chỉ cho tổng duyệt có số khi thỏa hợp đồng |
| Dùng `COUNT(*)` sau ghép trái để đếm chứng từ có thật | Dòng mở rộng vẫn bị đếm; công ty không giao dịch bị báo thành một dòng thiếu tiền | Xác nhận khóa phía phải không null và ghép không nhân dòng, rồi dùng `COUNT(F.LINE_ID)`; đếm thiếu bằng chênh với `COUNT(F.AMOUNT)` |
| Dùng `SUM(DISTINCT AMOUNT)` để xóa trùng | So giá trị thay vì khóa làm mất L02 hợp lệ, phần biết C100/USD chỉ còn 80.005 | Giữ hai khóa L01/L02; nếu có bản sao thật thì áp dụng quy tắc khóa và phiên bản trước tổng hợp |
| Chỉ viết `CAST(SUM(N) AS BIGINT)` khi tổng số nguyên quá lớn | SUM bên trong vẫn có thể dùng miền INTEGER trên phiên bản tham chiếu và vượt giới hạn trước CAST | Đổi thành `SUM(CAST(N AS BIGINT))`, chứng minh cận tổng và kiểm tra metadata thực tế |
| Thu hẹp scale bằng TO_DECIMAL rồi gọi đó là làm tròn | Chữ số bị cắt; 123.459 thành 123.45 thay vì 123.46 theo hợp đồng half-up | Gọi `ROUND` tường minh đúng cấp/chế độ trước khi chuyển kiểu; thử số âm và điểm giữa |
| Làm tròn từng tầng để cho số hiển thị đẹp | Quy tắc không nhất quán; 1.0049 có thể thành 1.01 thay vì 1.00 | Giữ giá trị chính xác qua các tầng; chỉ thay đổi số ở điểm làm tròn đã chốt, định dạng UI không sửa measure |
| Cộng USD với EUR hoặc chỉ ghép theo công ty | Một tổng tiền không còn cùng đơn vị; số nhìn hợp lý nhưng không đối chiếu được | Giữ CURRENCY trong khóa nhóm; nếu cần chuyển tiền, tách chỉ tiêu đích với tỷ giá/ngày/quy tắc riêng đã phê duyệt |
| Chấp nhận hai ô bằng nhau và bỏ qua metadata | Kiểu gần đúng hoặc UI che phần lẻ có thể làm mất sai lệch hay thay dấu thiếu | So cả số dòng, số thiếu, giá trị nền, precision/scale và trạng thái; dùng ngưỡng đã chốt, không tự nới dung sai |

## Bài thực hành

### Đề bài

Dùng fixture 8 dòng ở mục 5 và thực hiện các yêu cầu độc lập sau. Không cộng dồn các biến thể thành một bộ dữ liệu mới.

**Bài A.** Giải thích vì sao tổng phần đã biết của C100/USD bằng 180.01 mà `APPROVED_TOTAL` vẫn là `NULL`. Nêu khóa cần điều tra và bằng chứng còn thiếu trước khi mở công bố.

**Bài B.** Với ba giá trị đã biết của C100/USD, tính tổng theo cách làm tròn từng dòng rồi cộng. So với chính sách của fixture, chênh lệch bao nhiêu? Chênh lệch này có giải quyết được L04 bị thiếu hay không?

**Bài C.** Một người thay `SUM(AMOUNT)` bằng `SUM(DISTINCT AMOUNT)` ở C100/USD để “xóa bản ghi trùng”. Tính phần đã biết họ sẽ nhận được và giải thích lỗi.

**Bài D.** Chạy hoặc phân tích truy vấn ở mục 6.1 trong hai trạng thái: không dòng và một dòng `NULL`. Trạng thái nào được phép gọi là “không phát sinh” khi chưa có bằng chứng về lần tải?

**Bài E.** Hai dòng số nguyên đều là `1500000000`. Giải thích vì sao chuyển kiểu sau `SUM` không phải là cách sửa chắc chắn. Viết đúng vị trí ép kiểu đầu vào.

**Bài F.** Thiết kế một ca kiểm thử với giá trị âm nằm đúng điểm giữa, và một ca làm tròn hai lần. Nêu đầu vào, quy tắc và số kỳ vọng, không chỉ ghi “PASS”.

**Bài G.** Chuẩn bị phiếu đối chiếu cho đường HANA → mô hình trung gian → báo cáo, gồm ít nhất: số dòng, số có tiền, số thiếu, tổng phần đã biết theo currency, tổng được duyệt và metadata kiểu số. Nêu điều kiện khiến bạn dừng công bố.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án Bài A–G và giải thích</summary>

- **A:** C100/USD có 4 dòng nhưng chỉ 3 số tiền. L04 là khóa thiếu. 180.01 chỉ là phần đã biết; cần lấy lại số tiền hợp lệ của L04 hoặc có quyết định xử lý có căn cứ, đồng thời kiểm tra lần tải/phạm vi đã đầy đủ. Không đổi L04 thành 0 chỉ để thông qua kiểm soát.
- **B:** `100.01 + 100.01 - 20.00 = 180.02`, cao hơn tổng hợp rồi làm tròn là `0.01`. Đây là khác biệt cấp làm tròn; không cung cấp thông tin nào về số tiền còn thiếu của L04.
- **C:** Các giá trị khác nhau đã biết chỉ còn `100.005` và `-20.000`, tổng `80.005`; nếu half-up ở cấp nhóm sẽ là `80.01`. Nó loại mất một dòng hợp lệ vì L01 và L02 có số tiền bằng nhau.
- **D:** Không dòng: đếm dòng 0, tổng thô `NULL`; một dòng thiếu: đếm dòng 1, đếm tiền 0, tổng thô `NULL`. Chưa có bằng chứng về lần tải thì không trạng thái nào tự chứng minh “không phát sinh”.
- **E:** Dùng `SUM(CAST(N AS BIGINT))`, kết quả kỳ vọng `3000000000`. `CAST(SUM(N) AS BIGINT)` vẫn để `SUM` hoạt động trên miền `INTEGER` ở bên trong.
- **F:** `ROUND(-1.005, 2, ROUND_HALF_UP) = -1.01` khi đầu vào được giữ dưới kiểu thập phân chính xác. Với `1.0049`, làm thẳng đến 2 chữ số cho 1.00, còn half-up đến 3 chữ số rồi 2 chữ số cho 1.01.
- **G:** Toàn fixture có 8 dòng, 5 có tiền, 3 thiếu. Theo nhóm có các giá trị như bảng mục 5.2; chỉ C100/EUR và C300/USD có tổng được duyệt trong phạm vi giả định. Dừng công bố tổng đầy đủ của nhóm thiếu; dừng cả những nhóm trông đầy đủ nếu phát hiện sai phạm vi, chưa tải đủ, nhân dòng hoặc chuyển kiểu không bảo toàn.

</details>

### Ma trận kiểm thử nên có trước khi nghiệm thu

| Ca | Điều cần quan sát | Điều kiện đạt |
|---|---|---|
| Có số dương, âm và 0 | Số đếm và tổng giữ đúng dấu | Không bỏ dòng 0; không đảo dấu hai lần |
| Có một số tiền thiếu | Tổng phần biết vẫn tính được | Cờ thiếu không mất; tổng duyệt bị chặn theo hợp đồng |
| Toàn thiếu | Nhóm tồn tại nhưng chưa biết tiền | Phân biệt được với nhóm có 0 thật |
| Không có dòng | Số đếm và số dòng kết quả | Phân biệt scalar aggregate với nhóm không tồn tại |
| Hai khóa khác nhau có cùng tiền | Giữ cả hai giao dịch | Không dùng `SUM(DISTINCT)` để khử trùng |
| Tổng vượt kiểu nhỏ | Vị trí ép kiểu | Kiểu đầu vào tổng được mở rộng có căn cứ |
| Sát biên precision/scale | Trung gian và đầu ra | Không tràn; không cắt phần lẻ ngoài hợp đồng |
| Điểm giữa âm/dương | Chế độ làm tròn | Khớp số kỳ vọng đã viết rõ |
| Làm tròn hai tầng | Giá trị nền và giá trị hiển thị | Không có thay đổi giá trị ngoài vị trí được phép |
| Hai loại tiền | Khóa nhóm, nhãn và tổng | Không có tổng tiền trộn currency |
| Ghép trái không khớp | Khóa chứng từ phía phải | Không đếm dòng mở rộng thành chứng từ thiếu tiền |

**Sản phẩm cần nộp:** truy vấn đọc, bảng kết quả thực tế nếu có môi trường chạy, bảng kỳ vọng, metadata kiểu số đã quan sát, giải thích mọi chênh lệch và quyết định công bố theo nhóm. Nếu chưa có môi trường HANA, ghi rõ chỉ hoàn thành phân tích trên fixture, không đánh dấu đã xác nhận hành vi runtime.

## Câu hỏi tự kiểm tra

1. Vì sao `NULL`, chuỗi trống và 0 cần ba cách kiểm tra khác nhau, dù UI có thể hiện chúng giống nhau?
2. Một nhóm có `LINE_COUNT=2`, `KNOWN_AMOUNT_COUNT=2` và tổng bằng 0 có thể là nhóm toàn thiếu không? Còn những điều gì số đếm này chưa chứng minh?
3. Vì sao kết quả `COALESCE(SUM(A), 0)=0` không đủ kết luận công ty không phát sinh giao dịch?
4. Kiểu `DECIMAL(15,3)` dành bao nhiêu chữ số cho phần nguyên? Vì sao không nên suy precision của tổng bằng cách nhìn số chữ số đang hiển thị?
5. Khi nào một `CASE` kiểm tra định dạng vẫn không phải cơ chế bảo vệ chắc chắn cho phép CAST văn bản sang số trong HANA?
6. Nếu hai tầng cùng áp dụng half-up đến hai chữ số trên cùng giá trị không đổi, điều đó khác gì với làm tròn đến ba chữ số rồi mới hai chữ số? Rủi ro thực tế nằm ở đâu?
7. Nếu báo cáo người dùng có tổng nhỏ hơn truy vấn kiểm thử do khác phạm vi quyền đã cấp, có nên dùng tài khoản rộng hơn để ép tổng khớp không? Cần điều chỉnh điều gì trong phép đối chiếu?

<details>
<summary>Mở đáp án tự kiểm tra 1–7</summary>

1. **Ba trạng thái có ngữ nghĩa và kiểu khác nhau.** `NULL` là không có giá trị; chuỗi trống vẫn thuộc kiểu ký tự; 0 là số hợp lệ đã biết. Kiểm tra `IS NULL`, quy tắc chuỗi và so số riêng; UI chỉ là cách trình bày, không thay hợp đồng dữ liệu.
2. **Không phải nhóm toàn thiếu theo trường tiền đang xét.** Cả hai dòng đều có giá trị; có thể hai số bù nhau hoặc cả hai là 0. Tuy vậy, số đếm chưa chứng minh đã tải đủ nguồn, đúng khóa, không nhân dòng hoặc đúng phạm vi quyền.
3. **Biểu thức đã gộp các nguyên nhân khác nhau thành một số.** Tổng vô hướng trên tập không dòng và nhóm toàn NULL đều có thể bị thay thành 0, trong khi số 0 thật cũng cho cùng kết quả. Phải mang số dòng, số có tiền và bằng chứng lần tải/phạm vi để phân loại.
4. **Có 12 chữ số phần nguyên, vì p-s=15-3.** Kiểu tổng còn theo quy tắc aggregate của engine/phiên bản và kiểu biểu thức đầu vào, không theo độ dài con số hiện tại. Kiểm tra metadata và cận lớn nhất thay vì suy từ một mẫu nhỏ.
5. **Khi tính an toàn phụ thuộc việc nhánh gây lỗi chắc chắn không được đánh giá.** Tài liệu Expressions không bảo đảm thứ tự đánh giá theo cách đọc tuần tự của CASE khi biểu thức có thể lỗi. Cần luồng chuyển đổi được hỗ trợ và đầu ra lỗi riêng; không coi nhánh ELSE 0 là kiểm soát chất lượng.
6. **Lặp cùng phép làm tròn ở cùng scale trên số thập phân đã làm tròn không tự tạo thêm chữ số**, còn thay scale qua các bước có thể đẩy giá trị sang điểm giữa mới. Ví dụ 1.0049 → 1.005 → 1.01 khác làm thẳng thành 1.00; rủi ro còn tăng nếu một tầng đổi sang kiểu gần đúng hoặc thay công thức.
7. **Không.** Hai tổng khác tập dữ liệu nên chưa là hai kết quả cùng điều kiện. Căn chỉnh bộ lọc, snapshot và phạm vi quyền được phép cho người kiểm thử; ghi rõ phần phạm vi không so được và giữ nguyên kiểm soát truy cập, không mở quyền để làm đẹp kết quả.

</details>

## Checklist nghiệm thu

- [ ] Khóa LINE_ID của fixture đủ 8 giá trị duy nhất; đã xác nhận mức hạt trước khi cộng.
- [ ] Kết quả gốc có đúng 4 nhóm COMPANY/CURRENCY; không có tổng tiền chung USD và EUR.
- [ ] Tổng số dòng/giá trị có tiền/giá trị thiếu qua bốn nhóm lần lượt là 8/5/3.
- [ ] C100/USD giữ phần biết 180.010, hiển thị 180.01, tổng duyệt NULL và trạng thái INCOMPLETE.
- [ ] C200/USD vẫn ALL_MISSING và tổng NULL; C300/USD giữ 0.00 hợp lệ và COMPLETE.
- [ ] Hai dòng L01 và L02 đều được giữ; không dùng SUM(DISTINCT AMOUNT) thay quy tắc khử trùng.
- [ ] Kiểu đầu vào, trung gian, aggregate và đầu ra đã đối chiếu theo đúng engine/phiên bản; cận tổng không vượt miền số.
- [ ] Phép thử hai số nguyên 1500000000 dùng CAST trước SUM và có kỳ vọng 3000000000; không tuyên bố runtime PASS nếu chưa chạy.
- [ ] Kiểm tra TO_DECIMAL và ROUND phân biệt 123.45 với 123.46; có ca âm điểm giữa và ca làm tròn hai lần.
- [ ] Đã phân biệt tập không dòng, nhóm toàn NULL và dòng 0; với LEFT JOIN đã đếm khóa phía phải hợp lệ.
- [ ] Lớp tiêu thụ giữ cờ thiếu và trạng thái cùng measure; không đổi NULL thành 0 hay nới dung sai để che lệch.
- [ ] Phiếu đối chiếu ghi snapshot, phạm vi quyền, truy vấn, metadata, kết quả kỳ vọng/thực tế, ngoại lệ và điều kiện công bố; phần chưa chạy được đánh dấu rõ.

## Tổng kết

Một phép tổng đáng tin cậy cần đồng thời bảo toàn **ý nghĩa của giá trị thiếu**, **miền và độ chính xác của kiểu số**, **quy tắc làm tròn** và **phạm vi chứng từ được cộng**. Thay `NULL` bằng 0, đổi sang `DOUBLE` hoặc thêm một `ROUND` ở cuối có thể làm con số dễ nhìn hơn nhưng không tự làm báo cáo đúng.

Các số liệu, hợp đồng công bố, cận dung lượng và bài tập là thiết kế tổng hợp của bài học. Chúng không mô tả cấu hình mặc định của một hệ thống SAP cụ thể.

## Tài liệu tham khảo

Tài liệu SAP chính thức để tra đúng engine và phiên bản:

1. [HANA Cloud SQL Reference: Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/data-types): khái niệm `NULL` và nhóm kiểu.
2. [HANA Platform SQL Reference: Numeric Data Types](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/4ee2f261e9c44003807d08ccc2e249ac.html): miền kiểu số, `DECIMAL(p,s)` và biểu diễn floating-point.
3. [HANA Platform 2.0 SPS 08: COUNT Function](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/28c3b573c4354f75a1931202e2271d7c.html?version=2.0.08): đếm dòng và đếm giá trị khác `NULL`.
4. [HANA Platform 2.0 SPS 08: SUM Function](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/03958a1eb0ad4950b00dedd8fdda475a.html?version=2.0.08): kiểu kết quả tổng của bản Platform; đọc cùng bảng Expressions để xác định precision. Khi dùng Cloud, đối chiếu [SUM Function của HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate) và metadata đúng phiên bản, không trộn bảng kiểu giữa các bản.
5. [HANA Platform 2.0 SPS 08: Expressions](https://help.sap.com/docs/SAP_HANA_PLATFORM/4fe29514fd584807ac9f2a04f6754767/20a4389775191014b5a6bf2ccc0df2ed.html?version=2.0.08): bảng kiểu aggregate, `DISTINCT` và lưu ý về đánh giá `CASE`.
6. [HANA Cloud SQL Reference: COALESCE Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/coalesce-function-miscellaneous): tham chiếu QRC 2/2026 được tra cứu, chọn biểu thức khác `NULL`.
7. [HANA Cloud SQL Reference: TO_DECIMAL Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/to-decimal-function-data-type-conversion): tham chiếu QRC 2/2026 được tra cứu, chuyển kiểu và scale.
8. [HANA Cloud SQL Reference: ROUND Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/round-function-numeric?locale=en-US): chế độ làm tròn; cần chọn đúng phiên bản của tenant khi kiểm chứng.
9. [SAP HANA SQL and System Views Reference, mục ROUND](https://help.sap.com/doc/9b40bf74f8644b898fb07dabdd2a36ad/1.0.12/en-US/SAP_HANA_SQL_and_System_Views_Reference_en.pdf#page=82): tham chiếu lịch sử giải thích các chế độ, không thay cho việc kiểm thử phiên bản đang dùng.

