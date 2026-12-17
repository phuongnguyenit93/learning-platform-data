# Kiểm tra analytical privileges bằng hai phạm vi người dùng

> **Trọng tâm bài học:** Kiểm chứng mỗi người dùng thấy đúng tập dòng đã được phê duyệt, rồi giải thích chênh lệch báo cáo bằng khóa chứng từ và số tiền. **Nguyên tắc cốt lõi:** Chốt kỳ vọng độc lập cho từng phạm vi, đối chiếu cả thiếu lẫn thừa dữ liệu và giữ nguyên kiểm soát quyền; tổng bằng nhau hoặc bộ lọc trên màn hình không chứng minh phân quyền đúng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền đọc đối tượng, analytic privilege và bộ lọc nghiệp vụ trong một đường đọc HANA.
2. Lập tập khóa kỳ vọng riêng cho hai danh tính theo chính sách và cùng snapshot, năm/kỳ, tiền tệ.
3. Đối chiếu số dòng, khóa chứng từ, số tiền theo khóa và tổng có dấu để phát hiện thiếu hoặc vượt phạm vi.
4. Giải thích chênh lệch giữa hai báo cáo bằng vùng giao nhau và đúng các dòng chỉ một người được phép thấy.
5. Thiết kế ca cho phép, ca cấm và ca biên dòng 0, tập rỗng, sai lệch bù trừ mà không thay quyền.
6. Lập hồ sơ bằng chứng tối thiểu, phân biệt kỳ vọng mô phỏng với kết quả runtime và chuyển ngoại lệ đúng đầu mối.

## 1. Một báo cáo có hai tổng khác nhau chưa chắc đã sai

Người phụ trách công ty A100 nhìn thấy 1.400.000 VND. Người đối chiếu được phép xem A100 và B200 nhìn thấy 2.500.000 VND. Hai con số có thể đều đúng nếu chúng được tính trên hai tập dữ liệu mà mỗi người được phép đọc.

Ngược lại, hai người nhìn thấy cùng một tổng không chứng minh phân quyền đúng. Một người có thể mất một dòng hợp lệ nhưng lại thấy dòng không thuộc phạm vi của mình, và hai sai lệch bù nhau. Kiểm tra analytical privileges vì vậy cần bắt đầu từ **ma trận quyền đã được phê duyệt**, rồi đối chiếu tập khóa, số dòng và số tiền trong đúng phạm vi.

Bài học thuộc mạch HANA cho phân tích của `SAP_DATA_ANALYTICS`. Đích đến là giải thích và kiểm chứng dữ liệu báo cáo theo quyền, không phải học cách cấp quyền quản trị. Bộ số, tên người dùng và mã chứng từ dưới đây hoàn toàn giả lập. Không có thông tin đăng nhập, thao tác thay đổi quyền hoặc truy cập hệ thống SAP thật.

Đầu ra cần bàn giao là hồ sơ hai phạm vi ở mục 7: chính sách, tập khóa và bộ số kỳ vọng, kết quả so sánh, ngoại lệ và giới hạn bằng chứng. Không dùng việc tính đúng fixture thay cho nghiệm thu runtime của hệ thống.

## 2. Analytical privilege nằm ở đâu trong đường đọc dữ liệu?

### 2.1. Được mở view không đồng nghĩa được thấy mọi dòng

