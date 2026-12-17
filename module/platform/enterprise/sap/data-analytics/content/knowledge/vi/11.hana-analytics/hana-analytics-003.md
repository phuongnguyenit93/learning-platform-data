# Viết truy vấn SQL đọc số kiểm soát theo công ty và kỳ

> **Trọng tâm:** Một câu `SUM` trả về đúng số chưa đủ chứng minh dữ liệu phân tích SAP đã đúng. **Nguyên tắc cốt lõi:** truy vấn kiểm soát phải nói rõ đang đọc dòng nào, thuộc công ty và kỳ tài chính nào, đo bằng loại tiền nào, rồi kiểm tra đồng thời số dòng, khóa, chứng từ và số tiền. Bài này dùng dữ liệu hoàn toàn giả lập để viết các truy vấn HANA SQL chỉ đọc; không truy cập bảng kế toán hay hệ thống SAP thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chốt hợp đồng đọc dữ liệu gồm nguồn, client, ledger, công ty, năm/kỳ tài chính, trạng thái, ảnh chụp dữ liệu và ý nghĩa số tiền.
2. Viết `WHERE` và `GROUP BY` để tạo số kiểm soát theo công ty, năm, kỳ và tiền tệ mà không trộn các phạm vi.
3. Phân biệt số dòng vật lý, số khóa dòng phân biệt và số chứng từ phân biệt; phát hiện khóa trùng hoặc thiếu.
4. Đọc đồng thời tổng có dấu, tổng dương, tổng âm và tổng trị tuyệt đối, không dùng chúng thay thế kiểm tra chi tiết.
5. Phân biệt nhóm không có dòng với nhóm có dòng nhưng thiếu số tiền; nhận ra giới hạn của một tổng tiền khớp.
6. Chuẩn bị bằng chứng đối chiếu có thể dùng khi kiểm chứng dữ liệu trích xuất, mô hình Datasphere/BW hoặc báo cáo SAC.

## 1. Bối cảnh và giới hạn

Trong phạm vi `SAP_DATA_ANALYTICS`, SQL ở đây là công cụ đọc bằng chứng trước khi tin vào một báo cáo hay sản phẩm dữ liệu. Bài không hướng dẫn ghi sổ, sửa chứng từ, triển khai view, cấp quyền hoặc truy vấn trực tiếp một đối tượng nội bộ SAP. Mọi tên cột, mã công ty, số chứng từ và bộ số bên dưới đều là thiết kế học tập, **không phải tên kỹ thuật hoặc cam kết về khóa của một CDS view SAP cụ thể**.

Các đoạn mã dùng cú pháp SAP HANA SQL, không phải ABAP SQL hay SQLScript procedure. Chúng chỉ chứa CTE và `SELECT` trên hằng số qua `DUMMY`. Kết quả trong bài là kết quả kỳ vọng được tính từ bộ số giả lập; không phải nhật ký đã chạy trên một tenant HANA. Khi học trên sandbox được phép, cần kiểm tra cú pháp và kết quả với phiên bản HANA của sandbox. SAP mô tả `WITH` là cách đặt tên kết quả truy vấn con trong tài liệu [SELECT Statement](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html).

## 2. Chốt hợp đồng trước khi viết SQL

### 2.1. Một con số luôn có phạm vi

Câu hỏi nghiệp vụ cho bài thực hành là:

> Với lát dữ liệu kiểm soát CTL01 đã chốt tại S1, mỗi công ty A100/B200 trong năm tài chính 2026, kỳ 011 và 012 có bao nhiêu dòng, bao nhiêu chứng từ và bao nhiêu tiền theo từng đồng tiền giao dịch?

CTL01 là một tập dòng đã được chủ dữ liệu chọn cho bài học, **không phải toàn bộ sổ cái**. Tổng có dấu của tập này không bắt buộc bằng không. Không suy ra rằng một công ty mất cân đối kế toán chỉ vì tổng CTL01 khác không.

| Thành phần | Hợp đồng trong bài | Nếu bỏ qua |
|---|---|---|
| Nguồn | `SRC_ID = 'SYN'` | Có thể trộn các hệ nguồn có mã chứng từ giống nhau |
| Client | `CLIENT_ID = '100'` | Đếm hoặc cộng chéo phạm vi dữ liệu |
| Ledger | `LEDGER_ID = '0L'` | Trộn các biểu diễn kế toán khác nhau |
| Công ty | A100 và B200 | Khó phát hiện thiếu riêng một công ty |
| Năm/kỳ | Năm tài chính 2026, kỳ `011`, `012` | Kỳ 011 năm trước có thể lọt vào |
| Trạng thái | Chỉ `POSTED` theo quy ước giả lập | Dòng `DRAFT` bị tính như dữ liệu đã ghi nhận |
| Ảnh chụp | `SNAPSHOT_ID = 'S1'` | Đọc nhiều phiên bản của cùng phạm vi |
| Đại lượng | `AMOUNT_TXN`, số tiền giao dịch **đã có dấu** | Có thể đảo dấu lần hai hoặc nhầm loại số tiền |
| Đơn vị | Số tiền theo đơn vị tiền ghi ở `CURRENCY_CODE` | Một tổng cộng VND với USD không có nghĩa |
| Phạm vi quyền | Tài khoản kiểm thử được phép thấy cả hai công ty | Không phân biệt được thiếu dữ liệu với bị lọc quyền |

Trong fixture, S1 và S2 là nhãn ảnh chụp bất biến đã định nghĩa, không phải timestamp để SQL tự tạo tính nhất quán. Trong hệ thống thật, một cột nhãn đơn thuần không bảo đảm ảnh chụp; phải có cơ chế chốt và bằng chứng cùng mốc ở cả hai phía đối chiếu.

### 2.2. Grain và hai loại khóa

**Grain của nguồn giả lập:** một dòng biểu diễn một dòng chứng từ trong một ledger, một hệ nguồn/client và một ảnh chụp. Dòng có đúng một đại lượng tiền giao dịch; bài không dùng mô hình nhiều bản ghi currency type cho cùng một dòng.

Sau khi cố định S1, khóa dòng đã thống nhất của fixture là:

```text
SRC_ID + CLIENT_ID + LEDGER_ID + COMPANY_CODE
+ FISCAL_YEAR + DOC_ID + ITEM_ID
```

Khóa chứng từ tương ứng bỏ `ITEM_ID`. `ROW_ID` chỉ là số thứ tự để chỉ vào dòng trong bài tập, **không phải khóa nghiệp vụ**. Kỳ tài chính và tiền tệ là thuộc tính phải đối chiếu của dòng, không được tự thêm vào khóa để che việc một dòng bị phân loại sang kỳ/tiền tệ khác.

Nếu một nguồn thật có grain hoặc khóa khác, phải thay theo hợp đồng nguồn đã được xác nhận. Ví dụ, nguồn lưu nhiều loại tiền thành nhiều dòng cần thêm định danh loại tiền vào grain phù hợp hoặc chọn rõ một loại trước khi kiểm tra; không được áp nguyên khóa mẫu rồi kết luận là trùng.

### 2.3. Kỳ tài chính không phải tháng suy từ ngày

`FISCAL_PERIOD` trong bài là chuỗi chuẩn hóa ba ký tự. `011` chỉ là kỳ tài chính số 11, không phải lời khẳng định rằng mọi công ty đều dùng tháng 11 dương lịch. Nếu chuyển sang môi trường thật, cần xác nhận biến thể năm tài chính, quy tắc chuyển ngày thành kỳ và chính sách kỳ đặc biệt. Không thay điều kiện năm/kỳ bằng `MONTH(posting_date) = 11` khi chưa chứng minh chúng tương đương.

