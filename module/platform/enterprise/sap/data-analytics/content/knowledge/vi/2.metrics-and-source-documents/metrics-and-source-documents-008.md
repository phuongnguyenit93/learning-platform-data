# Kiểm tra quan hệ một-nhiều trước khi ghép dữ liệu

> Một phép ghép có thể chạy thành công nhưng làm một dòng chứng từ xuất hiện nhiều lần, khiến doanh thu sai hoặc chỉ sai khi người dùng thêm một chiều phân tích. Trước khi nối dữ liệu SAP, phải chứng minh số bản ghi khớp theo đúng khóa, thời gian và phạm vi của từng dòng; nhãn cardinality không thay cho bằng chứng này.

## Mục tiêu học tập

- Xác định grain của hai đầu vào và đầu ra, không suy quan hệ từ tên cột giống nhau.
- Tính số đối tác khớp 0, 1 và nhiều hơn 1 cho từng dòng nguồn cần bảo toàn.
- Giải thích được vì sao tổng đúng vẫn có thể che một phép ghép sai.
- Chọn cách bổ sung khóa, lọc phạm vi, tổng hợp hoặc phân bổ phù hợp với nghĩa nghiệp vụ.
- Lập hồ sơ nghiệm thu gồm số dòng, khóa duy nhất, số tiền có dấu và các ngoại lệ chưa khớp.

## 1. Hợp đồng của một phép ghép

Trong báo cáo SAP, yêu cầu “thêm tên khách hàng”, “thêm tổ chức bán hàng” hay “ghép khoản thu vào hóa đơn” đều có thể tạo một quan hệ một-nhiều. Mục tiêu không phải tránh mọi quan hệ một-nhiều, mà là biết quan hệ nào được phép làm thay đổi grain và số tiền nào còn được cộng sau thay đổi đó.

Trước khi vẽ mũi tên giữa hai bảng, ghi đủ hợp đồng sau:

| Nội dung | Câu hỏi phải trả lời | Ví dụ cho phép làm giàu dòng doanh thu |
|---|---|---|
| Dòng bên trái | Một dòng đại diện cho điều gì? | Một dòng doanh thu đã chuẩn hóa từ nguồn đã chốt |
| Khóa dòng trái | Những thành phần nào xác định duy nhất dòng? | Hệ nguồn, client nếu có, công ty, năm, chứng từ, dòng và ngữ cảnh sổ nếu nguồn yêu cầu |
| Dòng bên phải | Một dòng thuộc tính đại diện cho điều gì? | Hồ sơ khách hàng trong một phạm vi bán hàng và khoảng hiệu lực |
| Điều kiện khớp | Khớp theo những chiều nào? | Hệ nguồn, client, công ty, khách hàng, sales scope và ngày áp dụng |
| Grain đầu ra | Có tiếp tục là một dòng nguồn hay không? | Có; mỗi dòng nguồn được làm giàu đúng một lần |
| Thiếu đối tác | Giữ, chặn hay đưa vào ngoại lệ? | Giữ dòng tiền và đánh dấu chưa phân loại; chặn công bố nếu vi phạm ngưỡng |
| Nhiều đối tác | Đây là lỗi hay kết quả chủ ý? | Lỗi hợp đồng đối với bước làm giàu này |
| Phép đo | Số tiền nào được cộng, bằng đơn vị nào? | Doanh thu có dấu, cùng VND, không cộng qua tiền tệ khác |

Danh sách khóa ở đây là ví dụ về cách lập hợp đồng, không phải khóa chung cho mọi bảng SAP. Dòng hóa đơn, dòng bút toán và dòng chi tiết một CDS view có thể cần những khóa khác nhau. Phải xác minh đối tượng nguồn, grain đã xuất và các chiều được giữ lại trước khi viết điều kiện ghép.

Một kiểm tra bằng ảnh chụp vài dòng chỉ là bằng chứng của mẫu đó. Hợp đồng phải chịu được kỳ mới, dữ liệu đến muộn, khách hàng có thêm sales area, ngôn ngữ mới và thay đổi lịch sử thuộc tính.

## 2. Hiểu đúng quan hệ và số đối tác khớp

### 2.1. Cardinality có chiều

Nếu nhiều dòng fact cùng tham chiếu một hồ sơ khách hàng, từ fact sang hồ sơ có thể là nhiều-một. Nhìn ngược lại, một hồ sơ có nhiều dòng fact. Câu “đây là quan hệ một-nhiều” chưa đủ nếu không nói rõ bên nào là một và điều kiện khớp nào đang được xét.

Với từng dòng fact `i`, đặt `m_i` là số dòng phía phải khớp **sau toàn bộ điều kiện** về khóa, phạm vi và thời gian. Với phép làm giàu một dòng nguồn:

| Giá trị | Diễn giải | Hành động điển hình |
|---|---|---|
| `m_i = 0` | Không tìm thấy đối tác | Phân loại thiếu master, sai khóa, lệch thời gian hoặc phạm vi bị lọc |
| `m_i = 1` | Có một đối tác trong phạm vi kiểm tra | Kiểm tra tiếp đó có đúng đối tác nghiệp vụ không |
| `m_i > 1` | Một dòng nguồn có nhiều đối tác | Chặn bước làm giàu hoặc áp dụng quy tắc thay đổi grain đã được duyệt |

