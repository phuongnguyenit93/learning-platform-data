# Nhận diện bộ lọc hoặc tham số làm thu hẹp dữ liệu nguồn

> Trọng tâm bài học là chứng minh vì sao một dòng chứng từ có hoặc không có mặt ở đúng đường đọc CDS, không chỉ chụp các ô lọc trên màn hình. Nguyên tắc cốt lõi: ghi lại điều kiện và giá trị thực sự có hiệu lực ở từng lớp, rồi đối chiếu tập khóa, số dòng và số tiền trong cùng phạm vi được cấp quyền.

## Mục tiêu học tập

- Phân loại điều kiện cố định của nguồn, tham số đầu vào, biến truy vấn, bộ lọc của consumer, ngữ cảnh phiên và giới hạn quyền.
- Lập bảng bằng chứng cho giá trị hữu hiệu, nguồn cấp giá trị và khả năng thay đổi của từng điều kiện.
- Tính lại tập chứng từ kỳ vọng khi thay trường ngày, biên khoảng, trạng thái hoặc phạm vi công ty.
- Phân biệt mất dòng do lựa chọn với giảm dòng do tổng hợp, phép ghép hoặc thiếu dữ liệu trong lượt nạp.
- Bàn giao kết luận có giới hạn, giữ nguyên quyền và lưu được cấu hình để tái lập kết quả.

## 1. “Nguồn có dữ liệu” chưa xác định tập cần đối chiếu

Một tài khoản kỹ thuật đọc được dữ liệu cho hai công ty, nhưng báo cáo của kế toán chỉ hiển thị một công ty. Cả hai có thể đang hoạt động đúng. Ngược lại, báo cáo hiển thị hai công ty mà số tổng khớp vẫn có thể đã loại mất cả một cặp chứng từ đảo.

Cần đặt câu hỏi đầy đủ:

**Ai đọc đối tượng nào, qua đường nào, với giá trị đầu vào nào, trên trạng thái dữ liệu nào và theo hợp đồng chỉ tiêu nào?**

Các mục này là một phần của danh tính lần chạy, không phải ghi chú tùy chọn:

| Thành phần | Phải ghi rõ | Điều chưa thể kết luận từ một ảnh màn hình |
|---|---|---|
| Hệ thống | Nguồn, client, edition/release và môi trường thử | Cùng tên CDS không chứng minh cùng nội dung ở hai hệ |
| Đường đọc | Entity/provider, analytical query, ứng dụng hoặc kết nối | Preview và ứng dụng có thể không dùng cùng đường tiêu thụ |
| Grain | Một dòng hạch toán, item hóa đơn hay một nhóm tổng hợp | Số dòng ít hơn không tự chứng minh đã bị lọc |
| Phạm vi nghiệp vụ | Ledger, trạng thái, loại tài khoản, thời gian, tiền tệ | Nhãn “doanh thu tháng 11” chưa đủ để chọn dòng |
| Đầu vào thực tế | Tên tham số, kiểu, giá trị, khoảng và loại trừ | Giá trị mặc định được công bố chưa chắc là giá trị đã gửi |
| Danh tính | User/role/service account của đúng lần đọc | Admin nhìn thấy đủ không chứng minh kế toán nhìn thấy đúng |
| Dữ liệu | Cutoff, snapshot/lần nạp, bằng chứng hoàn tất | Cùng lựa chọn hôm sau có thể nhận thêm posting muộn |

Nếu đủ quyền và dữ kiện, có thể dùng mô hình tập hợp để giải thích một đường đọc đơn giản:

```text
Tập kỳ vọng = dữ liệu của đúng nguồn/client tại cutoff
             ∩ điều kiện nghiệp vụ của nguồn
             ∩ điều kiện từ tham số/biến/query
             ∩ điều kiện hữu hiệu của consumer
             ∩ phạm vi dữ liệu được phép của danh tính đó
```

Đây là mô hình lập luận, **không phải cam kết thứ tự thực thi vật lý của optimizer**. Với phép ghép, tổng hợp, hierarchy, phép tính theo tham số hoặc nhiều nhánh nguồn, phải bổ sung biến đổi grain và ngữ nghĩa trước khi so số lượng.

## 2. Nhận diện đúng lớp đang đặt giới hạn

### 2.1. Điều kiện cố định nằm trong định nghĩa nguồn

`WHERE` của CDS view entity giới hạn kết quả theo điều kiện định nghĩa. Trường dùng trong điều kiện có thể không được đưa ra danh sách phần tử, nên thiếu cột trên màn hình không chứng minh nguồn không lọc theo cột đó. Đây là điểm cần tra bằng công cụ hoặc tài liệu nguồn được cấp quyền. [SAP — CDS View Entity, SELECT, WHERE](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-cds-view-entity-select-where?locale=en-US&state=PRODUCTION&version=latest).

Ví dụ trong bộ học tập, provider có điều kiện cố định `Ledger = '0L'`. Consumer gửi `Ledger = '2L'` không làm provider tự mở lại dữ liệu đã bị giới hạn. Cần xác minh trường đang lọc, quan hệ logic và lớp đặt điều kiện; không sửa CDS chuẩn chỉ để làm hai số bằng nhau.

### 2.2. Tham số có giá trị khác bộ lọc trên một phần tử