Số tiền trong fixture đã ở đơn vị thể hiện cuối cùng, không mang hệ số hiển thị ẩn. `DECIMAL(19,2)` là lựa chọn kỹ thuật đủ cho các số bài tập, **không phải quy tắc rằng mọi đồng tiền đều có hai chữ số thập phân**. Với nguồn thật, cần kiểm tra scale, quy tắc làm tròn và đơn vị của đại lượng được công bố. SAP giải thích precision/scale và khác biệt với số dấu phẩy động tại [Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC).

## 3. Luồng kiểm soát

```mermaid
flowchart TD
    A["Chốt phạm vi và đại lượng"] --> B["Đọc fixture tại S1"]
    B --> C["Lọc công ty, năm, kỳ và trạng thái"]
    C --> D["Kiểm tra NULL và khóa trùng"]
    D --> E["Đếm dòng, khóa và chứng từ"]
    E --> F["Cộng tiền theo công ty, kỳ, tiền tệ"]
    F --> G["So với ma trận kỳ vọng độc lập"]
    G --> H["Đối chiếu từng khóa khi cần kết luận"]
    H --> I["Ghi kết quả và giới hạn bằng chứng"]
```

Đây là thứ tự lập luận, không phải cam kết về thứ tự thực thi vật lý của optimizer. Không sửa lỗi bằng cách bỏ các dòng có vấn đề rồi chỉ trình bày tổng còn lại. Một kiểm tra khóa hoặc `NULL` không đạt phải được ghi nhận là ngoại lệ, dù tổng tiền có vẻ hợp lý.

## 4. Bộ dữ liệu giả lập và kết quả chuẩn

### 4.1. Dữ liệu chi tiết

Mọi dòng có `SRC_ID=SYN`, `CLIENT_ID=100`, `LEDGER_ID=0L`. Bảng sau liệt kê các cột còn lại. Số tiền trong bảng dùng dấu chấm thập phân khi cần; không có dấu phân tách hàng nghìn.

| ROW_ID | Công ty | Năm | Kỳ | DOC_ID | ITEM_ID | Tiền tệ | AMOUNT_TXN | Trạng thái | Snapshot |
|---:|---|---:|---|---|---|---|---:|---|---|
| 1 | A100 | 2026 | 011 | D001 | 001 | VND | 1000 | POSTED | S1 |
| 2 | A100 | 2026 | 011 | D001 | 002 | VND | -200 | POSTED | S1 |
| 3 | A100 | 2026 | 011 | D002 | 001 | VND | 600 | POSTED | S1 |
| 4 | A100 | 2026 | 011 | D003 | 001 | VND | 600 | POSTED | S1 |
| 5 | A100 | 2026 | 011 | D004 | 001 | VND | 100 | POSTED | S1 |
| 6 | A100 | 2026 | 011 | D004 | 002 | VND | -100 | POSTED | S1 |
| 7 | A100 | 2026 | 012 | D005 | 001 | VND | 900 | POSTED | S1 |
| 8 | A100 | 2026 | 012 | D005 | 002 | VND | -100 | POSTED | S1 |
| 9 | B200 | 2026 | 011 | D001 | 001 | VND | 800 | POSTED | S1 |
| 10 | B200 | 2026 | 011 | D001 | 002 | VND | -300 | POSTED | S1 |
| 11 | B200 | 2026 | 012 | D006 | 001 | VND | 400 | POSTED | S1 |
| 12 | A100 | 2026 | 011 | U001 | 001 | USD | 50 | POSTED | S1 |
| 13 | A100 | 2026 | 011 | U001 | 002 | USD | -10 | POSTED | S1 |
| 14 | A100 | 2025 | 011 | D001 | 001 | VND | 700 | POSTED | S1 |
| 15 | A100 | 2026 | 010 | D007 | 001 | VND | 300 | POSTED | S1 |
| 16 | A100 | 2026 | 011 | D008 | 001 | VND | 9999 | DRAFT | S1 |
| 17 | B200 | 2026 | 011 | D009 | 001 | VND | 888 | POSTED | S2 |

Dòng 14–17 là các ca ngoài phạm vi cố ý đặt vào dữ liệu. Dòng 3 và 4 cùng có giá trị 600 nhưng khác chứng từ, do đó đều hợp lệ. D001 ở A100 và D001 ở B200 không phải cùng một chứng từ. Hai dòng D004 bù trừ về tổng bằng không nhưng vẫn phải tồn tại.

### 4.2. Bộ số kiểm soát chuẩn

Sau khi lọc đúng còn **13 dòng vật lý, 13 khóa dòng phân biệt, 8 khóa chứng từ phân biệt**. Có 5 nhóm thực sự phát sinh dòng:

| Công ty | Năm | Kỳ | Tiền tệ | Số dòng | Số chứng từ | Tổng dương | Tổng âm | Tổng có dấu | Tổng trị tuyệt đối |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|
| A100 | 2026 | 011 | USD | 2 | 1 | 50 | -10 | 40 | 60 |
| A100 | 2026 | 011 | VND | 6 | 4 | 2300 | -300 | 2000 | 2600 |
| A100 | 2026 | 012 | VND | 2 | 1 | 900 | -100 | 800 | 1000 |
| B200 | 2026 | 011 | VND | 2 | 1 | 800 | -300 | 500 | 1100 |
| B200 | 2026 | 012 | VND | 1 | 1 | 400 | 0 | 400 | 400 |

Ví dụ A100/011/VND: `1000 - 200 + 600 + 600 + 100 - 100 = 2000`; trị tuyệt đối là `1000 + 200 + 600 + 600 + 100 + 100 = 2600`. Không cộng dòng USD 40 vào VND 2000 để công bố “2040 tổng tiền”. Tổng số dòng có thể cộng qua nhóm vì mỗi dòng thuộc đúng một nhóm; tổng chứng từ chỉ cộng được khi đã chứng minh một chứng từ không trải nhiều nhóm của cách chia đó. Trong fixture này chứng từ chỉ thuộc một kỳ và một tiền tệ, nhưng không mặc định điều đó cho mọi nguồn thật.

Ma trận kỳ vọng được chủ dữ liệu bài tập chốt là **2 công ty × 2 kỳ × 2 tiền tệ = 8 tổ hợp**. Ba tổ hợp A100/012/USD, B200/011/USD và B200/012/USD được kỳ vọng **không có dòng**. Chúng không xuất hiện trong `GROUP BY` của dữ liệu phát sinh, nên phải có danh sách kỳ vọng riêng nếu muốn kiểm tra độ phủ.

## 5. Truy vấn chuẩn: lọc một lần, tổng hợp đúng grain

### 5.1. Q1 — Khối nền và báo cáo kiểm soát

Chạy toàn bộ khối sau như một câu lệnh chỉ đọc trên sandbox HANA được phép. Không cần tạo bảng hay chèn dữ liệu. CTE chỉ tồn tại trong câu lệnh này, không tồn tại cho câu lệnh tiếp theo.