`m_i = 1` chưa chứng minh mọi thứ đúng: nối nhầm công ty nhưng tình cờ chỉ có một đối tác vẫn là sai. Cần cả điều kiện định danh đúng lẫn số lượng khớp đúng.

### 2.2. Số dòng và số tiền thay đổi như thế nào?

Trong một phép ghép quan hệ thông thường, nếu giữ mọi cặp khớp:

```text
INNER JOIN: số dòng đầu ra = tổng m_i
LEFT JOIN:  số dòng đầu ra = tổng max(1, m_i)

LEFT JOIN rồi SUM số tiền từ fact:
    tổng đầu ra = tổng [số tiền_i × max(1, m_i)]
```

Các công thức trên áp dụng trước `DISTINCT`, tổng hợp hoặc các phép biến đổi tiếp theo. Với dòng không khớp, LEFT JOIN vẫn giữ một dòng trái và thuộc tính phải là null. Với dòng có ba đối tác, số tiền trái xuất hiện ba lần. LEFT JOIN bảo toàn sự tồn tại của dòng trái, **không bảo đảm bảo toàn một dòng cho mỗi khóa trái**.

Ở lớp phân tích, engine có thể tổng hợp, xử lý association hoặc tối ưu phép ghép theo cấu hình. Vì vậy, phải kiểm tra cả dữ liệu quan hệ tại node và kết quả measure ở mô hình/query tiêu thụ. Không dùng công thức đếm dòng quan hệ để đoán mọi hành vi của một analytic model.

### 2.3. Khai báo không sửa dữ liệu

Trong Datasphere Graphical View, loại join, mapping và cardinality là các thuộc tính riêng. Mapping tự gợi ý theo tên cột vẫn cần kiểm tra lại. Cardinality đi vào mã tạo ra và phục vụ tối ưu, không phải thao tác tự loại dòng phải bị trùng. Xem [Create a Join in a Graphical View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/947d6d8d447f40169a720cdeaad78c8a.html?locale=en-US).

SAP cũng cảnh báo việc đặt cardinality thấp hơn quan hệ thật có thể khiến join pruning làm thay đổi kết quả measure. Chỉ khai `MANY TO ONE` sau khi có bằng chứng về điều kiện khớp, không nhằm “ép” một quan hệ nhiều-nhiều thành duy nhất. Xem [Join Cardinality](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/join-cardinality).

## 3. Những chiều thường bị bỏ quên trong dữ liệu SAP

### 3.1. Cùng mã nhưng khác ngữ cảnh

Một mã khách hàng có thể xuất hiện ở nhiều hệ nguồn, client, công ty hoặc phạm vi bán hàng. Bảng thuộc tính được xuất cho phân tích còn có thể ghép nhiều lớp tổ chức vào cùng một view. Không được cho rằng cột tên `Customer` đủ xác định một dòng vì nó là “mã SAP”.

Điều cần chứng minh là: **bộ cột trong ON có duy nhất ở phía cần duy nhất trong phạm vi sử dụng hay không**. Khóa kỹ thuật của bảng phía phải cũng chưa đủ nếu ON chỉ dùng một phần khóa đó.

### 3.2. Ngôn ngữ làm tăng số bản ghi

Một khách hàng có tên tiếng Việt và tiếng Anh là hai dòng hợp lệ trong một tập text đa ngôn ngữ. Ghép mỗi dòng fact vào cả hai bản dịch sẽ lặp số tiền. Nếu báo cáo cần một ngôn ngữ, chốt ngôn ngữ và quy tắc fallback trước khi nối; nếu cần xuất nhiều ngôn ngữ, thừa nhận grain mới và không cộng measure qua chiều ngôn ngữ như các giao dịch độc lập.

Mô hình text của Datasphere yêu cầu khóa nhận diện thành viên master cùng ngôn ngữ; text còn có thể phụ thuộc thời gian. Đó là lý do phải kiểm tra grain của text thay vì xem nó là một bảng tên duy nhất. Xem [Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html).

### 3.3. Hiệu lực và ngày tham chiếu

Cùng khóa nghiệp vụ có hai phiên bản liên tiếp không nhất thiết là dữ liệu trùng. Nếu doanh thu phải theo thuộc tính tại ngày hạch toán, ghép theo ngày đó. Nếu báo cáo muốn phân loại lại theo cơ cấu hiện hành, dùng mốc hiện hành đã chốt và công bố rõ đó là một cách nhìn khác.

Trong ví dụ của bài, khoảng hiệu lực dùng quy ước nửa mở `[valid_from, valid_to)`: lấy đầu, không lấy cuối. Khi triển khai, phải ánh xạ theo quy ước thật của đối tượng SAP; không tự chuyển mọi end date của nguồn thành loại trừ.

Hai khoảng chồng lấn tạo hai đối tác cho một ngày. Chọn tùy tiện bản “mới nhất” che mất vấn đề nếu nghiệp vụ chưa quy định ưu tiên. Một ca kiểm tra bắt buộc là đúng ngày bàn giao giữa hai phiên bản, không chỉ một ngày nằm giữa khoảng.

### 3.4. Trạng thái, loại quan hệ và quyền

Bảng document flow có thể có nhiều quan hệ hợp lệ cho một chứng từ: tham chiếu gốc, hủy, điều chỉnh hoặc liên kết dòng. Ghép không chọn loại quan hệ có thể vừa nhân bản vừa gán sai nghĩa. Bảng mapping có bản nháp và bản đã duyệt cũng cần quy tắc chọn trạng thái.