Một tham số đầu vào được gán actual value khi truy cập entity. Giá trị có thể được dùng trong `WHERE`, truyền tiếp xuống nguồn hoặc phục vụ một phép tính. Tài liệu SAP về parameter passing minh họa rõ sự phân biệt formal parameter và actual parameter. [SAP — ABAP SQL, Parameter Passing to a CDS View Entity](https://help.sap.com/docs/abap-cloud/abap-keyword/abap-sql-parameter-passing-to-cds-view-entity).

Không ghi mọi tham số thành “bộ lọc làm mất dòng”:

| Loại đầu vào trong một thiết kế cụ thể | Tác động phải kiểm | Bằng chứng cần thu |
|---|---|---|
| Công ty/khoảng ngày dùng trong điều kiện | Loại các fact ngoài phạm vi | Predicate và giá trị thực tế |
| Ngày hiệu lực | Chọn bản master/hierarchy hoặc xác định trạng thái tại ngày | Quy tắc thời gian và đối tác được chọn |
| Tiền tệ đích | Có thể đổi phép quy đổi và giá trị đo | Vai trò tiền, tỷ giá, ngày quy đổi và đơn vị |
| Tham số truyền xuống entity khác | Tác động nằm ở lớp nguồn dưới | Mapping tên, kiểu và actual value qua từng cạnh |
| Cờ lựa chọn phương án tính | Có thể thay công thức hoặc nhánh dữ liệu | Định nghĩa nhánh và kết quả kỳ vọng riêng |

Mỗi trường hợp phải dựa vào nguồn thực tế. Không suy tác động chỉ từ tên `P_Date`, `P_Currency` hoặc một nhãn đã dịch.

### 2.3. Default, derivation và mandatory là các thông tin khác nhau

Trong phạm vi annotation được SAP mô tả, `Consumption.filter.defaultValue` được consumer xử lý để tạo điều kiện; nó không tự trở thành một điều kiện runtime của CDS chỉ vì xuất hiện trong metadata. Vì vậy, cần quan sát request/selection hiệu lực của đúng consumer thay vì dùng default như bằng chứng duy nhất. [SAP — Consumption.filter.defaultValue](https://help.sap.com/docs/abap-cloud/abap-keyword/consumption-filter-defaultvalue).

Tài liệu **Defining Filters** của ABAP Platform 2021 phân biệt default người dùng có thể đổi với giá trị được suy dẫn, và các lựa chọn ẩn/hiển thị của biến trong môi trường đó. Đây là ví dụ cần đọc đúng phiên bản/công cụ, không phải mô tả một giao diện thống nhất cho mọi query. [SAP — Defining Filters](https://help.sap.com/docs/ABAP_PLATFORM_2021/b5670aaaa2364a29935f40b16499972d/ea8f576796204d66b154b71dfa5fcafa.html?locale=en-US).

Bảng kiểm tối thiểu cho một biến:

| Trường bằng chứng | Ví dụ học tập | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | `P_KeyDate` | Đây là input parameter hay filter variable? |
| Giá trị cấu hình | Suy dẫn từ một quy tắc ngày | Giá trị do đâu cấp? |
| Giá trị hữu hiệu | `2026-11-30` | Request/lần chạy thực tế xác nhận điều gì? |
| Khả năng đổi | Ẩn với consumer đang kiểm | Ai có thể thay, qua đường nào được hỗ trợ? |
| Bắt buộc | Có trong contract của consumer | Thiếu giá trị tạo lỗi hay dùng giá trị khác? |
| Dấu vết truyền tiếp | `P_KeyDate → SourceDate` | Có đổi tên, đổi kiểu hay đổi giá trị không? |

Một biến ẩn vẫn có thể tác động kết quả. Một biến có default không có nghĩa người dùng đã chọn default. Một lần chạy báo lỗi vì thiếu đầu vào không được ghi nhận là “đúng, tổng bằng 0”.

### 2.4. Ngữ cảnh phiên và quyền không nằm hết trên Filter Bar

`@Environment.systemField` có quy tắc truyền giá trị theo đường đọc. SAP mô tả implicit passing trong ABAP SQL khi không cung cấp actual value rõ ràng; annotation này không thay thế việc truyền actual parameter giữa các CDS entity. Cần kiểm đường truy cập thực tế, không giả định mọi consumer đều gán ngày/user theo cùng cách. [SAP — Environment.systemField](https://help.sap.com/docs/abap-cloud/abap-keyword/environment-systemfield?locale=en-US&state=PRODUCTION&version=latest).

Client, user, ngôn ngữ và ngày hệ thống cũng có thể xuất hiện qua session context. Khi định nghĩa nguồn dùng ngữ cảnh đó, cùng các ô lọc hiển thị chưa đủ để tái lập tập dữ liệu. Ghi lại giá trị liên quan nhưng không thay session variable để mở rộng quyền. [SAP — ABAP-Specific Session Variables in SAP HANA](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-specific-session-variables-in-sap-hana?locale=en-US&state=PRODUCTION&version=classic_2025).

CDS access control có thể giới hạn instance dữ liệu. Trong analytical-query case được tài liệu SAP minh họa, người dùng thiếu quyền có thể thấy ít dữ liệu hoặc không có dữ liệu thay vì luôn nhận lỗi rõ “no authorization”. Phải xác minh cơ chế có hiệu lực trên entity và đường tiêu thụ đang xét; không mặc định mọi lớp DCL tự bảo vệ mọi đường đọc. [SAP — CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html).

### 2.5. Điều kiện quanh phép ghép và tổng hợp cũng làm mất kết quả

Đừng chỉ tìm từ khóa `WHERE` ở lớp trên cùng:

- `INNER JOIN` có thể loại fact không có đối tác phù hợp.
- Điều kiện trên phía phải của một phép ghép ngoài có thể loại những dòng không có đối tác, tùy vị trí và logic thực tế.
- Filter trên association/path có thể giới hạn đối tác; phải kiểm ngôn ngữ, hiệu lực, nguồn/client và số đối tác còn lại.
- `HAVING` làm việc sau phép nhóm, không tương đương lọc từng fact trước khi tính tổng.
- Một restricted measure chỉ đo phần dữ liệu riêng; nó không tự chứng minh toàn bộ hàng của báo cáo đã bị loại.

SAP mô tả `HAVING` ở CDS view entity là điều kiện trên kết quả sau `GROUP BY`. Ví dụ “giữ công ty có tổng doanh thu dương” khác “chỉ cộng dòng doanh thu dương”. [SAP — CDS View Entity, SELECT, HAVING](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-select-having?locale=en-US&state=PRODUCTION&version=classic_2025).

Khi gặp filter của path expression, phải chọn tài liệu phù hợp loại entity và release. Ví dụ tài liệu dưới đây dành cho **DDIC-based view**, không dùng nguyên cú pháp đó để kết luận về mọi view entity mới. [SAP — DDIC-Based View, path_expr, Filter](https://help.sap.com/docs/ABAP_Cloud/abap-cloud-docs_abap-keyword-documentation_abap-for-cloud-development/abencds_path_expression_filter_v1.html?locale=en-US).

## 3. Lập sổ điều kiện hữu hiệu thay vì thử bỏ lọc hàng loạt

### 3.1. Mẫu sổ cho một đường đọc

| ID | Lớp/đối tượng | Điều kiện/đầu vào | Giá trị hữu hiệu | Nguồn bằng chứng | Tính chất |
|---|---|---|---|---|---|
| R-01 | Hệ và client | Nguồn được chọn | S4P / 100 | Hồ sơ kết nối, danh tính lần chạy | Ngữ cảnh nguồn |
| R-02 | Provider | Ledger | `0L` | Định nghĩa được phép tra hoặc xác nhận của chủ nguồn | Cố định |
| R-03 | Provider | Trạng thái FI | Đã posted | Mapping trạng thái được chấp nhận | Cố định trong mẫu |
| R-04 | Provider | Nhóm dòng | REV | Quy tắc chỉ tiêu và tài liệu trường | Cố định trong mẫu |
| R-05 | Query | Khoảng Posting Date | 01/11–30/11/2026, gồm hai biên | Selection/request hữu hiệu | Đầu vào truy vấn |
| R-06 | Consumer | Company Code | 1000 và 2000 | Run manifest, không chỉ tên variant | Lựa chọn consumer |
| R-07 | Dữ liệu/quyền | Phạm vi user | Theo ma trận U-A/U-AB/U-0 | Xác nhận của chủ phân quyền và ca thử | Cổng độc lập |
| R-08 | Mốc dữ liệu | Cutoff R1 | Bản thử gốc, chưa có posting muộn | Snapshot/kiểm soát nguồn trong bài | Trạng thái dữ liệu |

Đây là sổ của **bộ học tập**, không khẳng định một CDS chuẩn bất kỳ có đúng các điều kiện này. Nếu không có quyền xem DDL/DCL/request, ghi **chưa xác minh** và người có thể cung cấp bằng chứng. Không suy “không có filter” từ “không nhìn được định nghĩa”.

### 3.2. Cách điều tra theo tập khóa

```mermaid
flowchart TD
    A["Chốt chỉ tiêu và đường đọc"] --> B["Xác nhận source client và cutoff"]
    B --> C["Thu input và selection hữu hiệu"]
    C --> D["Lập sổ điều kiện cố định và truyền tiếp"]
    D --> E["Xác nhận quyền của danh tính thử"]
    E --> F["Tạo tập khóa kỳ vọng trong scope được phép"]
    F --> G["So khóa thiếu dư và dòng nhân"]
    G --> H{"Chênh lệch được giải thích?"}
    H -->|"Không"| I["Ghi gap và người xác nhận"]
    H -->|"Có"| J["Đối chiếu subtotal và số đo"]
    J --> K["Lưu manifest và nghiệm thu có phạm vi"]
    I --> C
```

Đối với mỗi khóa thiếu, gắn nguyên nhân có chứng cứ: ngoài kỳ, sai ledger, chưa posted, không thuộc quyền, thiếu master hoặc chưa đến target. Nếu một khóa vi phạm nhiều điều kiện, phải ghi được các cờ nguyên nhân; một bảng “first exclusion reason” chỉ là quy tắc phân loại để cộng số dòng, không chứng minh optimizer đã lọc theo thứ tự ấy.

Đổi một yếu tố mỗi lần trong môi trường thử được cho phép. Không tắt DCL, dùng tài khoản đặc quyền hoặc gỡ giới hạn nguồn để thay cho việc xây tập tham chiếu đúng quyền.

## 4. Sản phẩm mẫu: từ bộ kiểm soát 439 đến phạm vi A có 92

### 4.1. Hợp đồng và dữ liệu đầu vào

Toàn bộ dữ liệu sau là giả lập. Giá trị ở các dòng REV là **triệu VND đã chuẩn hóa theo dấu doanh thu**: hóa đơn cộng dương, hoàn trả/đảo tác động âm. Dòng TAX là giá trị kiểm soát ngoài chỉ tiêu. Tổng 439 chỉ dùng kiểm tra fixture gồm nhiều scope; nó không phải doanh thu của một query hay một nguồn/client đã chốt. Không coi cột này là raw FI có thể cộng với mọi tài khoản kế toán.

Bộ kiểm soát tổng hợp được đội QA có thẩm quyền chuẩn bị. Người dùng nghiệp vụ chỉ nhận phạm vi đã được cấp; không dùng bảng toàn bộ này như hướng dẫn tải dữ liệu ngoài quyền.

Đầu ra cần kiểm: phát sinh doanh thu đã posted của nhóm REV, ledger 0L, hệ S4P/client 100, Posting Date từ 01/11 đến hết 30/11/2026. R1 là mốc dữ liệu cố định. Mã A/B tương ứng Company Code 1000/2000.

Mỗi R là một khóa dòng độc lập. Khi triển khai, khóa nguồn phải có đủ source, client, company, fiscal year, document và line theo contract đối tượng; không dùng riêng nhãn R để khử trùng.

| Khóa mẫu | Nguồn/client | Công ty | Ledger | Trạng thái | Nhóm | Posting Date | Document Date | Giá trị kiểm soát |
|---|---|---|---|---|---|---|---|---:|
| R01 | S4P/100 | A | 0L | Posted | REV | 03/11 | 03/11 | +100 |
| R02 | S4P/100 | A | 0L | Posted | REV | 10/11 | 10/11 | −20 |
| R03 | S4P/100 | A | 0L | Posted | REV | 12/11 | 12/11 | +50 |
| R04 | S4P/100 | A | 0L | Posted | REV | 13/11 | 13/11 | −50 |
| R05 | S4P/100 | B | 0L | Posted | REV | 15/11 | 15/11 | +80 |
| R06 | S4P/100 | B | 0L | Posted | REV | 18/11 | 18/11 | +30 |
| R07 | S4P/100 | B | 0L | Posted | REV | 20/11 | 20/11 | −10 |
| R08 | S4P/100 | A | 2L | Posted | REV | 03/11 | 03/11 | +7 |
| R09 | S4P/100 | A | 0L | Parked | REV | 15/11 | 15/11 | +40 |
| R10 | S4P/100 | A | 0L | Posted | TAX | 15/11 | 15/11 | +10 |
| R11 | S4P/100 | A | 0L | Posted | REV | 01/12 | 30/11 | +25 |
| R12 | S4P/100 | A | 0L | Posted | REV | 30/11 | 01/12 | +12 |
| R13 | S4P/100 | B | 0L | Posted | REV | 31/10 | 01/11 | +15 |
| R14 | S4Q/100 | A | 0L | Posted | REV | 15/11 | 15/11 | +60 |
| R15 | S4P/200 | A | 0L | Posted | REV | 15/11 | 15/11 | +90 |

Các ngày đều thuộc năm 2026. R03/R04 là cặp gốc–đảo đã posted, tổng tác động bằng 0 nhưng vẫn thuộc lịch sử phát sinh cần truy vết.

### 4.2. Tính lại các cổng logic

Bảng dưới áp dụng một thứ tự phân loại cố định để người học tự tính; không mô tả thứ tự runtime SAP.

| Cổng đã áp dụng | Dòng còn lại | Số tiền kiểm soát | Loại khỏi tập ở cổng này |
|---|---:|---:|---|
| Fixture QA đầy đủ | 15 | 439 | Chưa áp dụng contract báo cáo |
| Đúng source S4P/client 100 | 13 | 289 | R14=60, R15=90 |
| Ledger 0L | 12 | 282 | R08=7 |
| FI đã posted | 11 | 242 | R09=40 |
| Nhóm REV | 10 | 232 | R10=10 |
| Posting Date tháng 11 | 8 | 192 | R11=25 và R13=15 |
| Company A theo lựa chọn hoặc scope U-A | 5 | 92 | R05/R06/R07, tổng 100 |

Kiểm tra cuối:

```text
A = R01 + R02 + R03 + R04 + R12
  = 100 − 20 + 50 − 50 + 12 = 92
B = R05 + R06 + R07 = 80 + 30 − 10 = 100
A+B = 192; tám khóa khác nhau
```

Một SQL minh họa ý định đối chiếu trên fixture riêng, **không phải câu lệnh cho bảng/CDS production**:

```sql
SELECT company_code,
       COUNT(*) AS row_count,
       COUNT(DISTINCT full_source_line_key) AS distinct_key_count,
       SUM(revenue_vnd_million) AS revenue
FROM training_source_fixture
WHERE source_system = 'S4P'
  AND source_client = '100'
  AND ledger = '0L'
  AND posting_status = 'POSTED'
  AND account_group = 'REV'
  AND posting_date >= DATE '2026-11-01'
  AND posting_date <  DATE '2026-12-01'
  AND company_code IN ('1000', '2000')
GROUP BY company_code;
```

`training_source_fixture` chỉ là tên tập học tập, không phải SAP table/API. Kết quả kỳ vọng A/5/5/92 và B/3/3/100; đội triển khai phải dùng đường truy cập, field mapping, cú pháp và quyền đúng hệ thực tế.

### 4.3. Hồ sơ bàn giao hoàn chỉnh của case

| Mục | Nội dung chốt cho R1 |
|---|---|
| Provider | Nhãn học tập SRC-REV-01, không phải định danh CDS chuẩn SAP |
| Đường tiêu thụ | Query được nhóm dự án xác minh dùng đúng provider trong môi trường thử |
| Giới hạn nguồn | S4P/100, 0L, Posted, REV; bằng chứng của R-01 đến R-04 |
| Biến truy vấn | Posting Date 01/11–30/11/2026, gồm hai biên |
| Consumer | Chạy không kế thừa lựa chọn công ty ngoài manifest; ghi actual selection |
| Tập QA được phép | U-AB: R01–R07 và R12; A = 92/B = 100/tổng 192 |
| Quyền U-A | Chỉ A; R01/R02/R03/R04/R12, tổng 92; không hé B = 100 hoặc tổng 192 |
| Quyền U-0 | Không có dữ liệu của tập bảo vệ; không coi màn hình rỗng là doanh thu 0 |
| Người xác nhận | Chủ chỉ tiêu xác nhận dấu/ngày/trạng thái; chủ nguồn xác nhận predicate; chủ quyền xác nhận scope |
| Bằng chứng | Run manifest, tập khóa được phép, bảng đối chiếu cổng, subtotal, ca thử âm tính |
| Trạng thái | Kỳ vọng học tập đã tính độc lập; không tuyên bố đã thử trên tenant thật |

Ba quyết định thiết kế:

1. **Chốt nguồn/client trước công ty.** R14/R15 có nhãn công ty A nhưng không thuộc context nguồn. Bỏ chúng theo đúng khóa context, không sửa tiền của A để bù.
2. **Giữ dấu và cả cặp đảo.** Xóa R03/R04 vẫn có tổng 192 nhưng còn sáu khóa; một kết quả số đúng không thay thế hợp đồng lịch sử và truy nguồn.
3. **Tách quyền khỏi lựa chọn.** Company A trong request và scope A do quyền có thể cùng cho 92, nhưng chỉ một trường hợp cho phép U-AB đổi sang B theo thiết kế. Phải ghi nguồn của giới hạn, không chỉ số cuối.

### 4.4. Các nhánh kiểm tra độc lập

Mỗi dòng sau bắt đầu lại từ baseline R1, không cộng dồn các lỗi:

| Biến đổi | Kết quả kỳ vọng theo dữ kiện | Kết luận |
|---|---|---|
| Dùng Document Date tháng 11 thay Posting Date | R11/R13 vào, R12 ra; A = 105/B = 115/tổng 220, chín khóa | Sai contract ngày, dù nhãn kỳ vẫn 11 |
| Kết thúc sai ở 29/11 | Thiếu R12; A = 80/B = 100/tổng 180, bảy khóa | Sai biên khoảng |
| Chỉ lấy dòng tiền dương | Bỏ R02/R04/R07; tổng 272, năm khóa | Không được dùng trị dương thay quy tắc trạng thái |
| Loại cả R03/R04 vì gọi chung “đã hủy” | Sáu khóa, tổng vẫn 192 | Fail tập đóng góp và truy vết |
| U-A còn lưu consumer filter Company B | Không có dòng phù hợp giao của scope A và chọn B | Phân biệt xung đột selection/quyền, không mở rộng quyền |
| Nối text bằng điều kiện vi bắt buộc và R06 không có text vi | Nếu thiết kế loại fact đó: còn bảy khóa, tổng 162 | Ghi mất 30 do đối tác text; không gọi là không có doanh thu |
| Sau cutoff có R16 của A, Posted/REV/0L, posting 30/11, tác động −5 | R2 có chín khóa, A = 87/B = 100/tổng 187 | Thay trạng thái dữ liệu; giữ R1, không viết đè bằng 187 |

Nếu một tham số tiền tệ hoặc key date làm thay đổi ngữ nghĩa thay vì chỉ loại hàng, lập nhánh kỳ vọng riêng. Không dùng bảng số lượng ở trên để kiểm một measure đã đổi bản chất.

## 5. Khoanh vùng chênh lệch qua CDS, kho dữ liệu và SAC

Bảng sau là hướng điều tra, không mặc định mọi sản phẩm đã có cùng cấu hình:

| Chặng | Điều cần so đúng | Cách kết luận có căn cứ |
|---|---|---|
| CDS nguồn → query | Entity/capability phù hợp, tham số và predicate hữu hiệu | Gắn mỗi khóa thiếu với điều kiện hoặc biến đổi đã chứng minh |
| Query → ứng dụng nguồn | Biến đầu vào, mặc định/variant, navigation context, trạng thái lần chạy | Mở lại cùng tên variant chưa đủ; lưu actual values và kết quả mới hợp lệ |
| Nguồn → Datasphere/BW | Phạm vi tài khoản kỹ thuật, filter extraction/connection, cửa sổ tải và tình trạng hoàn tất | Nếu nguồn kỳ vọng có R12 nhưng target chưa nhận, đó chưa chắc là filter CDS |
| Kho → mô hình phân tích | Filter model, association/master, restricted measure, aggregation và quyền đích | So cùng grain, tập khóa nếu được phép và số kiểm soát từng lớp |
| Mô hình → SAC | Model/query và đường live/import, bộ lọc story/page/widget, thời điểm dữ liệu, quyền | Không coi lựa chọn trên story là bằng chứng đầy đủ về selection nguồn |

Không áp đặt quyền người dùng nguồn cho tài khoản extraction hoặc ngược lại. Việc account kỹ thuật được phép lấy A+B không tự cấp người xem SAC quyền A+B; cần nghiệm thu quyền ở đúng đường tiêu thụ đích.

Hồ sơ truy vết phải phân biệt:

- **Ngoài contract:** dòng đúng là bị loại, ví dụ R08 ledger 2L.
- **Trong contract nhưng thiếu ở target:** phải tra hoàn tất tải, mapping, ghi lỗi và khóa, ví dụ R12 chưa nạp.
- **Được đưa vào nhưng sai grain:** join nhân fact hoặc nhóm làm thay đổi số dòng.
- **Chưa đủ quyền/bằng chứng:** chưa được phép kết luận nguồn không có dòng.
- **Đã đổi mốc nguồn:** số mới có thể đúng cho R2 nhưng không tái tạo R1.

## 6. Những thay đổi không được dùng để “sửa cho khớp”

### 6.1. Bỏ một filter không phải phép thử vô hại

Một điều kiện có thể bảo vệ ranh giới company, client, dữ liệu cá nhân hoặc khối lượng truy vấn. Chỉ thay input trong môi trường và phạm vi được duyệt. Khi cần một tập tham chiếu rộng hơn, nhờ người có thẩm quyền chuẩn bị số kiểm soát hoặc dữ liệu giả lập, không tải rộng bằng một đường bỏ qua kiểm quyền.

Không sửa annotation, DCL hay CDS chuẩn chỉ để giải thích chênh lệch. Bài học này tạo **bằng chứng nguyên nhân**, không triển khai thay đổi cấu hình sản xuất.

### 6.2. Ghi trạng thái chưa biết có ích hơn kết luận quá mức

Một biên bản tốt có thể ghi:

| Vấn đề | Điều đã biết | Điều chưa xác minh | Người cần xác nhận | Trạng thái |
|---|---|---|---|---|
| Query chỉ có A | Actual request cho Company A | Do default, variant hay derivation cấp A | Chủ query/consumer | Chưa chốt nguyên nhân |
| Preview khác báo cáo | Cùng tên trường tiền, khác user | DCL/provider chain ở đúng đường đọc | Chủ nguồn và chủ quyền | Chưa được so số trực tiếp |
| Target thiếu R12 | Nguồn tham chiếu có R12 tại cutoff | Lượt nạp đã hoàn tất toàn scope chưa | Đội tích hợp | Chưa xác nhận filter |
| Không có text vi | Mã khách hàng và fact còn hợp lệ | Chính sách fallback đã được phê duyệt chưa | Chủ master/chỉ tiêu | Không tự xóa fact |

Kết luận “không thể dùng nguồn” chỉ phù hợp sau khi phân biệt giới hạn cố định, giá trị đầu vào sai, quyền chưa đủ và bằng chứng chưa có.

## 7. Lỗi thường gặp và cách sửa

| Cách làm sai | Hệ quả quan sát được | Cách sửa cụ thể |
|---|---|---|
| Chỉ lưu ảnh Filter Bar | Không thấy biến ẩn, default bị ghi đè hay DCL | Lập sổ từ định nghĩa và actual request, kèm danh tính |
| Coi default là điều kiện cố định của CDS | Hai consumer khác nhau nhận tập khác rồi bị gọi là lỗi dữ liệu | Xác minh consumer có đưa default vào selection hữu hiệu không |
| Coi mọi parameter đều lọc dòng | So count cho tham số tiền tệ/key date dù công thức đã đổi | Ghi loại tác động và expected values riêng |
| Đổi Posting Date thành Document Date vì cùng nhãn tháng | Case 192 thành 220 nhưng vẫn tưởng cùng scope | Ghi tên field, vai trò ngày và biên cụ thể |
| Loại mọi dòng âm hoặc mọi chứng từ có liên hệ đảo | Mất điều chỉnh, lịch sử; total có thể sai hoặc tình cờ đúng | Áp dụng contract chỉ tiêu và so đầy đủ tập khóa |
| Dùng admin làm tham chiếu trực tiếp cho U-A | Gọi 92 là sai vì không bằng 192; có nguy cơ mở quyền quá mức | Tạo expected set theo đúng user và đường đọc |
| Bỏ fact không có text/master | Tổng giảm, ví dụ 192 thành 162, khó truy vết | Giữ ngoại lệ và chính sách đối tác/fallback đã chốt |
| Chỉ so total, bỏ count/keys | Mất cả cặp net-zero vẫn qua nghiệm thu | So số dòng, distinct keys, anti-join và subtotal |
| Thấy target thiếu dòng là quy ngay cho CDS filter | Sửa nhầm nguồn trong khi lượt tải chưa xong | Kiểm mốc đọc, completion, rejection và mapping trước |
| Đổi dữ kiện của bản chốt bằng dữ liệu mới | Không tái lập được chênh lệch −5 | Giữ R1/R2, cutoff và nguyên nhân thay đổi riêng |

## 8. Bài thực hành

Mỗi bài dùng dữ liệu riêng dưới đây. Không cộng các ca lỗi với nhau và không cần truy cập hệ SAP thật để tính kết quả.

### Bài 1. Phân biệt bốn bằng chứng về cùng một giới hạn

Nhóm thử cung cấp: provider có predicate `Ledger='0L'` đã được chủ nguồn xác nhận; formal parameter `P_FiscalYear` nhận actual 2026; query metadata có default Company A; request consumer thực tế gửi Company A+B. Tài khoản U-A chỉ được A. Chưa có log giải thích nguồn cấp default và không có quyền đọc DCL.

Lập bảng cho bốn lớp: nguồn, parameter, consumer và quyền. Mỗi dòng nêu điều đã chứng minh, điều chưa biết, bằng chứng tiếp theo và người xác nhận. Có thể kết luận default A đã loại B trong lần chạy này chưa? Không đề nghị tắt quyền.

### Bài 2. Tính tập kỳ vọng và hai sai lệch độc lập

Tất cả dòng thuộc cùng nguồn/client, tiền triệu VND. Hợp đồng là Posted/REV/0L và Posting Date tháng 11/2026, A+B.

| Khóa | Company | Ledger | Trạng thái | Posting Date | Document Date | Tiền |
|---|---|---|---|---|---|---:|
| X1 | A | 0L | Posted | 01/11 | 01/11 | +60 |
| X2 | A | 0L | Posted | 30/11 | 01/12 | −10 |
| X3 | B | 0L | Posted | 15/11 | 15/11 | +40 |
| X4 | B | 0L | Posted | 01/12 | 30/11 | +20 |
| X5 | A | 0L | Parked | 20/11 | 20/11 | +15 |
| X6 | A | 2L | Posted | 21/11 | 21/11 | +7 |

Tạo bảng correct baseline gồm tập khóa/count/A/B/total. Tính riêng trường hợp dùng Document Date tháng 11 và trường hợp chỉ giữ tiền dương trên correct baseline. Nêu hai ca hồi quy phát hiện được sai lệch.

### Bài 3. Tổng giống nhau không chứng minh quyền giống nhau

Fixture posted cùng scope nghiệp vụ có V1(A,+90), V2(A,−20), V3(B,+50), V4(B,−50). U-A chỉ được A; U-AB được A+B; U-0 không có dữ liệu của tập bảo vệ. Cả ba request đều chọn A+B.

Lập expected-result matrix cho count, tập khóa và tổng được phép của từng user. Một kết quả U-AB có hai dòng V1/V2 và total 70 có đạt không? Đề xuất hai kiểm thử âm tính không yêu cầu cấp quyền rộng hơn.

### Bài 4. Biến ẩn thay đổi từ ngày chốt sang ngày hiện tại

Một nguồn công nợ dùng quy tắc “đã posted trước hoặc tại key date, chưa clearing tại key date”. Q1(A,+100) posting 01/11, clearing 05/12; Q2(A,+40) posting 30/11, chưa clearing; Q3(B,−10) posting 15/11, clearing 20/11. User thử được A+B.

Log đã xác nhận R1 nhận `P_KeyDate=30/11/2026`; R2 nhận `P_KeyDate=06/12/2026` sau thay đổi cấu hình suy dẫn. Không có giao dịch hoặc thay đổi clearing nào khác. Đội báo cáo nói “cùng màn hình, cùng công ty, số giảm 100 nên nguồn mất dòng”.

Tính tập và số R1/R2, lập biên bản quyết định có nguyên nhân, giá trị cần cố định để tái lập và ít nhất ba bằng chứng/ca kiểm tra. Có được gán ngày khác trong production để làm số bằng nhau không?

## 9. Câu hỏi tự kiểm tra

1. Vì sao không thấy một cột trên output không chứng minh nguồn không dùng cột đó để lọc?
2. Một parameter tiền tệ thay đổi total nhưng không đổi count có phải chắc chắn là lỗi filter không?
3. Default công ty trong metadata và actual company trong request khác nhau thì giá trị nào cần dùng khi đối chiếu lần chạy?
4. Tại sao hai user cùng chọn A+B vẫn có thể nhận tập khóa khác nhau mà hệ thống không báo lỗi quyền?
5. Mất hai dòng +50/−50, total không đổi: cần thêm bằng chứng gì trước khi kết luận kết quả đúng?

## 10. Đáp án gợi ý

<details>
<summary>Đối chiếu bốn bài thực hành</summary>

**Bài 1.**

| Lớp | Điều đã chứng minh | Điều chưa biết/cần thu | Người xác nhận |
|---|---|---|---|
| Nguồn | Predicate 0L đã được xác nhận | Entity/release và bằng chứng đó có khớp đúng provider đang gọi không | Chủ nguồn |
| Parameter | Actual FY2026 | Tên/kiểu và nơi tham số được dùng hoặc truyền tiếp | Chủ nguồn/query |
| Consumer | Request thực tế chọn A+B | Có biến đổi selection sau request đó không, cùng run ID nào | Chủ consumer |
| Quyền | Ma trận U-A chỉ cho A | Cơ chế/thực thi của đúng đường đọc; không suy từ việc chưa đọc được DCL | Chủ quyền và người thử có thẩm quyền |

Chưa được kết luận default A loại B: request đã nêu A+B, nhưng còn phải xác nhận selection hữu hiệu sau mọi mapping. Theo ma trận quyền, việc U-A chỉ nhận A có nguyên nhân hợp lệ độc lập. Giữ hai giả thuyết riêng và lấy bằng chứng, không mở quyền để ép kết quả.

**Bài 2.**

| Ca độc lập | Khóa | Count | A | B | Total |
|---|---|---:|---:|---:|---:|
| Correct Posting Date | X1/X2/X3 | 3 | 50 | 40 | 90 |
| Sai Document Date | X1/X3/X4 | 3 | 60 | 60 | 120 |
| Chỉ tiền dương trên baseline | X1/X3 | 2 | 60 | 40 | 100 |

Parked X5 và ledger 2L X6 không thuộc cả ba ca. Count 3 ở ca sai ngày không bảo đảm đủ đúng ba khóa. Hồi quy thứ nhất dùng X2/X4 ở hai phía biên tháng để kiểm vai trò ngày và tập khóa. Hồi quy thứ hai dùng dòng âm X2 để kiểm total 90/count 3; không chấp nhận 100/count 2.

**Bài 3.**

| User | Expected keys | Count được phép | Kết quả được phép | Không được hé lộ |
|---|---|---:|---|---|
| U-A | V1/V2 | 2 | A = 70 | V3/V4 và thông tin B nếu chưa được cấp |
| U-AB | V1/V2/V3/V4 | 4 | A = 70/B = 0/total 70 | Dữ liệu ngoài scope |
| U-0 | Không có khóa bảo vệ | Không có dòng của tập | Không có thông tin của tập, không suy thành doanh thu 0 | Dòng và các aggregate được bảo vệ |

U-AB thiếu V3/V4 không đạt dù total 70 khớp: mất lịch sử net-zero và sai count. Hai ca âm tính: dùng U-A thử đường drill/export đã được chọn để xác nhận không nhận V3/V4; dùng U-0 thử đầu ra tổng/chi tiết để xác nhận không lộ 70 hoặc danh sách khóa. Kỳ vọng có thể là từ chối hoặc đầu ra không dữ liệu theo thiết kế đã duyệt, không tự ấn định một UI lỗi chung cho SAP.

**Bài 4.**

| Run | Key date hữu hiệu | Dòng còn mở tại ngày | Tổng |
|---|---|---|---:|
| R1 | 30/11/2026 | Q1/Q2 | 140 |
| R2 | 06/12/2026 | Q2 | 40 |

Q3 đã clearing 20/11 nên không có mặt ở cả hai ngày. Q1 ra khỏi R2 vì clearing 05/12; chưa có bằng chứng mất dữ liệu. Biên bản ghi “khác ngữ nghĩa key date do cấu hình suy dẫn, không so trực tiếp R1 với R2 như cùng một contract”. Giữ R1 và giá trị 30/11 cùng run ID; nếu cần tái lập trong môi trường được phép, gọi lại đúng contract/ngày chốt thay vì dựa vào ngày hiện tại.

Biên bản bàn giao có thể chốt như sau; đây là kết quả kỳ vọng của bài tập, chưa phải biên bản kiểm thử trên tenant:

| Mục quyết định | Nội dung và bằng chứng cần lưu | Người xác nhận |
|---|---|---|
| Nguyên nhân chênh lệch | R1 dùng key date 30/11, R2 dùng 06/12; Q1 đã clearing 05/12 nên giảm đúng 100 theo contract | Chủ chỉ tiêu và chủ nguồn |
| Danh tính tái lập R1 | Cùng provider/release, nguồn/client, ma trận quyền, dữ liệu Q1–Q3 và actual `P_KeyDate=2026-11-30`; giữ run ID cùng quy tắc suy dẫn tại lần chạy | Chủ query/consumer |
| Phạm vi kết luận | Có đủ dữ kiện giải thích 140 → 40; chưa suy rằng mọi thiếu dòng ở nguồn khác cũng do key date | Người nghiệm thu nghiệp vụ |
| Thay đổi cấu hình | Giữ bản R1 và log cấu hình trước/sau; việc giữ hoặc sửa derivation là quyết định riêng, chưa được triển khai chỉ từ kết quả tính tay | Chủ báo cáo và người có thẩm quyền thay đổi |

Ba ca kiểm tra tối thiểu có đầu vào và expected cụ thể:

| Ca độc lập | Đầu vào trong môi trường được duyệt | Expected và bằng chứng cần giữ |
|---|---|---|
| KD-01 — Tái lập ngày chốt | U-AB, cùng Q1–Q3, actual key date 30/11/2026 | Q1/Q2, hai khóa, 140; lưu actual parameter sau derivation, selection hữu hiệu và kết quả theo run ID |
| KD-02 — Kiểm trước/sau clearing | Giữ cùng dữ liệu và U-AB; chạy 04/12 rồi 06/12 | 04/12 có Q1/Q2, 140; 06/12 chỉ Q2, 40. Trace posting/clearing Q1 giải thích chênh 100; cách xử lý đúng ngày 05/12 vẫn phải được quy định riêng |
| KD-03 — Quyền không đổi theo ngày | U-A chỉ A; U-AB được A+B; mỗi user chạy 30/11 và 06/12 | Trong fixture, hai user cùng có tổng 140 rồi 40 vì Q3 của B đã clearing trước cả hai ngày. Tổng bằng nhau không chứng minh quyền bằng nhau: phải giữ xác nhận scope và kiểm đường chi tiết/đầu ra âm tính phù hợp, không mở rộng role để thử |

Không tự đổi input production để che chênh lệch. Log actual parameter, cấu hình suy dẫn trước/sau, trace Q1 và bằng chứng quyền là các loại chứng cứ riêng; tính đúng expected không thay thế việc thực thi và readback có thẩm quyền.

</details>

<details>
<summary>Đối chiếu năm câu hỏi tự kiểm tra</summary>

1. Điều kiện có thể dùng trường không xuất hiện trong select list; phải tra định nghĩa/bằng chứng nguồn hợp lệ thay vì suy từ output.
2. Không. Có thể là thay đổi quy đổi, tỷ giá hoặc measure; cần định nghĩa tham số và expected value cùng đơn vị, không chỉ count.
3. Dùng giá trị hữu hiệu của đúng run sau mapping/derivation để tạo tập tham chiếu. Metadata default chỉ giải thích một khả năng cấp giá trị, chưa chứng minh đã áp dụng.
4. Phạm vi dữ liệu theo user có thể giao với selection; một số đường đọc trả ít/không dữ liệu thay vì báo lỗi rõ. Phải xác minh cơ chế trên đúng entity và consumer.
5. Cần tập khóa, count, dấu, subtotal và ca thử truy nguồn. Loại cả cặp net-zero có thể vi phạm hợp đồng lịch sử dù phép cộng không đổi.

</details>

## 11. Checklist nghiệm thu sổ điều kiện

- [ ] Ghi đúng nguồn/client, edition/release, entity/provider và đường tiêu thụ của lần chạy.
- [ ] Chốt grain, khóa đầy đủ, chỉ tiêu, dấu, vai trò tiền tệ và thời gian trước khi so số.
- [ ] Liệt kê điều kiện cố định của các lớp nguồn có bằng chứng; phần chưa có quyền tra được ghi rõ.
- [ ] Phân biệt parameter, query variable, filter element và restricted measure.
- [ ] Lưu actual value, khoảng, include/exclude, derivation và nguồn cấp giá trị theo run ID.
- [ ] Không dùng default/nhãn variant làm bằng chứng thay cho selection hữu hiệu.
- [ ] Kiểm ảnh hưởng của session/client/language/key date khi định nghĩa thực tế dùng chúng.
- [ ] Có expected set riêng cho từng user; không lấy admin thay người dùng nghiệp vụ.
- [ ] Đối chiếu count, distinct keys, khóa thiếu/dư và subtotal; có ca mất cặp net-zero.
- [ ] Kiểm riêng ngày biên, Document Date/Posting Date, trạng thái posted và dòng điều chỉnh âm.
- [ ] Tách filter nguồn khỏi lỗi join, master thiếu, tải chưa xong hoặc thay cutoff.
- [ ] Giữ R1/R2 và người xác nhận; không nới quyền hoặc sửa nguồn production để làm khớp.

## 12. Ghi nhớ

Một con số nhỏ hơn không đủ để gọi nguồn “thiếu dữ liệu”. Kết luận đáng tin phải chỉ ra đúng tập khóa bị loại, lớp đặt điều kiện, giá trị hữu hiệu, phạm vi quyền và mốc dữ liệu; phần chưa có bằng chứng phải còn nguyên trạng thái chưa xác minh.

## 13. Tài liệu tham khảo

Các nguồn là tài liệu SAP chính thức đã tra cứu. Chọn phiên bản và loại entity đúng hệ; ví dụ cú pháp/tài liệu framework không tự chứng minh CDS cụ thể đã được phát hành, có extraction hoặc đã được cấp quyền.

1. [SAP — CDS DDL, CDS View Entity, SELECT, WHERE](https://help.sap.com/docs/abap-cloud/abap-keyword/cds-ddl-cds-view-entity-select-where?locale=en-US&state=PRODUCTION&version=latest): điều kiện trên fact nguồn và trường không cần xuất hiện trong select list.
2. [SAP — ABAP SQL, Parameter Passing to a CDS View Entity](https://help.sap.com/docs/abap-cloud/abap-keyword/abap-sql-parameter-passing-to-cds-view-entity): formal/actual parameter và ví dụ giới hạn dữ liệu theo giá trị truyền vào.
3. [SAP — Consumption.filter.defaultValue](https://help.sap.com/docs/abap-cloud/abap-keyword/consumption-filter-defaultvalue): vai trò consumer khi xử lý giá trị lọc mặc định.
4. [SAP ABAP Platform 2021 — Defining Filters](https://help.sap.com/docs/ABAP_PLATFORM_2021/b5670aaaa2364a29935f40b16499972d/ea8f576796204d66b154b71dfa5fcafa.html?locale=en-US): filter, default và derivation trong công cụ/phiên bản được mô tả.
5. [SAP — Environment.systemField](https://help.sap.com/docs/abap-cloud/abap-keyword/environment-systemfield?locale=en-US&state=PRODUCTION&version=latest): phạm vi implicit parameter passing trong ABAP SQL và giới hạn khi CDS gọi CDS.
6. [SAP — ABAP-Specific Session Variables in SAP HANA](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/abap-specific-session-variables-in-sap-hana?locale=en-US&state=PRODUCTION&version=classic_2025): client, user, ngôn ngữ, ngày và bối cảnh đường đọc ABAP.
7. [SAP — CDS Access Controls](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361386606.html): ví dụ analytical query có phạm vi dữ liệu theo quyền và cách chẩn đoán kết quả ít/rỗng.
8. [SAP — CDS View Entity, SELECT, HAVING](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-select-having?locale=en-US&state=PRODUCTION&version=classic_2025): phân biệt điều kiện sau nhóm với lọc từng dòng trước nhóm.
9. [SAP — DDIC-Based View, path_expr, Filter](https://help.sap.com/docs/ABAP_Cloud/abap-cloud-docs_abap-keyword-documentation_abap-for-cloud-development/abencds_path_expression_filter_v1.html?locale=en-US): filter gắn với association/path trong đúng phạm vi DDIC-based view của tài liệu.