```sql
WITH RAW_LINES (
    ROW_ID, SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
    FISCAL_YEAR, FISCAL_PERIOD, DOC_ID, ITEM_ID, CURRENCY_CODE,
    AMOUNT_TXN, POSTING_STATE, SNAPSHOT_ID
) AS (
    SELECT 1, 'SYN', '100', '0L', 'A100', 2026, '011',
           'D001', '001', 'VND', CAST(1000 AS DECIMAL(19,2)), 'POSTED', 'S1'
    FROM DUMMY
    UNION ALL SELECT 2, 'SYN', '100', '0L', 'A100', 2026, '011', 'D001', '002', 'VND', -200, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 3, 'SYN', '100', '0L', 'A100', 2026, '011', 'D002', '001', 'VND', 600, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 4, 'SYN', '100', '0L', 'A100', 2026, '011', 'D003', '001', 'VND', 600, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 5, 'SYN', '100', '0L', 'A100', 2026, '011', 'D004', '001', 'VND', 100, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 6, 'SYN', '100', '0L', 'A100', 2026, '011', 'D004', '002', 'VND', -100, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 7, 'SYN', '100', '0L', 'A100', 2026, '012', 'D005', '001', 'VND', 900, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 8, 'SYN', '100', '0L', 'A100', 2026, '012', 'D005', '002', 'VND', -100, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 9, 'SYN', '100', '0L', 'B200', 2026, '011', 'D001', '001', 'VND', 800, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 10, 'SYN', '100', '0L', 'B200', 2026, '011', 'D001', '002', 'VND', -300, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 11, 'SYN', '100', '0L', 'B200', 2026, '012', 'D006', '001', 'VND', 400, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 12, 'SYN', '100', '0L', 'A100', 2026, '011', 'U001', '001', 'USD', 50, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 13, 'SYN', '100', '0L', 'A100', 2026, '011', 'U001', '002', 'USD', -10, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 14, 'SYN', '100', '0L', 'A100', 2025, '011', 'D001', '001', 'VND', 700, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 15, 'SYN', '100', '0L', 'A100', 2026, '010', 'D007', '001', 'VND', 300, 'POSTED', 'S1' FROM DUMMY
    UNION ALL SELECT 16, 'SYN', '100', '0L', 'A100', 2026, '011', 'D008', '001', 'VND', 9999, 'DRAFT', 'S1' FROM DUMMY
    UNION ALL SELECT 17, 'SYN', '100', '0L', 'B200', 2026, '011', 'D009', '001', 'VND', 888, 'POSTED', 'S2' FROM DUMMY
),
SCOPE_LINES AS (
    SELECT *
    FROM RAW_LINES
    WHERE SRC_ID = 'SYN'
      AND CLIENT_ID = '100'
      AND LEDGER_ID = '0L'
      AND COMPANY_CODE IN ('A100', 'B200')
      AND FISCAL_YEAR = 2026
      AND FISCAL_PERIOD IN ('011', '012')
      AND CURRENCY_CODE IN ('VND', 'USD')
      AND POSTING_STATE = 'POSTED'
      AND SNAPSHOT_ID = 'S1'
),
LINE_AGG AS (
    SELECT COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE,
           COUNT(*) AS PHYSICAL_ROWS,
           COUNT(AMOUNT_TXN) AS ROWS_WITH_AMOUNT,
           SUM(CASE WHEN AMOUNT_TXN IS NULL THEN 1 ELSE 0 END) AS NULL_AMOUNTS,
           SUM(CASE WHEN AMOUNT_TXN > 0 THEN AMOUNT_TXN ELSE 0 END) AS POSITIVE_SUM,
           SUM(CASE WHEN AMOUNT_TXN < 0 THEN AMOUNT_TXN ELSE 0 END) AS NEGATIVE_SUM,
           SUM(AMOUNT_TXN) AS NET_SUM,
           SUM(ABS(AMOUNT_TXN)) AS ABS_SUM
    FROM SCOPE_LINES
    GROUP BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE
),
DOC_KEYS AS (
    SELECT SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
           FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE, DOC_ID
    FROM SCOPE_LINES
    GROUP BY SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
             FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE, DOC_ID
),
DOC_AGG AS (
    SELECT COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE,
           COUNT(*) AS DOCUMENTS
    FROM DOC_KEYS
    GROUP BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE
),
ACTUAL AS (
    SELECT l.COMPANY_CODE, l.FISCAL_YEAR, l.FISCAL_PERIOD, l.CURRENCY_CODE,
           l.PHYSICAL_ROWS, l.ROWS_WITH_AMOUNT, l.NULL_AMOUNTS,
           d.DOCUMENTS, l.POSITIVE_SUM, l.NEGATIVE_SUM, l.NET_SUM, l.ABS_SUM
    FROM LINE_AGG l
    JOIN DOC_AGG d
      ON l.COMPANY_CODE = d.COMPANY_CODE
     AND l.FISCAL_YEAR = d.FISCAL_YEAR
     AND l.FISCAL_PERIOD = d.FISCAL_PERIOD
     AND l.CURRENCY_CODE = d.CURRENCY_CODE
)
SELECT *
FROM ACTUAL
ORDER BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE;
```

Kết quả kỳ vọng là 5 dòng như bảng ở mục 4.2, cùng `ROWS_WITH_AMOUNT = PHYSICAL_ROWS` và `NULL_AMOUNTS = 0` ở mọi nhóm. `UNION ALL` trong fixture giữ nguyên tất cả dòng; không dùng `UNION` để vô tình khử một bản ghi lặp cần phát hiện.

### 5.2. Bốn quyết định thiết kế cần giải thích được

1. **Lọc ở CTE dùng chung:** số dòng và số chứng từ đều xuất phát từ `SCOPE_LINES`. Nếu một nhánh quên trạng thái hoặc snapshot, hai số kiểm soát sẽ không còn cùng tập dữ liệu.
2. **Không đếm chứng từ từ số dòng:** D001/A100 có hai dòng nhưng là một chứng từ. `DOC_KEYS` nhóm theo đủ ngữ cảnh chứng từ, không nối chuỗi các mã và cũng không đếm riêng `DOC_ID` trên toàn nguồn.
3. **Giữ tiền tệ trong nhóm:** 2000 VND và 40 USD là hai kết quả khác nhau. Muốn cộng một đồng tiền báo cáo phải có đại lượng đã chuyển đổi, tỷ giá, ngày tỷ giá và quy tắc chuyển đổi được xác nhận; bài này không thực hiện quy đổi.
4. **Đếm thiếu số tiền riêng:** `COUNT(*)` và `COUNT(AMOUNT_TXN)` trả lời hai câu hỏi khác nhau. Chênh lệch của chúng là dấu hiệu cần điều tra, không phải lý do thay mọi giá trị thiếu bằng số không. Ý nghĩa đếm dòng và đếm biểu thức không NULL được SAP mô tả tại [COUNT Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate).

`SUM` là tổng của biểu thức đầu vào, có biến thể `DISTINCT` và kiểu kết quả phụ thuộc kiểu dữ liệu đầu vào. Vì thế cần kiểm tra kiểu thực tế khi đưa phép tổng vào giao diện hoặc lưu bằng chứng, không mặc định kiểu kết quả luôn bằng kiểu cột gốc. Xem [SUM Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate?locale=en-us).

## 6. Kiểm tra trước khi tin vào tổng

**Cách dùng Q2–Q6:** mỗi đoạn dưới là phần thay thế hoặc phần nối thêm của Q1, không phải câu lệnh có thể chạy độc lập. Sao chép Q1 vào vùng soạn thảo, giữ nguyên từ `WITH RAW_LINES` đến dấu `)` đóng CTE `ACTUAL`, bỏ toàn bộ `SELECT * FROM ACTUAL ...;` cuối cùng. Sau đó gắn đúng một đoạn bên dưới. Nếu đoạn bắt đầu bằng dấu phẩy, nó bổ sung CTE vào cùng mệnh đề `WITH`. Mỗi lần kiểm tra phải chạy lại cả câu lệnh đã ghép.