Quyền truy cập làm tập đối tác nhìn thấy thay đổi theo người dùng. Kiểm tra master bằng tài khoản quản trị không chứng minh người dùng báo cáo có cùng độ phủ. Tuy nhiên, không được mở rộng quyền để “sửa” dòng mất khớp; phải xác định phạm vi được phép, cơ chế phân quyền và cách giữ measure đúng trong phạm vi đó.

## 4. Quy trình kiểm chứng trước và sau phép ghép

```mermaid
flowchart TD
    A["Chốt grain và số tiền cần bảo toàn"] --> B["Xác minh khóa fact và phạm vi nguồn"]
    B --> C["Viết ON cùng bộ lọc thời gian và ngôn ngữ"]
    C --> D["Đếm đối tác khớp cho từng dòng fact"]
    D --> E{"Có dòng khớp nhiều hơn một?"}
    E -->|Có| F["Phân tích thiếu khóa, lịch sử hoặc quan hệ nhiều-nhiều"]
    F --> C
    E -->|Không| G{"Có dòng không khớp?"}
    G -->|Có| H["Giữ ngoại lệ và quyết định độ phủ"]
    G -->|Không| I["Đối soát dòng, khóa, tổng và phân nhóm"]
    H --> I
    I --> J["Thử drilldown, quyền và dữ liệu biên"]
    J --> K["Chốt hợp đồng và bằng chứng nghiệm thu"]
```

### 4.1. Profiling riêng từng đầu vào

Ghi số dòng, số khóa duy nhất, khóa null/rỗng, kiểu dữ liệu và trùng khóa trước khi ghép. Nếu fact đã có hai bản giao của cùng khóa nguồn mà chưa giải quyết replay, không thể dùng số dòng tăng sau join để phân biệt lỗi nạp và lỗi ghép.

Không nối mã số dạng chuỗi với số nguyên bằng phép chuyển kiểu ngầm rồi cho rằng chúng tương đương. Các mã có số 0 ở đầu, hệ quy chiếu và phạm vi khác nhau cần chuẩn hóa theo hợp đồng. Không nối khóa tổng hợp bằng một chuỗi không escape vì các tổ hợp khác nhau có thể sinh cùng chuỗi.

### 4.2. Đếm theo đúng điều kiện ON

Đếm trùng phía phải theo khóa dự kiến giúp phát hiện rủi ro, nhưng chưa đủ với join theo khoảng thời gian: phải đếm đối tác cho **mỗi dòng fact và ngày của nó**. Một master có nhiều dòng lịch sử vẫn an toàn nếu tại ngày cần dùng chỉ một dòng khớp.

SQL dưới đây minh họa trên hai bảng chuẩn hóa do nhóm dự án tự đặt tên. `fact_row_id` là định danh không rỗng, duy nhất của dòng fact sau khi kiểm chứng khóa nguồn. `profile_id` không rỗng ở mỗi dòng hồ sơ, để phân biệt không khớp với một đối tác có thuộc tính null. Đây không phải tên bảng hoặc code triển khai trực tiếp lên SAP production.

```sql
WITH match_count AS (
    SELECT
        f.fact_row_id,
        COUNT(d.profile_id) AS matches
    FROM fact_revenue f
    LEFT JOIN customer_profile d
      ON  d.source_system = f.source_system
      AND d.source_client = f.source_client
      AND d.company_code = f.company_code
      AND d.customer_id = f.customer_id
      AND d.sales_scope = f.sales_scope
      AND f.posting_date >= d.valid_from
      AND f.posting_date < d.valid_to
    GROUP BY f.fact_row_id
)
SELECT matches, COUNT(*) AS fact_rows
FROM match_count
GROUP BY matches;
```

Không dùng `COUNT(*)` làm số đối tác trong LEFT JOIN: một fact không khớp vẫn tạo một dòng kết quả, nên `COUNT(*)` có thể bằng 1. Cũng không dùng `COUNT(d.customer_name)` nếu tên được phép null: nó có thể báo không khớp dù hồ sơ đã tồn tại.

Truy vấn này giả định các trường khóa trong hợp đồng không null và phạm vi đọc được xác định. Nếu nguồn cho phép null, phải quyết định null là thiếu dữ kiện hay một giá trị nghiệp vụ; SQL equality thông thường không coi hai null là bằng nhau.

### 4.3. Đối soát đa chiều

Tối thiểu ghi lại:

- Số dòng fact gốc và số khóa fact duy nhất.
- Số dòng kết quả cùng số khóa fact duy nhất còn lại.
- Phân phối số đối tác khớp 0/1/nhiều và danh sách khóa có vấn đề.
- Tổng số tiền có dấu theo công ty, tiền tệ, kỳ và nguồn.
- Tổng riêng phần dương và phần âm nếu chứng từ đảo có thể che nhân bản.
- Các dòng thiếu master, số tiền bị ảnh hưởng và quyết định công bố.

Đối chiếu ở cùng cutoff, cùng phạm vi quyền, cùng công thức dấu và cùng mức tiền tệ. Đừng kết luận lỗi join khi hai lượt kiểm tra dùng dữ liệu nguồn thay đổi giữa chừng; lưu mốc nạp hoặc tập khóa ổn định để tái lập.

## 5. Sản phẩm mẫu: phép làm giàu làm sáu dòng thành mười hai

### 5.1. Bối cảnh và dữ kiện