Theo tài liệu [Defining Data Access Privileges của SAP HANA Cloud](https://help.sap.com/docs/r/c2b99f19e9264c4d9ae9221b22f6f589/latest/en-US/acd770361d4945daaa2dfc701a1b308d.html), object privilege điều khiển quyền ở mức đối tượng, còn analytic privilege có thể giới hạn dữ liệu theo giá trị hoặc tổ hợp giá trị của dòng.

Trong một ca kiểm tra, cần tách ít nhất ba câu hỏi:

| Câu hỏi | Ví dụ trong bài | Bằng chứng cần có |
|---|---|---|
| Người dùng có quyền đọc đối tượng báo cáo không? | Được phép đọc calculation view huấn luyện | Xác nhận quyền đọc trên đúng đối tượng đã triển khai |
| Những dòng nào trong đối tượng thuộc phạm vi được phép? | Chỉ A100, hoặc A100 và B200 | Ma trận chính sách và cấu hình kiểm tra quyền tương ứng |
| Truy vấn báo cáo đang chọn lát dữ liệu nào? | Năm 2026, kỳ 011/012, VND | Cùng bộ lọc nghiệp vụ ở cả hai phiên |

Phân biệt này có hệ quả thực hành: đừng ghi “phân quyền đạt” chỉ vì truy vấn chạy được. Cũng đừng ghi “pipeline mất dữ liệu” chỉ vì tài khoản hẹp thấy ít hơn tài khoản rộng.

Từ ngữ trong đề bài là “analytical privileges”; tài liệu SAP thường dùng tên tính năng **analytic privileges**. Bài dùng hai cách gọi để chỉ cùng chủ đề, nhưng chỉ xét ca SQL analytic privileges trên calculation view HANA đã được chủ mô hình cấu hình phù hợp.

### 2.2. Kiểm tra đúng chế độ của calculation view

SAP mô tả thuộc tính **Apply Privileges** ở calculation view: chế độ **SQL Analytic Privileges** và chế độ **Structured Filter** là hai lựa chọn khác nhau; không coi chúng là hai tên của cùng một cấu hình. Analytic privilege cần được gán cho người dùng liên quan, trong khi structured filter có cơ chế hiệu lực khác. Xem [Apply Structured Filters or Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/bed7d1f31da44f2aaee91896a4db52fb.html?locale=en-US&state=PRODUCTION&version=2026_1_QRC).

Trong bài, người quản lý sandbox cung cấp xác nhận rằng:

- Đối tượng đích là calculation view huấn luyện, không phải bảng nguồn.
- View dùng chế độ SQL Analytic Privileges.
- Hai tài khoản thử nghiệm đã được phê duyệt để đọc view và có phạm vi dữ liệu khác nhau.
- Cấu hình hiệu lực và phiên bản đối tượng đã được chốt trước lượt kiểm tra.
- Mọi phụ thuộc được bảo vệ của view đã nằm trong phạm vi rà soát của người quản lý.

Người học ghi nhận các xác nhận đó, không tự đổi thuộc tính để làm kết quả khớp. Tên menu và công cụ có thể khác theo HANA Cloud/HANA Platform và phiên bản; dùng tài liệu tương ứng môi trường thực hành, không trộn hướng dẫn repository cổ điển với HDI.

### 2.3. Bộ lọc báo cáo không phải hàng rào phân quyền

Một story mặc định lọc A100 chỉ chứng minh truy vấn hiện tại đang chọn A100. Nó không tự chứng minh người dùng bị giới hạn ở A100 bởi lớp dữ liệu.

Có thể mô tả **kết quả kỳ vọng** bằng tập hợp:

```text
D = tập dòng của đối tượng dữ liệu tại mốc S1
F = tập dòng phù hợp bộ lọc nghiệp vụ chung
P(u) = tập dòng chính sách đã phê duyệt cho người dùng u

E(u) = D ∩ F ∩ P(u)
O(u) = tập dòng quan sát được qua đường đọc đang kiểm tra
```

Đây là mô hình kiểm chứng, không phải mô tả thứ tự thực thi vật lý của HANA. Muốn chấp nhận ca thử, cần chứng minh `O(u)` đúng với `E(u)` ở grain đã chọn, chứ không chỉ thấy một bộ lọc công ty trên màn hình.

Hai hướng sai đều quan trọng:

- **Thiếu dòng hợp lệ trong kết quả:** `E(u) − O(u)` có phần tử.
- **Thấy vượt phạm vi:** `O(u) − E(u)` có phần tử.

Hướng thứ nhất thường khiến người dùng phản ánh “thiếu số”, nhưng chưa xác định nguyên nhân là quyền hay xử lý dữ liệu. Hướng thứ hai có thể xảy ra khi tổng vẫn hợp lý và cần được ghi nhận như ngoại lệ kiểm soát truy cập, không phải thuận tiện cho đối chiếu.

## 3. Hợp đồng thử nghiệm: cùng dữ liệu, khác đúng phạm vi

### 3.1. Hai danh tính và chính sách độc lập với kết quả

Hai nhãn dưới đây đại diện cho hai người dùng thử nghiệm riêng biệt, không phải giá trị người dùng tự nhập để thay đổi quyền:

| Nhãn thử nghiệm | Vai trò nghiệp vụ giả lập | Công ty được phép | Công ty không được phép |
|---|---|---|---|
| `U_A` | Đối chiếu riêng công ty A100 | A100 | B200, C300 |
| `U_AB` | Đối chiếu nhóm A100 và B200 | A100, B200 | C300 |

`U_AB` rộng hơn `U_A`, nhưng **không phải toàn quyền**. C300 được giữ trong fixture để kiểm tra ranh giới của cả tài khoản rộng.

Ma trận trên là đầu vào được người có thẩm quyền xác nhận. Không suy chính sách bằng cách “người dùng đang thấy gì thì chắc được phép thấy cái đó”. Làm vậy biến kết quả đang cần kiểm tra thành tiêu chuẩn tự chứng minh.

### 3.2. Phạm vi nghiệp vụ cố định

| Thuộc tính | Giá trị cho lượt thử chính | Tại sao phải giữ nguyên? |
|---|---|---|
| Bộ dữ liệu | SYN-AP-01, hoàn toàn giả lập | Không ghép kết quả từ nhiều nguồn |
| Ảnh chụp | S1 | Không so dữ liệu trước/sau một lần cập nhật |
| Năm tài chính | 2026 | Kỳ 011 có thể xuất hiện ở nhiều năm |
| Kỳ tài chính | 011 và 012 | Không suy kỳ từ tháng của ngày chứng từ |
| Tiền tệ | VND | Không cộng VND với USD |
| Đại lượng | Số tiền dòng có dấu | Dòng âm vẫn thuộc tập phải kiểm tra |
| Trạng thái | Tất cả dòng fixture được coi là POSTED | Không có quy tắc lọc trạng thái ngầm |
| Đường đọc mục tiêu | Cùng một calculation view được bảo vệ | Không lấy bảng nguồn thay cho view |
| Quyền đang xét | Phạm vi công ty | Không giả định đây là toàn bộ mô hình bảo mật của SAP |

Tất cả dòng cùng nguồn giả lập, client và ledger đã cố định; bài không giả định các cột trong fixture là cấu trúc chuẩn của một bảng hoặc CDS view SAP.

Khóa `LINE_KEY` là mã dòng duy nhất do bài học đặt ra. Khi đối chiếu dữ liệu thực tế, phải dùng khóa đã được chủ dữ liệu xác nhận, có thể gồm nguồn/client/ledger/công ty/năm/chứng từ/dòng. `DOCUMENT_ID` riêng lẻ không đủ bảo đảm duy nhất qua công ty hoặc năm.

### 3.3. Điều kiện để so sánh có ý nghĩa

Hai lượt chạy phải dùng cùng đối tượng đã triển khai, cùng ảnh chụp, cùng bộ lọc và cùng định nghĩa số tiền. Chỉ khác danh tính và phạm vi đã phê duyệt.

Người vận hành giữ hai phiên thử nghiệm tách biệt và ghi nhận danh tính phía HANA mà kết nối thực sự sử dụng. Nếu hai màn hình báo cáo cùng đi qua một tài khoản kỹ thuật, hai tên đăng nhập ứng dụng chưa đủ chứng minh có hai phạm vi HANA khác nhau.

Không đổi người dùng bằng cách sửa một tham số truy vấn hoặc nhãn trên kết quả. Một literal như `'U_A'` trong CTE chỉ là dữ liệu mô phỏng; nó không đăng nhập, không đổi authorization context và không triển khai analytic privilege.

## 4. Fixture: chứng từ có số âm, số 0 và các dòng ngoài lát báo cáo

### 4.1. Mười hai dòng nguồn giả lập

Dấu chấm trong bảng là phân cách hàng nghìn; code SQL dùng số nguyên không có dấu phân cách.

| LINE_KEY | COMPANY_CODE | FISCAL_YEAR | FISCAL_PERIOD | DOCUMENT_ID | ITEM_NO | CURRENCY | AMOUNT |
|---|---|---:|---|---|---|---|---:|
| L01 | A100 | 2026 | 011 | AD01 | 001 | VND | 1.200.000 |
| L02 | A100 | 2026 | 011 | AD02 | 001 | VND | -200.000 |
| L03 | A100 | 2026 | 011 | AD03 | 001 | VND | 0 |
| L04 | A100 | 2026 | 012 | AD04 | 001 | VND | 450.000 |
| L05 | A100 | 2026 | 012 | AD04 | 002 | VND | -50.000 |
| L06 | B200 | 2026 | 011 | BD01 | 001 | VND | 900.000 |
| L07 | B200 | 2026 | 011 | BD02 | 001 | VND | -100.000 |
| L08 | B200 | 2026 | 012 | BD03 | 001 | VND | 300.000 |
| L09 | C300 | 2026 | 011 | CD01 | 001 | VND | 700.000 |
| L10 | A100 | 2025 | 011 | OLD01 | 001 | VND | 600.000 |
| L11 | B200 | 2026 | 012 | BUS01 | 001 | USD | 25 |
| L12 | A100 | 2026 | 013 | AD13 | 001 | VND | 80.000 |

Với bộ lọc nghiệp vụ của lượt thử chính, tập `D ∩ F` gồm L01–L09. L10 sai năm, L11 khác tiền tệ, L12 ngoài tập kỳ. Ba dòng đó không bị loại bởi chính sách công ty trong mọi trường hợp; chúng bị loại bởi bộ lọc nghiệp vụ hiện tại.

Điểm này giúp tránh một kết luận sai: L11 không xuất hiện trong lượt thử VND không chứng minh `U_AB` thiếu quyền B200. Nếu có một ca riêng chọn USD, L11 là dòng B200 hợp lệ đối với `U_AB`, còn `U_A` vẫn không được thấy nó.

### 4.2. Kỳ vọng theo khóa trước khi cộng tiền

| Người dùng | Tập LINE_KEY phải thấy trong lượt thử chính | Số dòng | Số chứng từ phân biệt |
|---|---|---:|---:|
| U_A | L01, L02, L03, L04, L05 | 5 | 4 |
| U_AB | L01, L02, L03, L04, L05, L06, L07, L08 | 8 | 7 |

AD04 có hai dòng nhưng một chứng từ. AD03 có số tiền bằng 0 vẫn phải có mặt trong tập khóa. Không bỏ dòng âm hoặc dòng 0 chỉ vì chúng làm báo cáo “khó đọc”.

L09 không thuộc tập của cả hai người. Việc C300 có dòng nguồn đã được xác nhận độc lập trong fixture làm ca cấm có ý nghĩa; một tổ chức không có dữ liệu phát sinh không phải mẫu duy nhất để chứng minh ranh giới phân quyền.

### 4.3. Kỳ vọng theo nhóm và theo tổng

| Người dùng | Công ty | Kỳ | Dòng | Chứng từ trong nhóm | Tổng VND có dấu |
|---|---|---|---:|---:|---:|
| U_A | A100 | 011 | 3 | 3 | 1.000.000 |
| U_A | A100 | 012 | 2 | 1 | 400.000 |
| U_AB | A100 | 011 | 3 | 3 | 1.000.000 |
| U_AB | A100 | 012 | 2 | 1 | 400.000 |
| U_AB | B200 | 011 | 2 | 2 | 800.000 |
| U_AB | B200 | 012 | 1 | 1 | 300.000 |

Đếm chứng từ theo khóa phù hợp grain. Bảng này đếm trong từng công ty/năm/kỳ; không có nghĩa luôn được cộng số chứng từ giữa những nhóm bất kỳ ở báo cáo khác.

| Chỉ số kiểm soát toàn lượt | U_A | U_AB |
|---|---:|---:|
| Số dòng | 5 | 8 |
| Số chứng từ | 4 | 7 |
| Tổng dương VND | 1.650.000 | 2.850.000 |
| Tổng âm VND | -250.000 | -350.000 |
| Tổng có dấu VND | 1.400.000 | 2.500.000 |
| Tổng trị tuyệt đối VND | 1.900.000 | 3.200.000 |

Chênh lệch `2.500.000 − 1.400.000 = 1.100.000 VND` phải giải thích được bằng đúng ba dòng B200: `900.000 − 100.000 + 300.000`. Không kết luận “chênh 1,1 triệu là do quyền” chỉ từ phép trừ; cần tập khóa và cấu hình phạm vi hỗ trợ kết luận đó.

## 5. Dựng bộ số kỳ vọng bằng SQL chỉ đọc

### 5.1. SQL sau chỉ mô phỏng chính sách, không kiểm chứng cơ chế phân quyền

Đoạn mã dùng CTE và hằng số qua `DUMMY`, không tạo bảng, view, user hoặc privilege. Toàn bộ dữ liệu trong nó là dữ liệu tổng hợp công khai của bài. Kết quả mô tả là **kết quả kỳ vọng tính từ fixture**, không phải biên bản đã chạy HANA.

Nếu chạy trong sandbox huấn luyện được cho phép, kiểm tra cú pháp theo phiên bản HANA của sandbox. Việc SQL mô phỏng trả đúng số chỉ xác nhận cách tính kỳ vọng, không chứng minh calculation view thực tế đã được bảo vệ.

```sql
WITH fixture AS (
    SELECT 'L01' AS LINE_KEY, 'A100' AS COMPANY_CODE,
           2026 AS FISCAL_YEAR, '011' AS FISCAL_PERIOD,
           'AD01' AS DOCUMENT_ID, '001' AS ITEM_NO,
           'VND' AS CURRENCY,
           CAST(1200000 AS DECIMAL(18,2)) AS AMOUNT
      FROM DUMMY
    UNION ALL
    SELECT 'L02', 'A100', 2026, '011', 'AD02', '001', 'VND', -200000 FROM DUMMY
    UNION ALL
    SELECT 'L03', 'A100', 2026, '011', 'AD03', '001', 'VND',       0 FROM DUMMY
    UNION ALL
    SELECT 'L04', 'A100', 2026, '012', 'AD04', '001', 'VND',  450000 FROM DUMMY
    UNION ALL
    SELECT 'L05', 'A100', 2026, '012', 'AD04', '002', 'VND',  -50000 FROM DUMMY
    UNION ALL
    SELECT 'L06', 'B200', 2026, '011', 'BD01', '001', 'VND',  900000 FROM DUMMY
    UNION ALL
    SELECT 'L07', 'B200', 2026, '011', 'BD02', '001', 'VND', -100000 FROM DUMMY
    UNION ALL
    SELECT 'L08', 'B200', 2026, '012', 'BD03', '001', 'VND',  300000 FROM DUMMY
    UNION ALL
    SELECT 'L09', 'C300', 2026, '011', 'CD01', '001', 'VND',  700000 FROM DUMMY
    UNION ALL
    SELECT 'L10', 'A100', 2025, '011', 'OLD01', '001', 'VND', 600000 FROM DUMMY
    UNION ALL
    SELECT 'L11', 'B200', 2026, '012', 'BUS01', '001', 'USD',     25 FROM DUMMY
    UNION ALL
    SELECT 'L12', 'A100', 2026, '013', 'AD13', '001', 'VND',   80000 FROM DUMMY
),
business_slice AS (
    SELECT *
      FROM fixture
     WHERE FISCAL_YEAR = 2026
       AND FISCAL_PERIOD IN ('011', '012')
       AND CURRENCY = 'VND'
),
expected_scope AS (
    SELECT 'U_A' AS TEST_USER, 'A100' AS COMPANY_CODE FROM DUMMY
    UNION ALL
    SELECT 'U_AB', 'A100' FROM DUMMY
    UNION ALL
    SELECT 'U_AB', 'B200' FROM DUMMY
),
test_users AS (
    SELECT 'U_A' AS TEST_USER FROM DUMMY
    UNION ALL
    SELECT 'U_AB' FROM DUMMY
),
simulated_visible AS (
    SELECT u.TEST_USER, b.*
      FROM test_users u
      CROSS JOIN business_slice b
     WHERE EXISTS (
           SELECT 1
             FROM expected_scope s
            WHERE s.TEST_USER = u.TEST_USER
              AND s.COMPANY_CODE = b.COMPANY_CODE
     )
)
SELECT TEST_USER,
       COMPANY_CODE,
       FISCAL_YEAR,
       FISCAL_PERIOD,
       CURRENCY,
       COUNT(*) AS ROW_COUNT,
       COUNT(DISTINCT DOCUMENT_ID) AS DOCUMENT_COUNT,
       SUM(AMOUNT) AS NET_AMOUNT
  FROM simulated_visible
 GROUP BY TEST_USER, COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY
 ORDER BY TEST_USER, COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY;
```

Kết quả có sáu dòng nhóm như bảng ở mục 4.3. Trong phạm vi nhóm công ty/năm/kỳ/tiền tệ của fixture, `DOCUMENT_ID` đủ để đếm chứng từ; không mang giả định đó sang nguồn thực tế chưa xác nhận khóa.

`EXISTS` được dùng để mỗi dòng chỉ xuất hiện một lần cho mỗi người dùng mô phỏng, kể cả khi một biểu diễn danh sách quyền bị lặp. Điều đó không miễn kiểm tra chất lượng danh sách quyền: mục lặp vẫn cần được ghi nhận, nhưng không nên vô tình biến nó thành nhân đôi số tiền do join.

Muốn xem bộ khóa từ **cùng một chuỗi CTE trên**, thay câu `SELECT` cuối cùng, bắt đầu tại `SELECT TEST_USER,`, bằng:

```sql
SELECT TEST_USER, LINE_KEY, COMPANY_CODE, DOCUMENT_ID, ITEM_NO, AMOUNT
  FROM simulated_visible
 ORDER BY TEST_USER, LINE_KEY;
```

Không chạy khối nhỏ một mình: tên `simulated_visible` chỉ tồn tại trong câu lệnh có CTE. Kết quả dự kiến là 13 dòng người-dòng: năm cho U_A và tám cho U_AB, không phải 13 dòng nguồn khác nhau.

### 5.2. Tại sao có hai loại đầu ra?

Đầu ra nhóm cho biết báo cáo có đúng số theo công ty/kỳ hay không. Đầu ra theo khóa cho biết những dòng tạo ra số đó có đúng quyền và đúng độ phủ hay không.

Ba lựa chọn thiết kế đáng giữ:

1. **Chốt kỳ vọng trước khi nhận kết quả.** Người rà soát không thể “hợp thức hóa” dòng B200 xuất hiện ở U_A bằng cách mở rộng danh sách sau khi thấy lỗi.
2. **Giữ cả khóa, dòng âm và dòng 0.** Mất AD03 không đổi tổng, nhưng là mất dữ liệu hợp lệ; bỏ khóa làm ngoại lệ này biến mất khỏi kiểm tra.
3. **Tách bộ lọc nghiệp vụ khỏi phạm vi quyền.** L10/L11/L12 giải thích vì sao không phải mọi dòng không xuất hiện đều là vấn đề phân quyền.

Nếu dữ liệu kỳ vọng do cùng logic đang bị nghi ngờ tạo ra, phải bổ sung xác nhận độc lập từ chủ dữ liệu hoặc fixture đã chốt. Hai chương trình cùng mắc một lỗi vẫn có thể trả cùng một con số.

## 6. Chạy ca kiểm tra hai phạm vi trong sandbox được phê duyệt

Phần này là quy trình học tập cho một sandbox đã được chuẩn bị, không phải chỉ thị thao tác hệ thống đang vận hành. Nếu chưa có đối tượng huấn luyện, hai tài khoản và phạm vi phê duyệt, chỉ làm phần mô phỏng của bài và ghi “chưa kiểm chứng runtime”.

### 6.1. Chốt đường đọc và bằng chứng đầu vào

Người phụ trách môi trường cung cấp tên đầy đủ của view, phiên bản triển khai, snapshot, hai tài khoản thử nghiệm và xác nhận phạm vi hiệu lực. Người học không tự tìm đối tượng thay thế, xin quyền rộng hoặc truy cập bảng nguồn để “kiểm tra nhanh”.

Đối chiếu trực tiếp một view đã được cấp phép khác với mở story SAC, xuất file từ báo cáo hoặc đọc bản dữ liệu đã nhập. Nếu kết quả đi qua ứng dụng, phải ghi rõ đường kết nối và danh tính HANA thực sự được dùng. Chỉ chốt kết luận cho đường đã kiểm tra.

Mô hình kiểm tra:

```mermaid
flowchart TD
    A["Chốt chính sách hai người dùng và fixture S1"] --> B["Xác nhận view, chế độ bảo vệ và phiên bản"]
    B --> C["Mở hai phiên thử nghiệm riêng biệt"]
    C --> D["Ghi danh tính hiệu lực và cùng bộ lọc nghiệp vụ"]
    D --> E["Lấy kết quả trên đúng view được phép"]
    E --> F["So tập khóa và nhóm tiền với kỳ vọng riêng"]
    F --> G{"Có thiếu, thừa hoặc khác giá trị?"}
    G -->|"Có"| H["Giữ bằng chứng tối thiểu, báo người phụ trách"]
    G -->|"Không"| I["Ghi PASS cho đúng phạm vi và đường đọc"]
    H --> J["Chỉ thử lại sau thay đổi đã phê duyệt"]
```

### 6.2. Ghi nhận danh tính, không mô phỏng đổi danh tính

Với kết nối SQL trực tiếp trong sandbox đã cho phép, truy vấn chỉ đọc sau giúp ghi nhận người dùng phiên và ngữ cảnh câu lệnh:

```sql
SELECT SESSION_USER AS SESSION_IDENTITY,
       CURRENT_USER AS STATEMENT_IDENTITY
  FROM DUMMY;
```

SAP phân biệt `SESSION_USER` với `CURRENT_USER`: ngữ cảnh `SQL SECURITY` có thể ảnh hưởng giá trị thứ hai. Xem [SESSION_USER Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/session-user-function-miscellaneous?locale=en-US). Không suy cơ chế phân quyền qua một procedure hoặc tầng ứng dụng chỉ bằng tên hiển thị trên giao diện.

Nếu chưa xác minh được mapping ứng dụng → kết nối → danh tính HANA, đánh dấu ca thử chưa đủ bằng chứng. Không sửa session context, không thay giá trị nhận dạng và không thử vượt phạm vi để tìm cách có tổng rộng hơn.

### 6.3. Dùng một hợp đồng truy vấn cho cả hai phiên

Ví dụ dưới đây là **mẫu**, không chạy nguyên văn. Người phụ trách sandbox thay tên placeholder bằng đúng view huấn luyện đã được phê duyệt và xác nhận các cột tương ứng.

```sql
SELECT COMPANY_CODE,
       FISCAL_YEAR,
       FISCAL_PERIOD,
       CURRENCY,
       COUNT(*) AS ROW_COUNT,
       SUM(AMOUNT) AS NET_AMOUNT
  FROM "<TRAINING_SCHEMA>"."<SECURED_VIEW>"
 WHERE FISCAL_YEAR = 2026
   AND FISCAL_PERIOD IN ('011', '012')
   AND CURRENCY = 'VND'
 GROUP BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY
 ORDER BY COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, CURRENCY;
```

Mẫu cố ý không thêm `COMPANY_CODE = 'A100'` vào lượt đọc chính. Nếu cả hai phiên đều tự lọc A100, ca thử chỉ đo vùng giao nhau, không đo được khác biệt chính sách giữa U_A và U_AB.

Ngược lại, việc không thêm bộ lọc công ty **không** cho phép người học dùng một bảng không được bảo vệ. Đích vẫn là view được chỉ định, nơi kiểm soát quyền phải có hiệu lực theo thiết kế.

Nếu view mục tiêu chỉ trả tổng hợp, không thể giả vờ đã so tập khóa dòng bằng kết quả đó. Cần một đường bằng chứng chi tiết được cho phép do người phụ trách cung cấp, hoặc ghi rõ giới hạn rằng chỉ mới kiểm mức tổng hợp.

### 6.4. Ba nhóm ca thử cần tách biệt

| Mã ca | Người dùng | Lát dữ liệu cần kiểm tra | Kỳ vọng từ fixture | Điều ca thử chứng minh |
|---|---|---|---|---|
| AP-01 | U_A | Lượt chính, không ép công ty | 5 khóa A100, 1.400.000 VND | Độ phủ và số tiền trong phạm vi hẹp |
| AP-02 | U_AB | Cùng lượt chính | 8 khóa A100/B200, 2.500.000 VND | Độ phủ và số tiền trong phạm vi rộng đã cho phép |
| AP-03 | Cả hai, riêng từng phiên | Phần A100 của lượt chính | Cùng 5 khóa, cùng 1.400.000 VND | Vùng giao nhau nhất quán |
| AP-04 | U_A | B200 trong lát năm/kỳ/VND đã chốt | Không có dòng chi tiết B200 | Không thấy công ty ngoài quyền của U_A |
| AP-05 | U_AB | C300 trong cùng lát | Không có dòng chi tiết C300 | Tài khoản rộng vẫn có ranh giới |
| AP-06 | Cả hai, riêng từng phiên | Kiểm lại khóa của kết quả chính | Thiếu 0, thừa 0, trùng 0 | Tổng khớp không che mất/thừa dòng |

AP-04/AP-05 chỉ là kiểm tra ranh giới trên chính view huấn luyện đã được cho phép, không phải phép dò dữ liệu hoặc đối tượng khác. Người học không cần và không được lấy nội dung thật của đơn vị ngoài phạm vi làm bằng chứng.

Trong giả định bài, hai tài khoản đều có quyền đọc view và analytic privilege áp dụng; với lát công ty không thuộc phạm vi, kỳ vọng là không thấy dòng chi tiết. Nếu hệ thống trả lỗi, ghi lỗi và để người phụ trách xác minh cấu hình; không tự chuyển lỗi thành kết quả “đã chặn đúng” khi chưa hiểu điều kiện ca thử.

Phân biệt thêm: truy vấn chi tiết không có dòng có thể trả 0 dòng; một truy vấn `COUNT(*)` không `GROUP BY` trên tập rỗng vẫn trả một dòng với số đếm 0. `SUM` trên tập rỗng không phải bằng chứng của một giá trị tiền 0 đã được đọc. Đừng gộp ba trạng thái “không có dòng”, “bị từ chối truy cập” và “tổng tiền bằng 0”.

## 7. Sản phẩm mẫu: hồ sơ đối chiếu hai phạm vi người dùng

Nhóm báo cáo cần giải thích vì sao U_A và U_AB có hai tổng khác nhau mà không mở rộng quyền của bất kỳ ai. Đầu vào là 12 dòng SYN-AP-01/S1 và chính sách ở mục 3; lượt chính giữ nguyên năm 2026, kỳ 011/012 và VND. Dùng SQL mô phỏng ở mục 5 để lập kỳ vọng, rồi áp dụng quy trình bằng chứng ở mục 6 nếu có sandbox được phép. Sản phẩm hoàn chỉnh gồm bảng khóa/nhóm ở mục 4, biên bản đã điền dưới đây và quyết định chấp nhận cho từng ca, không chỉ một ảnh chụp tổng.

### 7.1. Biên bản kỳ vọng đã điền

| Thành phần | Nội dung |
|---|---|
| Đối tượng/bộ số | View huấn luyện SYN-AP-01 tại S1; không phải SAP production |
| Chính sách | U_A chỉ A100; U_AB chỉ A100/B200; C300 cấm cho cả hai |
| Bộ lọc | Năm 2026, kỳ 011/012, VND, số tiền có dấu |
| U_A | L01–L05; 5 dòng, 4 chứng từ, 1.400.000 VND |
| U_AB | L01–L08; 8 dòng, 7 chứng từ, 2.500.000 VND |
| Vùng chung A100 | Hai bên cùng 5 khóa và cùng giá trị từng dòng |
| Phần chỉ U_AB thấy | L06/L07/L08 của B200; tổng 1.100.000 VND |
| Ranh giới ngoài quyền | U_A không có B200; U_AB không có C300 |
| Kết luận kỳ vọng | Chênh 1.100.000 VND được giải thích bởi phạm vi B200, không phải lỗi mất số |
| Giới hạn | Đây là hồ sơ kỳ vọng từ fixture; chưa phải biên bản chạy trên HANA |

Nếu có thực thi sandbox, thêm thời gian chạy, phiên bản view, danh tính, mã câu truy vấn, kết quả thực tế và người rà soát. Không điền PASS thực thi trước khi có bằng chứng.

Khi kiểm tập hợp:

- `E(U_A) − O(U_A)` phải rỗng; `O(U_A) − E(U_A)` cũng phải rỗng.
- Làm tương tự cho U_AB, đồng thời kiểm trùng khóa trước khi so như tập hợp.
- `O(U_A)` phải là tập con của `O(U_AB)` theo **chính sách cụ thể này**, cùng snapshot và bộ lọc.
- `O(U_AB) − O(U_A)` phải đúng L06/L07/L08, không phải một tập bất kỳ có tổng 1.100.000.

Quan hệ tập con không phải quy tắc cho mọi cặp vai trò. Nếu hai phạm vi chỉ giao nhau một phần, cần đối chiếu từng người với kỳ vọng riêng thay vì buộc người này luôn thấy nhiều hơn người kia.

### 7.2. Quyết định thiết kế và điều kiện chấp nhận

Ba quyết định giúp biên bản giải thích được cả số liệu lẫn ranh giới truy cập:

| Quyết định | Vì sao chọn | Bằng chứng cụ thể trong sản phẩm |
|---|---|---|
| Tách vùng chung khỏi phần chênh lệch | Hai tổng khác nhau chưa xác định dòng nào tạo chênh | A100 cùng L01–L05 và 1.400.000 VND; phần riêng U_AB đúng L06/L07/L08 và 1.100.000 VND |
| Kiểm cả ranh giới của tài khoản rộng | U_AB rộng hơn nhưng không được phép thấy mọi công ty | AP-04 không có B200 cho U_A; AP-05 không có C300 cho U_AB dù L09 tồn tại trong fixture |
| Giữ kỳ vọng và bằng chứng thực thi thành hai phần | SQL mô phỏng dùng literal không thay danh tính hoặc kiểm chứng hàng rào HANA | Biên bản ghi số kỳ vọng; kết quả sandbox chỉ được ghi đạt sau khi xác minh danh tính, đường đọc, khóa và giá trị |

Các ca sau độc lập, không cộng dồn biến thể:

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| Fixture gốc, hai chính sách và bộ lọc chính | So kết quả từng người với kỳ vọng riêng, kiểm trùng trước so tập | U_A đúng 5 khóa/4 chứng từ/1.400.000 VND; U_AB đúng 8 khóa/7 chứng từ/2.500.000 VND; giá trị từng khóa khớp |
| Fixture có L06–L09, đích là đúng view huấn luyện được phép | Chạy ca ranh giới AP-04/AP-05 theo hợp đồng | Không có dòng B200 cho U_A, không có dòng C300 cho U_AB; lỗi truy cập phải được xác minh riêng, không tự ghi đạt |
| Biến thể riêng: U_A thiếu L03, các dòng khác giữ nguyên | So tập khóa, số dòng và chứng từ trước tổng tiền | Không đạt độ phủ: 4 dòng/3 chứng từ dù tổng vẫn 1.400.000 VND; giữ bằng chứng L03, chưa quy nguyên nhân |
| Biến thể riêng: U_A có L02/L03/L04/L05/L06/L08 | Kiểm thiếu/thừa theo khóa và chính sách | Không đạt: thiếu L01, thừa L06/L08 ngoài phạm vi, có 6 dòng dù tổng vẫn khớp; không phát tán kết quả ngoài quyền |

“Đạt” trong bảng là tiêu chí cần đối chiếu, không phải tuyên bố các ca đã chạy trên HANA. Nếu chưa có runtime, kết luận bàn giao vẫn là đã kiểm kỳ vọng fixture; nếu thiếu bằng chứng chi tiết được phép, không ghi đạt phần tập khóa.

### 7.3. Ngoại lệ 1: mất dòng 0 nhưng tổng vẫn đúng

Giả sử kết quả U_A chỉ gồm L01, L02, L04, L05:

- Số tiền vẫn là 1.400.000 VND.
- Chỉ còn 4 dòng, 3 chứng từ.
- Thiếu L03/AD03, là dòng hợp lệ bằng 0.
- Kết luận: **không đạt độ phủ**, dù tổng tiền khớp.

Chưa đủ căn cứ nói analytic privilege là nguyên nhân. Có thể đường báo cáo đã loại dòng 0, hoặc một lớp biến đổi làm mất khóa. Chuyển bằng chứng khóa thiếu và điều kiện thử, không tự thêm quyền để chữa.

### 7.4. Ngoại lệ 2: tổng khớp nhưng có dòng ngoài quyền

Giả sử U_A trả đúng các khóa L02, L03, L04, L05, L06, L08. Tổng là:

```text
-200.000 + 0 + 450.000 - 50.000 + 900.000 + 300.000
= 1.400.000 VND
```

So với kỳ vọng U_A:

- Thiếu L01/A100: 1.200.000 VND.
- Thừa L06/B200 và L08/B200: tổng 1.200.000 VND.
- Có 6 dòng thay vì 5.
- Tổng có dấu không đổi nhưng cả độ phủ và ranh giới quyền đều sai.

Đây là một **biến thể kết quả tổng hợp giả định để học đối chiếu**, không phải hướng dẫn tạo hoặc khai thác lỗi quyền. Không chấp nhận chỉ vì tổng 1,4 triệu quen thuộc. Với dữ liệu thật, dừng việc phát tán kết quả có khả năng ngoài quyền, giữ mã ca thử và bằng chứng tối thiểu rồi báo đúng đầu mối bảo mật/chủ dữ liệu.

### 7.5. Ngoại lệ 3: tài khoản rộng không thấy B200

Nếu U_AB chỉ thấy đúng phần A100, tổng của nó bằng U_A. Có ít nhất hai vấn đề cần tách:

1. Dữ liệu B200 có trong snapshot của đúng đối tượng và bộ lọc đang xét không?
2. Danh tính mà kết nối dùng có đúng U_AB, và phạm vi hiệu lực có đúng chính sách đã phê duyệt không?

Không kết luận “đồng nhất số giữa hai người là thành công”. Cũng không tự đổi scope hoặc đọc bảng nguồn để phân xử. Yêu cầu người quản lý kiểm tra chính xác đường đọc và quyền hiệu lực trong phạm vi họ được phép.

## Lỗi thường gặp và cách sửa

| Sai lầm | Vì sao dẫn đến kết luận sai? | Cách kiểm tra hoặc xử lý đúng |
|---|---|---|
| Dùng tài khoản chủ mô hình thay cho U_A | Phạm vi và ngữ cảnh có thể không đại diện người dùng | Chạy đúng hai danh tính thử nghiệm được chỉ định, ghi nhận kết nối thực sự |
| Chỉ so tổng cuối cùng | Mất dòng 0 hoặc sai lệch bù nhau vẫn có thể khớp | So khóa, trùng khóa, bộ đếm và giá trị theo khóa |
| Ép A100 ở cả hai truy vấn chính | Không kích hoạt vùng khác biệt B200 trong bộ số thử | Giữ bộ lọc nghiệp vụ chung, để quyền giới hạn công ty theo thiết kế |
| Đọc một bảng khác vì có cùng tên cột | Không kiểm tra đúng hàng rào trên view báo cáo | Chỉ dùng đối tượng được phê duyệt và ghi tên đầy đủ/phiên bản |
| Coi mọi kết quả rỗng là “đã chặn đúng” | Có thể sai snapshot, bộ lọc hoặc dữ liệu nguồn vốn không phát sinh | Dùng fixture có dòng ranh giới đã biết; phân biệt lỗi truy cập và không dòng |
| Đếm DISTINCT để che dòng nhân đôi | Xóa dấu hiệu lỗi join/đường dữ liệu | Kiểm khóa trùng độc lập trước khi so tập; không khử trùng tùy tiện |
| Cộng VND với USD | Ra con số không có đơn vị nghiệp vụ hợp lệ | Cố định tiền tệ hoặc nhóm theo tiền tệ với ngữ nghĩa đã xác nhận |
| Chỉ thử tài khoản hẹp | Không biết tài khoản rộng có mất B200 hoặc thấy C300 | Kiểm cả cho phép và cấm đối với từng phạm vi |
| Giả định quyền trên màn hình đã là quyền HANA | Kết nối có thể dùng cùng tài khoản kỹ thuật | Xác nhận mapping danh tính và đường kết nối trước kết luận |
| Chia sẻ toàn bộ kết quả ngoài quyền vào ticket chung | Làm rộng thêm phạm vi người xem dữ liệu | Chỉ lưu bằng chứng tối thiểu ở nơi được phê duyệt, hạn chế nội dung nhạy cảm |

Một vai trò tên “hẹp” không đủ chứng minh quyền hiệu lực hẹp. Người phụ trách phải xét các gán quyền và phụ thuộc liên quan, không chỉ tên một role. Người học gửi yêu cầu rà soát cụ thể, không tự gỡ/gán role hoặc thay cấu hình để làm một ca thử chuyển xanh.

Tài liệu [Authorizations for Calculation Views](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/authorizations-for-calculation-views) cũng phân biệt nhu cầu quyền theo hoạt động và đối tượng. Quyền dùng để xây dựng hoặc preview nguồn không mặc nhiên là bộ quyền nên cấp cho người đọc báo cáo.

## 8. Từ HANA sang báo cáo SAP: giữ đúng giới hạn kết luận

Kết quả kiểm tra trực tiếp view HANA tại S1 chỉ trả lời cho view, phiên bản, danh tính và đường đọc đó. Nó là một phần của hồ sơ kiểm chứng sản phẩm dữ liệu, không thay toàn bộ kiểm tra phía Datasphere, BW/4HANA hoặc SAC.

Khi số trên báo cáo khác số trực tiếp ở HANA, trước hết lập bảng ngữ cảnh:

| Thành phần cần chốt | Câu hỏi cần trả lời |
|---|---|
| Đối tượng | Báo cáo có thật sự đọc cùng calculation view đã thử không? |
| Danh tính | Người dùng ứng dụng được ánh xạ thành danh tính nào ở lớp dữ liệu? |
| Lát dữ liệu | Năm/kỳ, tiền tệ, trạng thái, biến đầu vào có giống nhau không? |
| Thời điểm | Dữ liệu đang live, ở mốc nhập nào, hay là bản xuất trước đó? |
| Phép tính | Báo cáo có đổi dấu, loại dòng 0, tổng hợp hoặc quy đổi tiền tệ không? |
| Lớp bảo vệ khác | Có thêm chính sách được cấu hình ở công cụ đích cần kiểm riêng không? |

Không khẳng định quyền HANA tự động bảo vệ mọi bản sao đã xuất hoặc nhập. Nếu một sản phẩm lưu bản dữ liệu riêng, phải xác nhận chính sách và phép kiểm tương ứng sản phẩm đó. Đây là yêu cầu thiết kế kiểm chứng, không phải kết luận sẵn về một kết nối SAC/Datasphere/BW cụ thể.

Khi chưa biết mắt xích nào khác, viết “chưa xác định nguyên nhân” cùng những phần đã khớp. Đừng gọi mọi chênh lệch là “lỗi phân quyền” vì hai tài khoản trả khác số.

## Bài thực hành

Làm mỗi bài từ fixture gốc, không cộng dồn các biến thể. Phần đáp án ở cuối mục để người học tự làm trước.

### Bài 1. Điền ma trận kỳ vọng

Với bộ lọc chính của bài, liệt kê khóa, số dòng, số chứng từ và tổng VND của U_A và U_AB. Giải thích vì sao L09, L10, L11, L12 không xuất hiện, nhưng không gộp bốn lý do thành “không có quyền”.

### Bài 2. Kết quả ít dòng vẫn đúng tổng

U_A trả L01, L02, L04, L05. Viết kết luận hai câu: cái gì đã khớp, cái gì chưa đạt. Chỉ ra một bằng chứng cần chuyển cho người phụ trách mà không suy đoán nguyên nhân.

### Bài 3. Vùng chung và vùng chênh lệch

Giải thích phép kiểm A100 giữa U_A/U_AB và phép kiểm U_AB trừ U_A. Mỗi phép trả lời câu hỏi gì? Tính số dòng và số tiền của phần chỉ U_AB được thấy.

### Bài 4. Hai màn hình, một danh tính kết nối

Hai người mở hai màn hình khác nhau, cùng thấy 2.500.000 VND. Nhật ký được người quản lý cho phép xem cho biết cả hai truy vấn dùng cùng một tài khoản kỹ thuật. Có đủ căn cứ nghiệm thu hai phạm vi HANA chưa? Nêu ba thông tin cần làm rõ; không đề xuất thay đổi cấu hình quyền.

### Bài 5. Tổng khớp nhưng khóa sai

Với biến thể L02, L03, L04, L05, L06, L08 của U_A, tính tổng, tập khóa thiếu và tập khóa thừa. Nêu kết luận chấp nhận/từ chối và cách xử lý bằng chứng nếu đây không còn là dữ liệu tổng hợp.

### Bài 6. Mở một ca USD độc lập

Giữ năm 2026 và kỳ 011/012 nhưng đổi bộ lọc tiền tệ từ VND sang USD. Xác định tập khóa dự kiến của từng người. Với truy vấn chi tiết, “không có dòng” khác “số tiền bằng 0” thế nào? Không cộng kết quả ca USD vào tổng VND.

### Tự đối chiếu bài tập

<details>
<summary>Đáp án Bài 1</summary>

U_A: L01–L05, 5 dòng, 4 chứng từ, 1.400.000 VND. U_AB: L01–L08, 8 dòng, 7 chứng từ, 2.500.000 VND. L09/C300 ngoài phạm vi cả hai người dù thỏa bộ lọc nghiệp vụ. L10 bị loại vì năm 2025, L11 vì USD, L12 vì kỳ 013. Ba dòng sau không tự chứng minh một giới hạn analytic privilege theo năm, tiền tệ hay kỳ.

</details>

<details>
<summary>Đáp án Bài 2</summary>

Tổng 1.400.000 VND khớp nhưng độ phủ không đạt vì thiếu L03/AD03 có số tiền 0. Chỉ còn 4 dòng và 3 chứng từ; chưa đủ căn cứ nói nguyên nhân do analytic privilege. Chuyển mã ca, snapshot/bộ lọc, danh tính thử và khóa thiếu L03 cho người phụ trách.

</details>

<details>
<summary>Đáp án Bài 3</summary>

Vùng chung A100 phải cùng năm khóa L01–L05, cùng giá trị mỗi khóa và cùng tổng 1.400.000 VND; nó đo sự nhất quán trong phần cả hai được phép đọc. Phần chỉ U_AB thấy phải đúng L06/L07/L08, 3 dòng, 3 chứng từ, tổng 1.100.000 VND; nó giải thích chênh lệch do phạm vi B200. Chỉ một tổng chênh 1,1 triệu chưa đủ thay hai phép kiểm tập khóa.

</details>

<details>
<summary>Đáp án Bài 4</summary>

Chưa đủ. Hai tên đăng nhập ứng dụng chưa chứng minh hai danh tính/phạm vi được kiểm ở HANA. Cần làm rõ mapping danh tính của đường kết nối; đối tượng/bộ lọc/snapshot thực sự dùng; và cơ chế thực thi chính sách của hai người ở từng lớp. Ghi “chưa kiểm chứng hai phạm vi” thay vì PASS hoặc tự kết luận HANA phân quyền sai.

</details>

<details>
<summary>Đáp án Bài 5</summary>

Tổng bằng 1.400.000 VND. Thiếu L01; thừa L06 và L08 của B200; số dòng thực tế là 6 thay vì 5. Từ chối nghiệm thu do thiếu dòng hợp lệ và có dòng ngoài quyền, dù tổng tiền khớp. Với dữ liệu thật, không phát tán kết quả; giữ bằng chứng tối thiểu theo quy trình và chuyển đúng đầu mối bảo mật/chủ dữ liệu, không tự mở rộng truy cập để điều tra.

</details>

<details>
<summary>Đáp án Bài 6</summary>

U_A không có khóa USD; U_AB có L11, 1 dòng, 1 chứng từ, 25 USD. U_A không có dòng chi tiết không có nghĩa đã đọc một khoản tiền 0. Nếu dùng tổng hợp không GROUP BY, COUNT có thể là 0 trong khi SUM trên tập rỗng là NULL; cần giữ trạng thái không có dữ liệu tách khỏi giá trị tiền 0. Đây là ca độc lập, không cộng 25 USD vào 2.500.000 VND.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao có SELECT trên một view chưa đủ chứng minh phạm vi dòng đúng?
2. Vì sao bộ lọc công ty trên story không thay được phép kiểm analytic privilege?
3. Một dòng có số tiền 0 giúp phát hiện điều gì mà tổng tiền không phát hiện?
4. Khi nào hai người có tổng khác nhau là kết quả đúng?
5. Vì sao một tài khoản rộng vẫn phải có ca kiểm tra ngoài phạm vi?
6. Có thể dùng CTE gắn literal U_A để chứng minh runtime của người dùng U_A không?
7. Vì sao một truy vấn bị từ chối không tương đương một truy vấn chạy được nhưng không có dòng?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. SELECT trả lời quyền đọc đối tượng; chính sách dòng, cấu hình bảo vệ và quyền hiệu lực vẫn phải được xác nhận.
2. Bộ lọc chỉ chọn một lát dữ liệu cho truy vấn hiện tại; nó không tự chứng minh lớp dữ liệu giới hạn người dùng theo chính sách.
3. Dòng 0 vẫn mang khóa và chứng từ hợp lệ; mất nó làm sai độ phủ nhưng có thể giữ nguyên tổng tiền.
4. Khi mỗi kết quả đúng tập kỳ vọng riêng và chênh lệch giải thích bằng đúng các dòng ngoài vùng giao nhau, cùng snapshot/bộ lọc/ngữ nghĩa.
5. Rộng hơn không có nghĩa toàn quyền; U_AB phải thấy B200 nhưng vẫn không được thấy C300.
6. Không. CTE chỉ mô phỏng tập kỳ vọng bằng dữ liệu tổng hợp, không đổi danh tính hoặc kiểm chứng cấu hình analytic privilege thực tế.
7. Bị từ chối là câu truy vấn chưa được thực thi thành công theo quyền; không có dòng là một kết quả dữ liệu. Cần chốt kỳ vọng và nguyên nhân tương ứng, không coi cả hai đều là PASS mặc định.

</details>

## Checklist nghiệm thu

Một hồ sơ có thể tái kiểm tra cần có chính sách được phê duyệt, phiên bản đối tượng, hai danh tính thử, bộ lọc/snapshot, truy vấn đã dùng, tập khóa hoặc bằng chứng chi tiết được phép, bộ số kiểm soát, danh sách ngoại lệ và kết luận đúng mức.

Trước khi ghi đạt, người rà soát xác nhận:

- [ ] Đã kiểm đúng calculation view được chỉ định, không đổi đối tượng giữa hai phiên.
- [ ] Chế độ kiểm tra quyền và phạm vi hiệu lực được người có thẩm quyền xác nhận.
- [ ] Hai phạm vi dự kiến được chốt độc lập với kết quả quan sát.
- [ ] Danh tính HANA của từng đường đọc đã được xác minh.
- [ ] Snapshot, năm/kỳ, tiền tệ và định nghĩa số tiền giống nhau giữa hai lượt chính.
- [ ] Mỗi người không thiếu khóa hợp lệ, không có khóa ngoài phạm vi và không trùng khóa.
- [ ] Các giá trị theo khóa khớp, không chỉ tổng có dấu.
- [ ] Vùng chung A100 khớp; phần B200 giải thích đúng chênh lệch.
- [ ] Ca cấm có dữ liệu ranh giới được biết từ fixture hoặc xác nhận độc lập được phép.
- [ ] Trạng thái lỗi truy cập, tập rỗng và số tiền 0 được ghi tách biệt.
- [ ] Ngoại lệ được giữ và chuyển xử lý, không tự thay quyền để làm số khớp.
- [ ] Kết luận không bị suy rộng sang bản xuất hoặc sản phẩm dữ liệu chưa kiểm tra.

Nếu thiếu bằng chứng runtime, kết luận là “đã tính và đối chiếu kỳ vọng trên fixture; chưa xác minh runtime”. Nếu chỉ có số tổng hợp, nói rõ chưa kiểm tập khóa dòng. Tính trung thực của giới hạn bằng chứng là một phần chất lượng báo cáo kiểm chứng.

## Tổng kết

Kiểm analytical privileges bằng hai phạm vi không phải cuộc thi xem ai có tổng lớn hơn. Nó là phép chứng minh rằng mỗi danh tính thấy **đúng tập dữ liệu đã được phê duyệt**, tập đó tính ra đúng số, và phần khác nhau giữa hai kết quả có lời giải thích bằng khóa/chứng từ.

Trong ca SYN-AP-01, U_A đúng ở 1.400.000 VND và U_AB đúng ở 2.500.000 VND chỉ khi các tập khóa tương ứng cũng đúng. Không mở rộng quyền để làm số giống nhau; không kết luận mất dữ liệu chỉ vì phạm vi hẹp có ít dòng hơn.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu SAP chính thức; fixture, ma trận kỳ vọng và quy trình đối chiếu số trong bài là thiết kế học tập, không phải cấu hình hoặc quy trình do SAP cung cấp sẵn. Chọn đúng sản phẩm và phiên bản khi áp dụng trong sandbox.

1. [SAP HANA Cloud — Defining Data Access Privileges](https://help.sap.com/docs/r/c2b99f19e9264c4d9ae9221b22f6f589/latest/en-US/acd770361d4945daaa2dfc701a1b308d.html): phân biệt quyền đối tượng và kiểm soát dòng theo điều kiện dữ liệu.
2. [SAP HANA Cloud — Apply Structured Filters or Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/bed7d1f31da44f2aaee91896a4db52fb.html?locale=en-US&state=PRODUCTION&version=2026_1_QRC): lựa chọn Apply Privileges của calculation view và phân biệt hai cơ chế.
3. [SAP HANA Cloud — Create Static Analytic Privileges](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-business-application-studio/55aebdcf8d564412834f75b03c127a22.html): giới hạn truy cập tĩnh theo thuộc tính và điều kiện cấu hình liên quan.
4. [SAP HANA Cloud — Authorizations for Calculation Views](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-modeling-guide-for-sap-web-ide-full-stack/authorizations-for-calculation-views): quyền theo mục đích sử dụng calculation view và đối tượng nguồn.
5. [SAP HANA Cloud — SESSION_USER Function](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-sql-reference-guide/session-user-function-miscellaneous?locale=en-US): danh tính phiên và sự khác biệt với CURRENT_USER.