### 6.1. Q2 — Kiểm tra NULL trong khóa và thuộc tính bắt buộc

```sql
SELECT ROW_ID, COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD,
       DOC_ID, ITEM_ID, CURRENCY_CODE, AMOUNT_TXN
FROM SCOPE_LINES
WHERE SRC_ID IS NULL OR CLIENT_ID IS NULL OR LEDGER_ID IS NULL
   OR COMPANY_CODE IS NULL OR FISCAL_YEAR IS NULL
   OR DOC_ID IS NULL OR ITEM_ID IS NULL
   OR FISCAL_PERIOD IS NULL OR CURRENCY_CODE IS NULL
   OR AMOUNT_TXN IS NULL
ORDER BY ROW_ID;
```

Kỳ vọng: không có dòng. Đây là kiểm tra **trong tập đã chọn**. Các thuộc tính dùng để lọc như công ty, kỳ, trạng thái hoặc snapshot có giá trị NULL có thể đã bị điều kiện `WHERE` loại ra; Q2 không chứng minh dữ liệu đầu vào toàn bộ không có lỗi. Khi áp dụng vào luồng kiểm soát thực tế, phải có báo cáo chất lượng ở đầu vào trước bộ lọc đối với các cột định phạm vi, cùng số lượng dòng bị loại và lý do. Không thể suy ra phạm vi đúng của một dòng thiếu công ty hoặc kỳ bằng cách mặc định điền nó vào nhóm đang cần.

Trong fixture, các mã đều là hằng số không rỗng. Với nguồn thật, chuỗi rỗng/khoảng trắng và mã ngoài miền hợp lệ cần quy tắc kiểm tra riêng, ngoài `IS NULL`.

### 6.2. Q3 — Tìm khóa dòng xuất hiện nhiều lần

```sql
SELECT SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
       FISCAL_YEAR, DOC_ID, ITEM_ID,
       COUNT(*) AS OCCURRENCES
FROM SCOPE_LINES
GROUP BY SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
         FISCAL_YEAR, DOC_ID, ITEM_ID
HAVING COUNT(*) > 1
ORDER BY COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID;
```

Kỳ vọng: không có dòng. `HAVING` lọc nhóm sau tổng hợp; không thể dùng `WHERE COUNT(*) > 1` thay thế. Nếu xuất hiện trùng, cần xác định có lặp vật lý, nhân dòng sau join hay hiểu sai grain. Không chọn một bản ghi tùy ý và cũng không gắn `DISTINCT` vào báo cáo để làm cảnh báo biến mất.

### 6.3. Q4 — Đếm khóa dòng, không nối chuỗi

```sql
SELECT COUNT(*) AS DISTINCT_LINE_KEYS
FROM (
    SELECT SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
           FISCAL_YEAR, DOC_ID, ITEM_ID
    FROM SCOPE_LINES
    GROUP BY SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
             FISCAL_YEAR, DOC_ID, ITEM_ID
) k;
```

Kỳ vọng: 13. Số này phải được đọc cùng tổng số dòng vật lý 13, kiểm tra NULL và Q3. Đếm khóa là kiểm tra số lượng, chưa phải kiểm tra hai tập khóa có cùng thành viên. Ví dụ thay một khóa bị mất bằng một khóa thừa sẽ giữ nguyên số lượng.

Nếu dùng `COUNT(DISTINCT DOC_ID)` trên cả `SCOPE_LINES`, fixture chỉ cho **7** mã chứng từ khác nhau, trong khi có **8** khóa chứng từ: D001/A100 và D001/B200 bị gộp. Muốn lấy tổng chứng từ đúng cho toàn phạm vi, dùng một truy vấn con nhóm theo `SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE, FISCAL_YEAR, DOC_ID`, rồi `COUNT(*)` bên ngoài. Không cộng số chứng từ theo tiền tệ một cách máy móc nếu hợp đồng nguồn không bảo đảm tính loại trừ giữa các nhóm.

### 6.4. Q5 — So ma trận kỳ vọng, kể cả tổ hợp không có dòng

Đây là bản ghi kỳ vọng đã chốt từ đề bài, không được sinh bằng `SELECT DISTINCT` từ chính dữ liệu đang kiểm tra. Nếu lấy danh sách công ty/kỳ từ dữ liệu đã thiếu, công ty/kỳ mất hẳn sẽ không bao giờ xuất hiện để báo lỗi.

```sql
,
EXPECTED (
    COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE,
    EXPECTED_ROWS, EXPECTED_DOCS, EXPECTED_NET, EXPECTED_ABS
) AS (
    SELECT 'A100', 2026, '011', 'USD', 2, 1,
           CAST(40 AS DECIMAL(19,2)), CAST(60 AS DECIMAL(19,2)) FROM DUMMY
    UNION ALL SELECT 'A100', 2026, '011', 'VND', 6, 4, 2000, 2600 FROM DUMMY
    UNION ALL SELECT 'A100', 2026, '012', 'USD', 0, 0, 0, 0 FROM DUMMY
    UNION ALL SELECT 'A100', 2026, '012', 'VND', 2, 1, 800, 1000 FROM DUMMY
    UNION ALL SELECT 'B200', 2026, '011', 'USD', 0, 0, 0, 0 FROM DUMMY
    UNION ALL SELECT 'B200', 2026, '011', 'VND', 2, 1, 500, 1100 FROM DUMMY
    UNION ALL SELECT 'B200', 2026, '012', 'USD', 0, 0, 0, 0 FROM DUMMY
    UNION ALL SELECT 'B200', 2026, '012', 'VND', 1, 1, 400, 400 FROM DUMMY
)
SELECT COALESCE(e.COMPANY_CODE, a.COMPANY_CODE) AS COMPANY_CODE,
       COALESCE(e.FISCAL_YEAR, a.FISCAL_YEAR) AS FISCAL_YEAR,
       COALESCE(e.FISCAL_PERIOD, a.FISCAL_PERIOD) AS FISCAL_PERIOD,
       COALESCE(e.CURRENCY_CODE, a.CURRENCY_CODE) AS CURRENCY_CODE,
       e.EXPECTED_ROWS,
       COALESCE(a.PHYSICAL_ROWS, 0) AS OBSERVED_ROWS,
       e.EXPECTED_DOCS,
       COALESCE(a.DOCUMENTS, 0) AS OBSERVED_DOCS,
       e.EXPECTED_NET, a.NET_SUM,
       e.EXPECTED_ABS, a.ABS_SUM,
       CASE
         WHEN e.COMPANY_CODE IS NULL THEN 'UNEXPECTED_GROUP'
         WHEN a.COMPANY_CODE IS NULL AND e.EXPECTED_ROWS = 0 THEN 'EXPECTED_NO_ROWS'
         WHEN a.COMPANY_CODE IS NULL THEN 'MISSING_GROUP'
         WHEN a.NULL_AMOUNTS > 0 THEN 'FAIL_NULL_AMOUNT'
         WHEN a.PHYSICAL_ROWS <> e.EXPECTED_ROWS
           OR a.DOCUMENTS <> e.EXPECTED_DOCS
           OR a.NET_SUM <> e.EXPECTED_NET
           OR a.ABS_SUM <> e.EXPECTED_ABS THEN 'MISMATCH_AGG'
         ELSE 'MATCH_AGG'
       END AS AGG_STATUS
FROM EXPECTED e
FULL OUTER JOIN ACTUAL a
  ON e.COMPANY_CODE = a.COMPANY_CODE
 AND e.FISCAL_YEAR = a.FISCAL_YEAR
 AND e.FISCAL_PERIOD = a.FISCAL_PERIOD
 AND e.CURRENCY_CODE = a.CURRENCY_CODE
ORDER BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY_CODE;
```