Nhóm cần phân loại doanh thu có dấu theo hồ sơ khách hàng trong đúng phạm vi bán hàng tại ngày hạch toán. Nguồn đã được đối soát, chỉ có một tiền tệ VND. Các số tiền dưới đây tính bằng **triệu VND**; tên bảng, mã khách hàng và mã phạm vi là dữ liệu giả lập để học.

Grain fact đã chốt là một dòng doanh thu nguồn, không phải một dòng cho mỗi hồ sơ khách hàng. Tất cả dòng cùng hệ nguồn/client; bảng giữ chúng như các trường khóa dù không lặp trong bảng minh họa.

| Fact | Công ty | Khách hàng | Sales scope | Chứng từ mẫu | Doanh thu có dấu |
|---|---|---|---|---|---:|
| F1 | A | C10 | S1 | Hóa đơn ban đầu | +100 |
| F2 | A | C10 | S1 | Dòng đảo của F1 | −100 |
| F3 | A | C20 | S1 | Hóa đơn hợp lệ khác | +20 |
| F4 | B | C30 | S1 | Hóa đơn hợp lệ | +80 |
| F5 | B | C40 | S2 | Hóa đơn hợp lệ | +40 |
| F6 | B | C50 | S1 | Hóa đơn hợp lệ | +30 |

Kỳ vọng nguồn: A = `100 − 100 + 20 = 20`; B = `80 + 40 + 30 = 150`; toàn phạm vi = `170`. F1 và F2 vẫn phải giữ để giải thích lịch sử; không được bỏ chúng chỉ vì tổng ròng bằng 0.

View hồ sơ đã chuẩn hóa cho dự án có các bản ghi sau. Đây là grain của **view làm giàu**, không tuyên bố tổ hợp này là khóa chuẩn của mọi master customer SAP.

| Công ty–khách hàng | Các sales scope có hồ sơ hiệu lực tại ngày fact | Số đối tác nếu quên sales scope | Số đối tác khi khớp đầy đủ |
|---|---|---:|---:|
| A–C10 | S1, S2, S3 | 3 | 1 cho F1 và F2 |
| A–C20 | S1 | 1 | 1 |
| B–C30 | S1, S2 | 2 | 1 |
| B–C40 | S1, S2 | 2 | 1 cho scope S2 của F5 |
| B–C50 | S1 | 1 | 1 |

Điều kiện sai đã dùng hệ nguồn, client, công ty và khách hàng nhưng bỏ sales scope. Các hồ sơ hiện tại có ngày hiệu lực không chồng lấn; do đó nguyên nhân chính của ca này là thiếu chiều phạm vi, không phải lỗi lịch sử.

### 5.2. Tính độc lập kết quả sai

| Fact | Số đối tác ở join sai | Đóng góp vào tổng sai | Đóng góp đúng |
|---|---:|---:|---:|
| F1 | 3 | +300 | +100 |
| F2 | 3 | −300 | −100 |
| F3 | 1 | +20 | +20 |
| F4 | 2 | +160 | +80 |
| F5 | 2 | +80 | +40 |
| F6 | 1 | +30 | +30 |
| **Tổng** | **12 dòng kết quả** | **290** | **170** |

Join sai vẫn có sáu `fact_row_id` khác nhau, nên chỉ đếm khóa duy nhất sẽ không bắt được số tiền bị lặp. Tổng A còn đúng 20 vì phần +100/−100 cùng bị nhân ba; B sai từ 150 thành 270. Nếu chỉ hai fact F1/F2 bị nhân, tổng doanh thu toàn bộ vẫn có thể giữ 170 dù số dòng tăng. Vì vậy, tổng khớp không chứng minh cardinality đúng.

### 5.3. Phương án sửa và hồ sơ bàn giao

Bổ sung sales scope vào ON theo hợp đồng, cùng các trường hệ nguồn/client/công ty/khách hàng và ngày hiệu lực. Sau sửa, kiểm tra lại toàn bộ tập: sáu dòng nguồn, sáu dòng kết quả, sáu khóa fact duy nhất, mỗi dòng đúng một hồ sơ. Không chỉ thử riêng F4 để thấy số tiền giảm.

Hồ sơ nghiệm thu mẫu:

| Mục | Quy tắc/kết quả cần có |
|---|---|
| Grain đầu ra | Một dòng doanh thu nguồn được làm giàu một lần |
| Khóa fact | Khóa nguồn đầy đủ đã xác minh, có `fact_row_id` để profiling |
| Khóa/điều kiện hồ sơ | Hệ nguồn, client, công ty, khách hàng, sales scope, ngày trong khoảng hiệu lực |
| Loại join | LEFT để giữ measure và công khai thiếu hồ sơ; kiểm soát chất lượng riêng |
| Phân phối khớp | `m=0`: 0 dòng; `m=1`: 6 dòng; `m>1`: 0 dòng |
| Khối lượng đầu ra | 6 dòng; 6 khóa fact duy nhất |
| Tiền và dấu | A=20; B=150; tổng=170 triệu VND; không đổi dấu F2 |
| Phép thử drilldown | Thêm/bỏ tên khách hàng, sales scope, công ty; tổng theo cùng phạm vi vẫn đúng |
| Quyền | Tài khoản A chỉ thấy các fact A được phép; không suy tổng B từ dữ liệu phụ |
| Điều kiện công bố | Lưu SQL/model version, cutoff, profiling và chênh lệch bằng 0 |

Ba quyết định thiết kế cần giải thích:

1. **Giữ dòng tiền làm trục bảo toàn.** Không xóa fact để đạt một tổng đẹp; hồ sơ thiếu là trạng thái chất lượng dữ liệu, không phải doanh thu bằng 0.
2. **Chọn đúng hồ sơ bằng ngữ nghĩa.** Bổ sung scope là hợp lệ vì nguồn fact có scope và nghiệp vụ cần chính phạm vi đó. Nếu nguồn không có scope, phải tìm nguồn ánh xạ hoặc đổi yêu cầu, không chọn bản đầu tiên.
3. **Kiểm chứng cả thành phần dương/âm và drilldown.** Cặp đảo làm tổng A “miễn nhiễm” với một số lỗi nhân bản. Đếm dòng và đối chiếu từng fact vẫn bắt được lỗi mà tổng ròng bỏ sót.

### 5.4. Nhánh ngoại lệ: hồ sơ chưa đến hoặc chồng hiệu lực

Giữ nguyên sáu fact, giả sử riêng hồ sơ B–C50–S1 chưa được nạp. Với LEFT JOIN đúng, đầu ra vẫn có sáu dòng và tổng 170, trong đó F6 chưa phân loại, số tiền 30. Kết quả phân nhóm hồ sơ đã biết là 140 và nhóm chưa phân loại là 30. Không được dùng INNER JOIN rồi báo doanh thu chỉ 140 mà không công khai dòng mất.

Nếu điều kiện công bố yêu cầu 100% hồ sơ, pipeline phải báo chưa đạt dù tổng 170 đã bảo toàn. Nếu được phép công bố có điều kiện, nhãn chưa phân loại và mức ảnh hưởng phải nhìn thấy. Khi master đến muộn, nạp lại được phép bổ sung thuộc tính nhưng không tạo thêm fact hay tăng tổng.

Một nhánh khác: B–C30–S1 có hai khoảng hiệu lực cùng phủ ngày của F4. Bổ sung sales scope vẫn còn `m_F4=2`. Chặn làm giàu cho khóa này và sửa lịch sử theo người có quyền; không hạ cardinality thành MANY TO ONE rồi hy vọng engine loại một dòng.

## 6. Chọn cách xử lý theo bản chất quan hệ

### 6.1. Thiếu khóa thì bổ sung đúng khóa

Nếu phía phải duy nhất theo khách hàng+công ty+scope nhưng ON bỏ scope, giải pháp là bổ sung phạm vi đúng. Tuy nhiên, nếu scope không tồn tại trong fact hoặc không có nghĩa tương ứng, không được tự gán để làm số lượng khớp thành một.

Đối với text, tạo tập một bản dịch đã chọn theo chính sách: ưu tiên ngôn ngữ yêu cầu, sau đó ngôn ngữ dự phòng nếu thiếu. Chính sách phải cho tối đa một bản được chọn trên một thành viên/ngày. Chỉ dùng bộ lọc `language IN ('vi','en')` vẫn có thể cho hai dòng.

### 6.2. Hai tập fact thì đưa về grain chung trước

Giả sử một hóa đơn có hai dòng bán hàng tổng 150 và ba dòng thu tiền tổng 100. Nối hai tập chỉ theo hóa đơn tạo `2×3=6` dòng. Nếu cộng lại, doanh thu thành 450 và tiền thu thành 200. Đây không phải do SAP “cộng sai”, mà do mỗi dòng ở một phía được lặp theo số đối tác phía kia.

Nếu đầu ra cần một dòng theo hóa đơn, tổng hợp riêng hai phía về đúng khóa hóa đơn, công ty và tiền tệ đã chốt, rồi nối hai tập duy nhất. Kết quả cần là 150 và 100. Nếu cần phân bổ tiền thu cho từng dòng hàng, phải có quy tắc phân bổ; tổng hợp không tạo ra quan hệ phân bổ vốn chưa có.

Không chọn grain chi tiết hơn dữ kiện có thể hỗ trợ. Ví dụ không thể so doanh thu theo ngày hóa đơn với tiền thu theo ngày thu bằng cách nối hai cột đều tên `date` rồi coi đó là một chỉ tiêu cùng ngày.

### 6.3. Quan hệ nhiều-nhiều có thể là chủ ý

Một khoản 100 được phân cho hai trung tâm với tỷ trọng 60% và 40% có đầu ra hai dòng 60/40. Đây là thay đổi grain hợp lệ nếu:

- Định nghĩa rõ đơn vị được phân bổ, chiều đích và kỳ hiệu lực.
- Tỷ trọng hợp lệ trong phạm vi phân bổ có tổng bằng 1, hoặc có quy tắc phần chưa phân rõ ràng.
- Không đồng thời giữ measure gốc 100 như measure được cộng qua hai dòng.
- Có kiểm tra bảo toàn tổng và quyền ở cả đối tượng gốc lẫn chiều được phân.

Hai hồ sơ khách hàng do thiếu scope không phải quy tắc phân bổ. Chia đều số tiền cho số đối tác khớp để “cứu” tổng là bịa ngữ nghĩa nếu nghiệp vụ chưa duyệt.

### 6.4. DISTINCT, MAX và ROW_NUMBER không phải thuốc chữa chung

`SELECT DISTINCT` loại các dòng giống nhau theo tập cột đang chọn. Khi thêm tên hồ sơ, hai dòng có thể không còn giống; khi bỏ khóa fact, hai giao dịch hợp lệ cùng số tiền lại có thể bị gộp. `SUM(DISTINCT amount)` cũng sai với hai hóa đơn thật có cùng giá trị.