Kỳ vọng: 8 dòng gồm 5 `MATCH_AGG` và 3 `EXPECTED_NO_ROWS`. Với nhóm không có dòng, `a.NET_SUM` và `a.ABS_SUM` vẫn hiển thị NULL để giữ dấu vết không có kết quả phát sinh; chỉ số đếm quan sát được hiển thị 0 nhờ `COALESCE`. Đây khác với một nhóm **có** dòng mà `AMOUNT_TXN` bị NULL. Không sửa số tiền của các dòng thiếu thành 0 để làm Q5 đạt.

Q5 kiểm tra tổng hợp chứ không cấp kết luận đúng từng dòng. Nó không chứa Q2/Q3 và cũng không thay kiểm tra tập khóa. Tên trạng thái cố ý là `MATCH_AGG`, không phải `DATA_CORRECT`. Nhánh `UNEXPECTED_GROUP` giữ khả năng phát hiện khi phạm vi hoặc ma trận được mở rộng; trong fixture hiện tại, cả tám tổ hợp được liệt kê đầy đủ.

## 7. Sản phẩm mẫu — hồ sơ kiểm soát khi tổng khớp nhưng hai dòng sai

Một nhóm xây mô hình phân tích đã giữ đủ 13 dòng và đúng mọi khóa. Tuy nhiên, tại A100/2026/011/VND, số tiền của D002/001 bị đổi từ 600 xuống 550 và D003/001 từ 600 lên 650. Các số khác giữ nguyên. Đây là **một biến thể độc lập** của fixture gốc, không cộng thêm lỗi trùng hoặc lỗi mất D004 ở các phần sau.

Cả hai số mới vẫn dương. Vì vậy nhóm này vẫn có 6 dòng, 4 chứng từ, tổng dương 2300, tổng âm -300, tổng có dấu 2000 và tổng trị tuyệt đối 2600. Q5 có thể vẫn trả `MATCH_AGG`. Để phát hiện, phải so theo đầy đủ khóa dòng và các thuộc tính cần bảo toàn.

### 7.1. Q6 — Tạo biến thể chỉ đọc và tìm chênh lệch chi tiết

Dùng quy tắc ghép với khối nền như mục 6. Không có câu `UPDATE`; biến thể chỉ là biểu thức trong CTE.

```sql
,
CANDIDATE AS (
    SELECT SRC_ID, CLIENT_ID, LEDGER_ID, COMPANY_CODE,
           FISCAL_YEAR, FISCAL_PERIOD, DOC_ID, ITEM_ID, CURRENCY_CODE,
           CASE WHEN ROW_ID = 3 THEN AMOUNT_TXN - 50
                WHEN ROW_ID = 4 THEN AMOUNT_TXN + 50
                ELSE AMOUNT_TXN END AS AMOUNT_TXN
    FROM SCOPE_LINES
)
SELECT COALESCE(r.COMPANY_CODE, c.COMPANY_CODE) AS COMPANY_CODE,
       COALESCE(r.FISCAL_YEAR, c.FISCAL_YEAR) AS FISCAL_YEAR,
       COALESCE(r.DOC_ID, c.DOC_ID) AS DOC_ID,
       COALESCE(r.ITEM_ID, c.ITEM_ID) AS ITEM_ID,
       r.FISCAL_PERIOD AS REFERENCE_PERIOD,
       c.FISCAL_PERIOD AS CANDIDATE_PERIOD,
       r.CURRENCY_CODE AS REFERENCE_CURRENCY,
       c.CURRENCY_CODE AS CANDIDATE_CURRENCY,
       r.AMOUNT_TXN AS REFERENCE_AMOUNT,
       c.AMOUNT_TXN AS CANDIDATE_AMOUNT,
       c.AMOUNT_TXN - r.AMOUNT_TXN AS AMOUNT_DELTA,
       CASE WHEN r.DOC_ID IS NULL THEN 'EXTRA_KEY'
            WHEN c.DOC_ID IS NULL THEN 'MISSING_KEY'
            WHEN r.AMOUNT_TXN IS NULL OR c.AMOUNT_TXN IS NULL THEN 'NULL_AMOUNT'
            ELSE 'ATTRIBUTE_OR_AMOUNT_MISMATCH' END AS DETAIL_STATUS
FROM SCOPE_LINES r
FULL OUTER JOIN CANDIDATE c
  ON r.SRC_ID = c.SRC_ID
 AND r.CLIENT_ID = c.CLIENT_ID
 AND r.LEDGER_ID = c.LEDGER_ID
 AND r.COMPANY_CODE = c.COMPANY_CODE
 AND r.FISCAL_YEAR = c.FISCAL_YEAR
 AND r.DOC_ID = c.DOC_ID
 AND r.ITEM_ID = c.ITEM_ID
WHERE r.DOC_ID IS NULL OR c.DOC_ID IS NULL
   OR r.FISCAL_PERIOD IS NULL OR c.FISCAL_PERIOD IS NULL
   OR r.CURRENCY_CODE IS NULL OR c.CURRENCY_CODE IS NULL
   OR r.AMOUNT_TXN IS NULL OR c.AMOUNT_TXN IS NULL
   OR r.FISCAL_PERIOD <> c.FISCAL_PERIOD
   OR r.CURRENCY_CODE <> c.CURRENCY_CODE
   OR r.AMOUNT_TXN <> c.AMOUNT_TXN
ORDER BY COMPANY_CODE, FISCAL_YEAR, DOC_ID, ITEM_ID;
```

| Công ty | Chứng từ/dòng | Nguồn | Biến thể | Chênh lệch biến thể − nguồn |
|---|---|---:|---:|---:|
| A100 | D002/001 | 600 | 550 | -50 |
| A100 | D003/001 | 600 | 650 | 50 |

Điều kiện sử dụng Q6: các cột khóa đã được chứng minh không NULL và duy nhất ở **cả hai phía**. Nhờ vậy `DOC_ID IS NULL` sau outer join có thể chỉ phía vắng khóa; không nhầm với một chứng từ mang mã NULL. Nếu một phía có khóa trùng, join có thể nhân dòng và làm đối chiếu sai, nên phải dừng để xử lý ngoại lệ trước.

Trong phép thử này `CANDIDATE` cố ý được suy ra từ fixture để minh họa lỗi. Trong đối chiếu thật, nguồn tham chiếu phải có bằng chứng độc lập, cùng phạm vi, cùng đại lượng và cùng mốc với dữ liệu cần kiểm tra; không lấy tổng từ chính mô hình đích rồi gọi đó là số nguồn.

### 7.2. Cách kết luận có trách nhiệm

- **Đã biết:** tổng hợp theo nhóm khớp, khóa không thiếu trong biến thể nhưng hai số tiền theo khóa không khớp.
- **Chưa biết:** nguyên nhân biến đổi là mapping, phép tính hay thao tác nào ở một hệ thống thật. Fixture không cung cấp căn cứ để kết luận nguyên nhân triển khai.
- **Kết luận:** không chấp nhận kết quả chi tiết của biến thể; giữ bằng chứng hai khóa và chênh lệch, sửa logic ở môi trường được phép rồi chạy lại các kiểm tra phù hợp.
- **Ngoại lệ phải nêu:** nếu đầu ra đích là tổng hợp và cố ý không giữ khóa dòng, Q6 không thể chạy trực tiếp trên đầu ra đó. Cần một lớp chi tiết truy vết hoặc bằng chứng nguồn được phê duyệt; không khẳng định đã so từng dòng khi chỉ so tổng.

### 7.3. Hồ sơ kết luận đã điền và lý do thiết kế

Sản phẩm bàn giao của tình huống gồm hợp đồng CTL01/S1 ở mục 2, khối nền Q1, các kiểm tra Q2–Q6 và hồ sơ kết luận sau. Đây là **đầu ra kỳ vọng tính từ dữ liệu giả lập**, không phải biên bản thực thi HANA. Người học có thể ghép từng truy vấn theo hướng dẫn mục 6, lưu kết quả trên sandbox được phép rồi so với hồ sơ này.

| Thành phần hồ sơ | Giá trị kỳ vọng và cách đọc |
|---|---|
| Phạm vi cố định | SYN/100/0L; A100 và B200; năm 2026; kỳ 011/012; POSTED; S1; tiền giao dịch có dấu, tách VND và USD |
| Bộ gốc trước so sánh | 13 dòng, 13 khóa dòng, 8 khóa chứng từ; Q2 không có lỗi NULL và Q3 không có khóa lặp |
| Độ phủ tổng hợp bộ gốc | Q5 trả đủ 8 tổ hợp: 5 MATCH_AGG và 3 EXPECTED_NO_ROWS, không coi 3 nhóm không dòng là lỗi thiếu nhóm |
| Biến thể cần kiểm | Cùng phạm vi và đủ khóa; chỉ D002/001 = 550, D003/001 = 650 tại A100/2026/011/VND; các tổng nhóm vẫn khớp |
| Chênh lệch chi tiết | Q6 trả đúng hai khóa như bảng mục 7.1, delta lần lượt -50 và +50; không gộp hai delta thành 0 để xóa ngoại lệ |
| Quyết định và bước tiếp | **Không chấp nhận biến thể ở mức chi tiết.** Giữ hai ngoại lệ theo khóa, điều tra logic biến đổi ở môi trường được phép và đối chiếu lại sau khi sửa; không sửa số nguồn |
| Giới hạn bằng chứng | Chưa chạy HANA thật, chưa xác định nguyên nhân triển khai và không suy rộng kết luận này thành kiểm chứng một hệ thống SAP đang vận hành |

Ba điểm thiết kế làm hồ sơ có thể kiểm chứng:

1. **Khóa ổn định, thuộc tính được so riêng:** Q6 ghép bằng khóa đã chốt, còn kỳ và tiền tệ nằm trong điều kiện so khác biệt. Vì vậy một lỗi đổi kỳ/tiền tệ của cùng dòng không bị che bằng cách sửa định nghĩa khóa sau khi thấy lỗi.
2. **Tách chấp nhận tổng hợp khỏi chấp nhận chi tiết:** trạng thái MATCH_AGG chỉ là bằng chứng ở cấp nhóm. Quyết định bàn giao vẫn từ chối hai giá trị sai theo khóa, nên hai delta bù nhau không trở thành lý do bỏ qua lỗi.
3. **Giữ khả năng truy vết mà không ghi dữ liệu:** biến thể là CTE chỉ đọc, kết quả kèm khóa và giá trị hai phía. Người rà soát tái lập được phép so mà không cần UPDATE fixture hay tác động chứng từ thật.

**Nhánh ngoại lệ trước đối chiếu:** nếu một phía có khóa NULL hoặc trùng, dừng kết luận Q6, ghi rõ phía lỗi và danh sách khóa liên quan; chưa so tiền bằng join nhiều-nhiều. Nếu đích chỉ giữ tổng hợp, dùng nhánh ngoại lệ mục 7.2 và yêu cầu bằng chứng chi tiết được phép thay vì tuyên bố đã so từng dòng.

## 8. Lỗi thường gặp và cách sửa

Các ca dưới đây đều bắt đầu lại từ fixture gốc, **không cộng dồn** với nhau.

| Lỗi | Hậu quả quan sát được | Kiểm tra và cách sửa |
|---|---|---|
| Bỏ điều kiện năm rồi gộp các năm | Dòng 14 thêm 700 vào A100/011/VND; tổng nhóm bị gộp thành 2700 | Chốt năm tài chính, giữ năm trong bộ lọc và khóa nhóm |
| Bỏ snapshot | Dòng 17 thêm 888, B200/011/VND thành 1388 | Đối chiếu cùng ảnh chụp, không chọn snapshot bằng nhãn tùy ý |
| Không lọc `DRAFT` | A100/011/VND thành 11999 do cộng thêm 9999 | Xác nhận ý nghĩa trạng thái nguồn rồi lọc đồng nhất |
| Dùng `SUM(DISTINCT AMOUNT_TXN)` để khử trùng | A100/011/VND chỉ còn 1400 vì hai chứng từ hợp lệ cùng số 600 bị gộp | Tìm trùng theo khóa; không khử trùng theo giá trị tiền |
| Lặp thêm bản sao dòng 3 sau trích xuất | Nhóm A100/011/VND có 7 dòng, 6 khóa dòng, 4 chứng từ, tổng 2600 | Q3 tìm D002/001 xuất hiện hai lần; điều tra retry/join theo bằng chứng |
| Mất cả hai dòng 5 và 6 của D004 | Nhóm vẫn tổng 2000, nhưng chỉ còn 4 dòng, 3 chứng từ, trị tuyệt đối 2400 | So số dòng, tập khóa và tổng trị tuyệt đối; không chỉ nhìn net |
| Thay số tiền dòng 4 bằng NULL | Nhóm có 6 dòng nhưng chỉ 5 dòng có số tiền; tổng phần còn biết là 1400 | Kiểm tra Q2, `NULL_AMOUNTS=1`; không bù số thiếu bằng 0 |
| Gộp VND và USD | A100/011 xuất hiện “2040” không có đơn vị hợp lệ | Giữ currency trong nhóm hoặc dùng đại lượng quy đổi đã được xác nhận |
| Join nhãn công ty có hai ngôn ngữ mà không ràng buộc ngôn ngữ | Nếu mỗi công ty có hai dòng nhãn, 13 dòng thành 26, tiền bị nhân đôi | Kiểm tra tính duy nhất của bảng nhãn theo khóa join, chọn đúng ngôn ngữ trước join |
| So hai tài khoản có phạm vi quyền khác nhau | Một phía có thể không thấy B200 mà bị kết luận mất dữ liệu | Ghi nhận tài khoản/phạm vi quyền đã xác nhận; không tự cấp rộng quyền để làm tổng khớp |

Hai tổng bù trừ có thể che lỗi ở nhiều cấp. Không chỉ cặp tiền trong một nhóm, hai công ty có thể lệch trái dấu làm tổng VND toàn phạm vi vẫn đúng. Vì thế phải phân nhóm theo các chiều nghiệp vụ cần kiểm soát, rồi dùng tập khóa/thuộc tính để điều tra khi cần mức bảo đảm chi tiết.

## 9. Giữ truy vấn đọc được và giới hạn công việc