`MAX` hay lấy dòng đầu có thể làm tổng tình cờ đúng nhưng gán sai phân loại. Chọn một phiên bản bằng thứ tự chỉ hợp lệ khi có quy tắc nghiệp vụ đầy đủ, trường thứ tự đáng tin và tie-break rõ ràng. Lưu dấu vết bản bị loại và kiểm tra trường hợp đồng hạng.

## 7. Kiểm chứng ở CDS, Datasphere, BW/4HANA và SAC

Ở CDS, association to-many có thể làm một dòng nguồn tạo nhiều dòng kết quả khi được resolve. Không chỉ thử query không lấy trường target; thử cả đường truy cập có dùng association. SAP mô tả rủi ro cardinality khai sai trong [CDS View Entity — Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality).

Ở Datasphere, xem mapping, SQL preview và data preview tại từng node. Một dataset chưa có dòng lỗi không xác nhận mọi tổ hợp scope/ngôn ngữ sẽ duy nhất. Nếu dùng association ngữ nghĩa thay vì nối vật lý ngay, vẫn phải chứng minh khóa và kiểm tra kết quả analytic model khi drilldown.

Ở BW/4HANA hoặc CompositeProvider, đừng bật unique join chỉ vì muốn cải thiện tốc độ. Kiểm tra cardinality thực tế theo các join columns và kết quả query sau điều hướng. Hướng dẫn SAP về [Unique/Non-Unique Join](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361383311.html) nêu rằng khai unique khi dữ liệu không duy nhất có thể trả kết quả sai. Dùng tài liệu phù hợp release và loại provider đang chạy; không sao chép tùy chọn của một phiên bản cũ sang mọi hệ thống.

Ở SAC, thử cùng measure khi chỉ xem tổng, khi thêm công ty/khách hàng/text, và khi áp dụng bộ lọc được phép. Phép tính ở story không nên bù cho fact bị nhân bản bên dưới. Không kết luận đã sửa chỉ vì một widget dùng aggregation khác làm số hiện ra đúng.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai/biểu hiện | Hệ quả hoặc nguyên nhân | Cách sửa cụ thể |
|---|---|---|
| Ghép theo mã khách hàng vì hai cột cùng tên | Khớp lẫn công ty, scope hoặc hệ nguồn | Viết bộ khóa/phạm vi chuẩn và profiling số đối tác |
| Dùng LEFT JOIN rồi tin mỗi fact còn một dòng | Fact có thể vẫn bị lặp theo nhiều hồ sơ | Đếm kết quả trên từng `fact_row_id`, không chỉ kiểm tra mất dòng |
| Chỉ kiểm tra tổng ròng | Cặp +100/−100 bị nhân cùng nhau vẫn triệt tiêu | Đếm dòng, so từng fact và tổng phần dương/âm |
| Đặt cardinality to-one để ép hết trùng | Optimizer dựa vào khai báo không đúng dữ liệu | Sửa điều kiện/dữ liệu; khai metadata theo bằng chứng |
| Lọc ngôn ngữ ở WHERE sau LEFT JOIN | Fact không có bản dịch có thể bị loại khỏi kết quả | Chốt ngôn ngữ ở tập target/ON và chính sách thiếu text; thử ca không khớp |
| Nối hai tập fact theo số hóa đơn | Tích số dòng nhân cả hai measure | Tổng hợp riêng về grain chung hoặc thiết kế phân bổ có phê duyệt |
| Dùng DISTINCT amount để sửa tổng | Loại cả hai giao dịch thật có cùng tiền | Bảo toàn khóa dòng, sửa join tại nguyên nhân |
| Chọn bản mới nhất bỏ qua ngày nghiệp vụ | Gán lịch sử theo thuộc tính sai thời điểm | Chốt temporal contract, kiểm tra khoảng chồng lấn và ngày biên |
| INNER JOIN bỏ master chưa nạp | Doanh thu mất nhưng hệ thống vẫn trả một tổng hợp lệ | Giữ ngoại lệ/độ phủ, chọn điều kiện công bố minh bạch |

## 9. Bài thực hành

Các bài dưới đây độc lập; không cộng dữ kiện giữa các bài. Đơn vị tiền là triệu VND.

### Bài 1. Tính tác động của số đối tác

Ba fact có số tiền `+60`, `−20`, `+40`; số đối tác sau ON lần lượt là `2`, `1`, `0`. Dùng LEFT JOIN và chưa tổng hợp/loại trùng. Tính số dòng kết quả, số khóa fact còn lại, tổng nguồn, tổng sau ghép, số tiền chưa có hồ sơ. Đề xuất bộ kết quả kỳ vọng nếu yêu cầu là một hồ sơ cho mỗi fact.

### Bài 2. Chọn text đúng ngôn ngữ và ngày

Fact M có ngày tham chiếu 15/07. Target có T1: tiếng Việt, hiệu lực 01/01–01/07; T2: tiếng Việt, 01/07–01/01 năm sau; T3: tiếng Anh, 01/01–01/01 năm sau. Các khoảng dùng `[from,to)`. Yêu cầu bản tiếng Việt tại ngày fact, fallback sang tiếng Anh nếu không có tiếng Việt. Viết tập đối tác đúng cho M và kết quả đúng tại ngày 01/07. Thiết kế thêm ca phát hiện hai bản tiếng Việt cùng hiệu lực; không tự chọn một bản.