- Viết danh sách cột rõ ràng khi chuyển từ fixture sang giao diện dữ liệu đã được phê duyệt; `SELECT *` trong Q1 chỉ để đọc một CTE nhỏ, cố định của bài học.
- Không dùng `LIMIT` để lấy mẫu rồi gọi tổng mẫu là tổng công ty/kỳ. Khi cần tổng đầy đủ, phải đọc toàn bộ phạm vi hợp lệ hoặc sử dụng nguồn kiểm soát đã được xác nhận.
- Không thêm join mô tả vào truy vấn tổng nếu chưa cần. Nếu cần tên công ty, bảo đảm phía mô tả có đúng một dòng cho mỗi khóa tại ngôn ngữ/thời điểm đã chọn.
- Trong ứng dụng, truyền tham số qua cơ chế binding của công cụ; không nối chuỗi trực tiếp từ đầu vào người dùng. Hằng số của bài học là dữ kiện giả lập đã chốt, không phải mẫu xây SQL động.
- Không chạy `CREATE`, `INSERT`, `UPDATE`, `DELETE`, `DROP`, cấp quyền hoặc xuất dữ liệu thật để làm bài này. Không chỉnh số nguồn nhằm ép báo cáo khớp.
- Với dữ liệu thật, chỉ đọc đối tượng và phạm vi đã được phép. Hạn chế dữ liệu cá nhân trong bằng chứng; tổng kiểm soát và định danh kỹ thuật cần thiết thường đủ để khoanh vùng ban đầu.

Một truy vấn chạy nhanh nhưng sai grain không phải truy vấn kiểm soát tốt. Ngược lại, không dùng bài này để kết luận một mẫu CTE chắc chắn nhanh hơn một cấu trúc khác trên mọi HANA. Hiệu năng cần đo trên môi trường và phạm vi được phép, còn bài tập tập trung vào tính đúng và khả năng giải thích.

## 10. Bài thực hành

Mỗi bài dùng lại fixture gốc, trừ khi đề bài nêu rõ biến thể. Không thao tác trên dữ liệu thật và không dùng lệnh ghi dữ liệu.

### Bài 1 — Giải thích bộ lọc

Liệt kê bốn dòng bị Q1 loại và lý do riêng của từng dòng. Nếu bỏ điều kiện năm nhưng vẫn giữ năm trong `GROUP BY`, kết quả khác gì với trường hợp vừa bỏ điều kiện năm vừa bỏ năm khỏi nhóm?

### Bài 2 — Đếm đúng

Tính cho A100/2026/011/VND: số dòng, số khóa dòng, số chứng từ, tổng dương, tổng âm, net và trị tuyệt đối. Giải thích vì sao hai dòng 600 không phải bản ghi trùng. Sau đó cho biết `COUNT(DISTINCT DOC_ID)` trên toàn phạm vi sai ở đâu.

### Bài 3 — Bản sao vật lý

Giả sử xuất hiện thêm một dòng giống dòng 3 ở tất cả cột nghiệp vụ, chỉ khác số thứ tự kỹ thuật. Tính lại số dòng và số khóa dòng của toàn phạm vi, cùng net và trị tuyệt đối của A100/011/VND. Truy vấn nào chỉ ra được khóa bị lặp? Vì sao không sửa bằng `SUM(DISTINCT)`?

### Bài 4 — Mất cặp bù trừ

Giả sử không còn hai dòng D004. Tính lại số dòng/chứng từ/net/trị tuyệt đối của A100/011/VND. Nếu nhóm báo cáo chỉ gửi net 2000, có thể nói dữ liệu đầy đủ không? Nêu ít nhất hai bằng chứng bổ sung.

### Bài 5 — Nhóm không dòng và tiền chưa biết

So sánh A100/012/USD trong fixture gốc với biến thể có dòng 4 mang số tiền NULL. Mỗi trường hợp có số dòng bằng bao nhiêu? Vì sao `COALESCE(AMOUNT_TXN, 0)` ở đầu nguồn làm mất thông tin kiểm soát? Q5 nên báo trạng thái gì cho nhóm chứa dòng tiền thiếu?

### Bài 6 — Sai lệch bù nhau theo khóa

Với biến thể Q6, hãy chứng minh tổng dương, tổng âm, net và trị tuyệt đối của A100/011/VND không đổi. Liệt kê hai dòng đầu ra mong đợi của Q6 và cho biết điều kiện tiên quyết về khóa trước khi dùng outer join đối chiếu.

### Tự đối chiếu bài tập

<details>
<summary>Đáp án Bài 1</summary>

- Dòng 14 sai năm tài chính: 2025 thay vì 2026.
- Dòng 15 thuộc kỳ 010, không thuộc 011/012.
- Dòng 16 là DRAFT, không phải POSTED.
- Dòng 17 thuộc S2, không phải S1.

Nếu chỉ bỏ bộ lọc năm, giữ năm trong nhóm, sẽ xuất hiện thêm nhóm A100/2025/011/VND với 1 dòng, 1 chứng từ, net và trị tuyệt đối đều 700; đó vẫn là vượt phạm vi yêu cầu. Nếu đồng thời bỏ năm khỏi nhóm thì 700 bị trộn vào A100/011/VND, cho net 2700 và trị tuyệt đối 3300. Giữ năm trong nhóm làm lỗi lộ rõ hơn, nhưng không thay được bộ lọc đúng.

</details>

<details>
<summary>Đáp án Bài 2</summary>

A100/2026/011/VND có 6 dòng, 6 khóa dòng, 4 chứng từ; tổng dương 2300, tổng âm -300, net 2000, trị tuyệt đối 2600. Hai khoản 600 thuộc D002/001 và D003/001, khóa khác nhau nên đều hợp lệ. Trên toàn phạm vi đúng có 8 khóa chứng từ nhưng chỉ có 7 chuỗi DOC_ID khác nhau vì D001 xuất hiện ở hai công ty. Phải nhóm theo đầy đủ khóa chứng từ, không chỉ theo số hiển thị.

</details>

<details>
<summary>Đáp án Bài 3</summary>

Toàn phạm vi có 14 dòng vật lý nhưng chỉ 13 khóa dòng phân biệt. A100/011/VND có 7 dòng, 6 khóa dòng, 4 chứng từ, net 2600 và trị tuyệt đối 3200. Q3 trả khóa SYN/100/0L/A100/2026/D002/001 với OCCURRENCES=2. `SUM(DISTINCT)` không phân biệt bản sao D002 với khoản 600 hợp lệ của D003, nên ngay cả bộ gốc cũng bị tính thành 1400 thay vì 2000. Cần xác định và xử lý nguyên nhân lặp trong quy trình được phép, không loại tiền trùng giá trị.

</details>

<details>
<summary>Đáp án Bài 4</summary>

A100/011/VND còn 4 dòng, 4 khóa dòng, 3 chứng từ; net vẫn 2000 nhưng trị tuyệt đối giảm còn 2400. Tổng dương còn 2200 và tổng âm còn -200. Không thể kết luận đầy đủ từ net. So tập khóa với nguồn sẽ thấy thiếu D004/001 và D004/002; số dòng/chứng từ hoặc trị tuyệt đối cũng phát hiện sai khác. Toàn phạm vi còn 11 dòng và 7 chứng từ, không phải 13 dòng và 8 chứng từ của bộ gốc.

</details>

<details>
<summary>Đáp án Bài 5</summary>