### Bài 3. Nối hai tập fact

Hóa đơn X có hai dòng doanh thu 80 và 70. Có ba dòng thu tiền 50, 30, 20. Hai tập chỉ có quan hệ ở cấp hóa đơn, không có quan hệ phân bổ đến dòng hàng. Yêu cầu báo cáo một dòng theo hóa đơn: doanh thu, tiền thu và chênh lệch. Tính kết quả nối thô và viết phương án dữ liệu/đầu ra đúng. Nêu vì sao không được đưa tiền thu “đúng từng dòng hàng” từ dữ kiện này.

### Bài 4. Tổng đúng nhưng grain sai

Fact A1=+100, A2=−100 cùng khách hàng; B1=+70 thuộc khách hàng khác. Target trả ba đối tác cho A1/A2 và một cho B1. Hệ thống báo tổng 70 và cho rằng đạt. Lập bảng ít nhất bốn tiêu chí nghiệm thu, gồm ca mở drilldown và tình huống target của B1 bị mất. Giải thích cần chặn hay công bố có điều kiện khi hợp đồng bắt buộc độ phủ 100%.

## 10. Câu hỏi tự kiểm tra

1. Vì sao nói quan hệ nhiều-một luôn phải gắn với hướng nhìn và một điều kiện khớp cụ thể?
2. `COUNT(*)` bằng 1 sau LEFT JOIN có chứng minh có một đối tác target không?
3. Tại sao hai dòng text khác ngôn ngữ không phải dữ liệu trùng cần xóa, nhưng có thể làm sai doanh thu?
4. Khi nào pre-aggregation trước join là hợp lệ, và khi nào nó che mất yêu cầu cần giải quyết?
5. Vì sao cần thử query thêm thuộc tính target, không chỉ thử tổng khi đánh giá cardinality khai trong mô hình?

## 11. Đáp án gợi ý

<details>
<summary>Đối chiếu Bài thực hành</summary>

**Bài 1.** LEFT JOIN cho `2+1+1=4` dòng, vẫn ba khóa fact. Tổng nguồn=`60−20+40=80`; tổng sau ghép=`120−20+40=140`. Fact +40 chưa có hồ sơ nhưng vẫn có trong tổng. Yêu cầu một hồ sơ/fact cần: không có dòng khớp nhiều, không thiếu hồ sơ nếu bắt buộc 100%, ba dòng đầu ra, ba khóa, tổng 80; phải sửa target/ON và bổ sung hồ sơ chứ không xóa fact +40.

**Bài 2.** Tại 15/07, T2 là bản Việt duy nhất hợp lệ; T1 hết hiệu lực, T3 chỉ dùng nếu không có bản Việt. Tại 01/07 vẫn chọn T2 vì quy ước lấy đầu, loại cuối. Thêm T4 tiếng Việt hiệu lực 01/06–01/08 khiến ngày 15/07 khớp cả T2/T4: kỳ vọng báo nhiều đối tác và không tự nghiệm thu. Fallback không được tạo hai dòng khi bản Việt đã có.

**Bài 3.** Nối thô có sáu dòng: mỗi dòng doanh thu lặp ba lần, nên doanh thu 450; mỗi khoản thu lặp hai lần, nên tiền thu 200. Phương án đúng là tổng hợp riêng từng tập theo khóa hóa đơn đầy đủ và cùng tiền tệ, rồi kiểm tra mỗi phía còn đúng một dòng/khóa trước khi ghép. Trong bài, X đã nằm trong một phạm vi nguồn/công ty/tiền tệ duy nhất; trong hệ thống thật không được chỉ dùng mã X nếu mã này chưa đủ định danh.

| Hóa đơn trong phạm vi đã chốt | Dòng sau ghép đúng | Doanh thu | Tiền thu | Chênh lệch doanh thu − tiền thu |
|---|---:|---:|---:|---:|
| X | 1 | 150 | 100 | 50 |

Dữ kiện không chỉ ra 50 thuộc item 80 hay 70; nếu cần phân bổ phải có quy tắc được duyệt, không suy từ Cartesian pairs. Giữ dấu vết tới hai dòng doanh thu và ba dòng thu tiền để giải thích hai số tổng, nhưng không dùng các dòng truy vết này như một fact cộng được ở grain item.

**Bài 4.** Bảng nghiệm thu có thể là:

| Tiêu chí | Kỳ vọng đúng | Kết quả join đang lỗi |
|---|---|---|
| Số dòng/khóa | 3 dòng, 3 khóa | 7 dòng, 3 khóa |
| Đối tác theo fact | 1/1/1 | 3/3/1; không đạt |
| Tổng nguồn và phần có dấu | +170 và −100, ròng 70 | +370 và −300, ròng 70; ròng che lỗi |
| Drilldown hồ sơ | Một phân loại đúng cho mỗi fact | A1/A2 hiện ở ba hồ sơ; không đạt |
| Mất target B1 | Giữ B1 trong nhóm chưa phân loại, tiền 70; độ phủ lỗi | INNER JOIN sẽ làm mất 70; LEFT vẫn giữ nhưng phải báo chất lượng |

Với độ phủ bắt buộc 100%, trường hợp mất target B1 phải chặn công bố đạt chuẩn cho tới khi xử lý. Chỉ công bố có điều kiện nếu chính sách này được duyệt lại rõ ràng; không đổi yêu cầu bằng một bộ lọc âm thầm.