A100/012/USD là tổ hợp kỳ vọng không có dòng: số dòng 0, không có nhóm phát sinh trong ACTUAL; Q5 hiển thị EXPECTED_NO_ROWS. Biến thể A100/011/VND vẫn có 6 dòng nhưng chỉ 5 dòng có AMOUNT_TXN, NULL_AMOUNTS=1. Phần tiền còn biết có net 1400 và trị tuyệt đối 2000, không phải tổng hoàn chỉnh đã xác nhận của nhóm. Thay NULL bằng 0 trước kiểm tra sẽ biến một giá trị chưa biết thành một khẳng định không phát sinh tiền. Với biến thể đó Q5 ưu tiên FAIL_NULL_AMOUNT, không coi chênh lệch chỉ là một tổng tiền cần điều chỉnh.

</details>

<details>
<summary>Đáp án Bài 6</summary>

Các khoản dương là 1000, 550, 650 và 100, cộng 2300; khoản âm vẫn -200 và -100, cộng -300. Net 2000 và trị tuyệt đối 2600 nên tất cả tổng hợp này không phát hiện được biến đổi. Q6 trả D002/001: nguồn 600, biến thể 550, delta -50; D003/001: nguồn 600, biến thể 650, delta +50. Cả hai phía phải có khóa đầy đủ, không NULL và duy nhất; đồng thời cùng phạm vi/mốc/đại lượng. Nếu không, outer join có thể nhân dòng hoặc ghép sai trước khi so tiền.

</details>

## 11. Câu hỏi tự kiểm tra

1. Vì sao nhóm báo cáo cần cả năm tài chính dù đã có kỳ 011?
2. `COUNT(*)`, `COUNT(AMOUNT_TXN)` và số khóa dòng phân biệt khác nhau thế nào?
3. `HAVING COUNT(*) > 1` giải quyết câu hỏi gì, và không chứng minh điều gì?
4. Vì sao không được dùng tiền tệ hoặc kỳ làm phần khóa để che một lỗi phân loại của cùng dòng?
5. Nếu ma trận kỳ vọng chỉ được tạo từ dữ liệu phát sinh, lỗi nào dễ bị bỏ qua?
6. Tổng có dấu và trị tuyệt đối đều khớp có chứng minh số tiền từng dòng đúng không?
7. Nếu một người không thấy B200, cần xác minh điều gì trước khi nói luồng trích xuất đã làm mất B200?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Mã kỳ lặp qua nhiều năm; bỏ năm có thể trộn dữ liệu ngoài phạm vi và làm khóa chứng từ không đầy đủ.
2. `COUNT(*)` đếm mọi dòng, kể cả dòng thiếu tiền; `COUNT(AMOUNT_TXN)` chỉ đếm dòng có số tiền; số khóa phân biệt đếm nhóm khóa nghiệp vụ. Có thể có 14 dòng nhưng chỉ 13 khóa, hoặc 6 dòng nhưng chỉ 5 số tiền.
3. Nó tìm nhóm khóa xuất hiện nhiều lần trong tập đang xét. Không chứng minh tập khóa đầy đủ so với nguồn, số tiền đúng hay các dòng đã bị bộ lọc loại là hợp lệ.
4. Với hợp đồng fixture, khóa dòng đã được xác nhận không gồm hai thuộc tính này. Nếu một dòng chuyển sai kỳ/tiền tệ rồi được xem thành “khóa khác”, đối chiếu mất khả năng chỉ rõ thuộc tính bị đổi. Nguồn có grain khác phải định nghĩa lại hợp đồng, không vá khóa sau khi thấy lỗi.
5. Một công ty hoặc kỳ thiếu hoàn toàn có thể biến mất khỏi cả dữ liệu và danh sách cần kiểm, nên không bị cảnh báo.
6. Không. Q6 giữ nguyên cả tổng có dấu và trị tuyệt đối nhưng hai khoản 600 bị đổi thành 550 và 650. Phải so thuộc tính và số tiền theo khóa khi cần xác nhận chi tiết.
7. Cùng đối tượng nguồn, cùng bộ lọc, thời điểm/ảnh chụp, trạng thái dữ liệu và phạm vi quyền của hai tài khoản. Không tự mở rộng quyền hoặc dùng tài khoản rộng hơn mà chưa được phép.

</details>

## 12. Checklist nghiệm thu

- [ ] Tên nguồn và ngữ nghĩa đại lượng đã được xác nhận; không nhầm tiền giao dịch với tiền công ty/báo cáo.
- [ ] Grain và khóa dòng/chứng từ đầy đủ được viết ra trước khi đếm hoặc join.
- [ ] Nguồn, client, ledger, công ty, năm, kỳ, trạng thái và ảnh chụp được cố định như hợp đồng.
- [ ] Phạm vi quyền của người chạy phù hợp với phạm vi đối chiếu và được ghi nhận.
- [ ] Không suy kỳ tài chính bằng tháng dương lịch khi chưa kiểm tra ánh xạ.
- [ ] Tiền tệ/đơn vị được giữ trong nhóm; không cộng các loại tiền chưa quy đổi.
- [ ] Kiểm tra thiếu giá trị ở đầu vào và trong phạm vi đã chọn; hiểu giới hạn của các dòng bị WHERE loại.
- [ ] Số dòng vật lý, số khóa dòng và số chứng từ được tính riêng, không khử trùng theo số tiền.
- [ ] Các khóa trùng và NULL được xử lý như ngoại lệ, không che bằng DISTINCT/COALESCE.
- [ ] Đã kiểm tra net, tổng dương, tổng âm và trị tuyệt đối cùng các bộ đếm.
- [ ] Ma trận kỳ vọng độc lập bao gồm nhóm có và không có dòng theo hợp đồng.
- [ ] Không kết luận đúng chi tiết chỉ từ tổng hợp khớp; có đối chiếu theo khóa khi mục tiêu yêu cầu.
- [ ] Bằng chứng ghi rõ truy vấn, tham số, mốc dữ liệu, người/phạm vi quyền và kết quả mong đợi/thực tế.
- [ ] Toàn bộ thao tác học tập chỉ đọc trên dữ liệu giả lập; không sửa hay xuất dữ liệu SAP thật.

## 13. Tổng kết

**Điều cần giữ lại:** bắt đầu từ một hợp đồng dữ liệu có thể kiểm chứng, rồi dùng SQL để làm lộ sai khác. Số kiểm soát hữu ích không chỉ cho ra một con số; nó cho người đọc biết con số đó bao phủ cái gì, bỏ sót được lỗi gì và cần bằng chứng nào trước khi chấp nhận báo cáo.

## 14. Tài liệu tham khảo

Các nguồn sau giải thích nền tảng cú pháp/hàm của HANA; bộ dữ liệu, ngưỡng chấp nhận và ma trận kiểm soát trong bài là tình huống học tập tự xây dựng, không phải quy trình kế toán do SAP ban hành. Khi triển khai cần chọn đúng tài liệu cho sản phẩm và phiên bản đang dùng; không lấy tài liệu SQL Anywhere, SAP IQ hoặc Data Lake Relational Engine thay cho HANA Database.

1. [SAP HANA Cloud — SELECT Statement (Data Manipulation)](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): tham chiếu mệnh đề WITH, truy vấn con và cấu trúc SELECT.
2. [SAP HANA Cloud — COUNT Function (Aggregate)](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/count-function-aggregate): phân biệt đếm dòng, đếm biểu thức và DISTINCT.
3. [SAP HANA Cloud — SUM Function (Aggregate)](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/sum-function-aggregate?locale=en-us): cú pháp phép tổng và kiểu dữ liệu kết quả.
4. [SAP HANA Cloud — Numeric Data Types](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-json-document-store-guide/4ee2f261e9c44003807d08ccc2e249ac.html?locale=en-US&state=PRODUCTION&version=2025_4_QRC): precision, scale và biểu diễn kiểu số.