</details>

<details>
<summary>Đối chiếu Câu hỏi tự kiểm tra</summary>

1. Nhiều fact có thể trỏ một master, nhưng một master có nhiều fact; thiếu scope hoặc ngày có thể làm target thành nhiều. Chỉ điều kiện ON đầy đủ mới xác định số đối tác cần chứng minh.
2. Không. Dòng trái không khớp vẫn sinh một dòng với target null. Đếm trường định danh target không null và đối chiếu khóa fact để phân biệt 0 với 1.
3. Mỗi bản dịch là một bản ghi hợp lệ tại grain thành viên+ngôn ngữ. Nếu đưa cả hai vào cùng fact và cộng tiền qua các bản dịch, một giao dịch bị tính hai lần.
4. Hợp lệ khi hai phía được đưa về grain chung mà đầu ra thực sự yêu cầu, với phép tổng hợp phù hợp. Không hợp lệ nếu nó xóa dimension cần phân tích hoặc giả vờ đã phân bổ khoản thu tới item mà chưa có quy tắc.
5. Việc dùng thêm target có thể buộc thực hiện quan hệ hoặc đổi cách engine xử lý query. Kiểm thử này phát hiện kết quả phụ thuộc đường truy cập/cardinality sai; metadata không được coi là bằng chứng thay dữ liệu.

</details>

## 12. Checklist nghiệm thu phép ghép

- [ ] Grain và khóa của từng đầu vào, đầu ra đã được ghi và người sở hữu dữ liệu xác nhận.
- [ ] Fact đã kiểm tra khóa duy nhất, replay và trường khóa null trước khi ghép.
- [ ] Điều kiện ON giữ đầy đủ hệ nguồn, tổ chức và phạm vi nghiệp vụ cần thiết.
- [ ] Ngôn ngữ, fallback và ngày tham chiếu được xác định, có thử ngày biên.
- [ ] Phân phối số đối tác 0/1/nhiều được đo trên từng fact sau toàn bộ điều kiện.
- [ ] Dòng khớp nhiều có nguyên nhân và quyết định xử lý, không bị che bằng DISTINCT/MAX.
- [ ] Dòng không khớp có danh sách, số tiền ảnh hưởng và chính sách công bố rõ ràng.
- [ ] Số dòng, khóa duy nhất, tổng dương/âm và tổng ròng khớp theo công ty/tiền tệ/kỳ.
- [ ] Cardinality khai trong mô hình phản ánh dữ kiện và hợp đồng, không dùng để ép kết quả.
- [ ] Query đã thử khi thêm/bỏ thuộc tính target và các chiều drilldown được hỗ trợ.
- [ ] Có thử quyền đại diện, không sửa số liệu bằng mở rộng quyền ngoài yêu cầu.
- [ ] Bằng chứng gắn với model/query version, cutoff và cách tái lập trên dữ liệu đã chốt.

## 13. Ghi nhớ

Một phép ghép được nghiệm thu khi giữ đúng nghĩa và cấp chi tiết của các phép đo, không chỉ khi trả một con số đẹp. Phải biết từng dòng nguồn khớp bao nhiêu đối tác, vì sao khớp, ngoại lệ được xử lý thế nào và kết quả có còn đúng khi đổi góc nhìn phân tích hay không.

Các nguồn dưới đây giải thích cơ chế sản phẩm. Mọi số liệu, mã khách hàng và bảng chuẩn hóa trong bài là tình huống giả lập; kết quả kỳ vọng đã tính theo dữ kiện nêu, không phải bằng chứng một tenant SAP thật đã được kiểm thử.

## Tài liệu tham khảo

1. [SAP Datasphere — Create a Join in a Graphical View](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/947d6d8d447f40169a720cdeaad78c8a.html?locale=en-US): tra loại join, mapping, cardinality và kiểm tra node trong Graphical View.
2. [SAP HANA Cloud — Join Cardinality](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/join-cardinality): tra tác động của cardinality tới tối ưu/pruning và rủi ro khi khai không phản ánh dữ liệu.
3. [ABAP CDS View Entity — Cardinality](https://help.sap.com/docs/abap-cloud/abap-keywords/cds-ddl-cds-view-entity-cardinality): đối chiếu association to-many và kết quả khi đường truy cập được resolve; chọn đúng phiên bản ABAP.
4. [SAP Datasphere — Modeling Data in the Data Builder](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/5c1e3d4a49554fcd8fcf199d664d1109.html): tra facts, dimensions, text theo ngôn ngữ và hiệu lực, cùng các quan hệ ngữ nghĩa.
5. [SAP BW — Defining Join Cardinality (Unique/Non-Unique Join)](https://help.sap.com/docs/SUPPORT_CONTENT/bwplaolap/3361383311.html): xem ví dụ cảnh báo unique join không phù hợp dữ liệu và ảnh hưởng tới giá trị query.
6. [SAP HANA Cloud — Impact of Incorrect Join Cardinality Settings](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-performance-guide-for-developers/impact-of-incorrect-join-cardinality-settings): tra các ví dụ measure đổi khi pruning với cardinality sai từ đầu, sau thay đổi mô hình hoặc sau nạp thêm dữ liệu; áp dụng đúng phạm vi calculation view của tài liệu, không coi là một tùy chọn chung của mọi mô hình SAP.
