# Đọc kế hoạch thực thi để xác định bước ghép hoặc lọc tốn kém

> **Trọng tâm bài học:** Xác định bước ghép hoặc lọc đáng điều tra bằng đúng loại kế hoạch, số dòng và chỉ tiêu thời gian của truy vấn báo cáo. **Nguyên tắc cốt lõi:** Chỉ gọi một phương án là cải thiện khi giữ nguyên tập khóa, số liệu và phạm vi quyền, rồi mới so hiệu năng trong điều kiện tương đương.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt prepared, cached và executed plan để nêu đúng giới hạn của bằng chứng đang có.
2. Theo cạnh dữ liệu, so actual với estimate và chọn exclusive wall hoặc CPU phù hợp với engine/chế độ.
3. Chọn một bước ghép hoặc lọc cần điều tra, giải thích bằng lượng dòng, phần việc riêng và vị trí predicate.
4. Chứng minh hoặc bác bỏ tính tương đương khi chuyển bộ lọc qua left join, aggregation hay nhánh dùng chung.
5. Lập hồ sơ đầu-cuối gồm hợp đồng kết quả, giả thuyết, ca ngoại lệ và tiêu chí chấp nhận trước/sau.
6. Tính median và mức giảm thời gian từ bộ số giả lập, không biến cost, output rows hay một lần chạy thành kết luận vận hành.


Một báo cáo SAP Analytics Cloud trả kết quả chậm không có nghĩa phần chậm nằm ở SAC. Truy vấn có thể đang đọc quá nhiều dòng tại HANA, ghép dữ liệu trước khi thu hẹp phạm vi, chờ một nguồn khác hoặc trả một tập kết quả lớn về ứng dụng. Ngược lại, một phép ghép có thời gian bao hàm lớn chưa chắc tự nó tiêu tốn phần lớn thời gian: nó có thể đang chờ các nhánh con.

Bài học này dùng kế hoạch truy vấn để trả lời một câu hỏi có thể kiểm chứng: **bước nào đáng điều tra trước, vì sao, và cần giữ điều kiện nào để việc cải thiện tốc độ không làm sai báo cáo?** Phạm vi là đọc bằng chứng và đề xuất thử nghiệm có kiểm soát, không phải thay mọi phép ghép, ép optimizer hoặc sửa phân quyền cho truy vấn chạy nhanh hơn.

Các kỹ năng đọc plan phục vụ việc kiểm chứng dữ liệu từ chứng từ nguồn đến mô hình Datasphere/BW và báo cáo SAC, không thay cho kiểm thử riêng của từng lớp. Bài phân biệt rõ kết luận từ fixture, kế hoạch hiệu năng giả lập và bằng chứng runtime còn phải thu thập trong một công việc được phép.

> **Giới hạn thực hành:** Mọi chứng từ, tên đối tượng, kế hoạch, số dòng và thời gian trong bài đều là dữ liệu học tập tự xây dựng. SQL chỉ dùng hằng số, CTE và SELECT; không tạo đối tượng, ghi dữ liệu, thu trace, cấp quyền hoặc gọi một hệ thống SAP thật. Kết quả tính tay và thời gian giả lập được phân biệt rõ với kết quả đã thực thi. Không coi sơ đồ minh họa là ảnh chụp của SAP SQL Analyzer.

## 1. Chốt câu hỏi nghiệp vụ trước khi nhìn thanh thời gian

Kế hoạch chỉ có ý nghĩa khi biết câu SQL cần trả điều gì. Hãy ghi lại ít nhất các thành phần sau trước khi chọn một operator để điều tra.

| Thành phần | Điều phải biết | Rủi ro nếu bỏ qua |
|---|---|---|
| Truy vấn cần kiểm | SQL thực sự do ứng dụng gửi, projection, bộ lọc, tham số và giới hạn kết quả | Phân tích một câu SQL đơn giản hơn câu báo cáo đang dùng |
| Grain đầu ra | Một dòng là dòng chứng từ, sản phẩm trong kỳ hay một cấp tổng hợp khác | Gọi mất chi tiết là tối ưu |
| Phạm vi số liệu | Hệ nguồn, client/ledger nếu liên quan, công ty, năm/kỳ, trạng thái, tiền tệ và snapshot | Hai lần chạy nhanh/chậm nhưng không cùng bài toán |
| Ngữ cảnh quyền | Danh tính thực thi đã được phép và phạm vi dữ liệu kỳ vọng | Kết quả ít hơn vì quyền hẹp hơn bị hiểu nhầm thành nhanh hơn |
| Loại bằng chứng | Prepared/cached/executed, thời điểm, phiên bản HANA và công cụ | Dùng ước tính thay bằng số đo |
| Ranh giới thời gian | Thời gian máy chủ, compile, thực thi, fetch hay từ lúc bấm đến lúc vẽ biểu đồ | Đổ lỗi cho HANA khi phần chậm ở lớp khác |
| Điều kiện thử | Lượng dữ liệu, cache, tải đồng thời, số lần đo và cách lấy kết quả | Quy thay đổi do môi trường thành hiệu quả của sửa mô hình |

Trong tình huống bán hàng, “lấy công ty 1000, năm 2026, kỳ 011” khác “lấy tháng 11 theo ngày dương lịch”. Kỳ tài chính phải theo hợp đồng nguồn. Một statement cũng có thể được tái sử dụng với nhiều bộ tham số; không suy rằng một plan phù hợp cho mọi công ty và mọi kỳ chỉ từ một lần chạy.

Mục tiêu tối ưu cần gồm hai vế: **giảm công việc không cần thiết** và **giữ nguyên hợp đồng kết quả/quyền**. Nếu chưa xác nhận được vế sau, chỉ có giả thuyết cải thiện, chưa có phương án được chấp nhận.

## 2. Kế hoạch nào có thể trả lời câu hỏi nào?

### 2.1. Prepared, cached và executed không đồng nghĩa

| Loại kế hoạch | Cách đọc phù hợp | Chưa được kết luận |
|---|---|---|
| Prepared | Phương án optimizer chuẩn bị trước khi chạy; xem cấu trúc, vị trí xử lý và ước tính | Operator thật sự mất bao nhiêu ms hoặc trả bao nhiêu dòng trong một lần chạy |
| Cached | Kế hoạch đã biên dịch/tối ưu được lưu để tái sử dụng | Có sẵn bằng chứng runtime cho lần người dùng đang phàn nàn |
| Executed | Kế hoạch gắn với lần thực thi trên dữ liệu/ngữ cảnh cụ thể, có các thông tin runtime được thu thập | Đại diện cho mọi tham số, mọi trạng thái cache hoặc mọi lúc cao tải |

Cách phân loại trên dựa vào mô tả loại plan trong [SAP SQL Analyzer Tool Guide](https://help.sap.com/doc/2e7f8912e56c4358a4e2fe85612cfce1/1.9.1/en-US/a5438beb1be14768a086ba2b13b57102_1.pdf). Đọc nhãn và metadata thực tế; không suy loại plan chỉ từ đuôi `.plv`. Một con số cost của prepared plan không phải số mili giây, không thể đổi sang thời gian bằng một hệ số tự đặt.

SAP Learning cũng phân biệt việc nhìn cấu trúc xử lý với việc phân tích hiệu năng thực thi trong bài [Analyzing executions with the SQL Analyzer](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/analyzing-executions-with-the-sql-analyzer_e112a5ae-429d-4be6-bf56-6556d13e849f). Khi chỉ nhận được prepared plan, báo cáo kết luận phải viết “nghi vấn từ cấu trúc/ước tính”, không viết “đã đo được nút chậm”.

### 2.2. Logical và physical trả lời hai lớp câu hỏi

- **Logical:** dữ liệu đi qua những loại xử lý nào, điều kiện nào có thể ảnh hưởng kết quả.
- **Physical:** phương thức thực thi được thể hiện trong kế hoạch, các operator cụ thể và chỉ số có sẵn.
- **Calculation view thiết kế:** diễn tả mô hình của người xây dựng; không bảo đảm một node thiết kế tương ứng đúng một operator runtime.

Có thể bắt đầu từ logical để hiểu phép toán rồi đi vào physical/inner plan để tìm công việc thực sự. Không khẳng định optimizer “bỏ quên node” chỉ vì plan không có hình dạng giống canvas. Các phép toán có thể được kết hợp, chuyển vị trí hoặc không cần xuất hiện riêng trong hình đang xem.

### 2.3. Mở bằng chứng có sẵn, không vô tình chạy lại câu SQL

Trong bài học, dùng một tệp plan giả lập hoặc tệp đã được cung cấp hợp lệ cho sandbox. Quy trình đọc không yêu cầu người học kết nối cơ sở dữ liệu hay bấm chạy lại. Với công việc thật, việc lấy executed plan/trace có thể kéo theo thực thi truy vấn và chi phí thu thập; chỉ làm trong môi trường, thời điểm và phạm vi đã được cho phép.

SQL Analyzer có nhiều cách triển khai và phiên bản. [Hướng dẫn quản trị HANA Cloud](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-administration-guide/sql-analyzer-tool-for-sap-hana-f0c2cd381a39460aab7c20d9bb11f74d) mô tả công cụ phân tích và việc dùng tệp plan PLV. Không áp một đường dẫn nút bấm của Studio cũ cho mọi công cụ hiện tại. Hãy tìm các khu vực tương ứng như Plan Graph, Operators, Properties và Timeline trong phiên bản đang dùng.

Plan có thể chứa SQL, tên đối tượng, literal và ngữ cảnh phiên làm việc. Không đưa tệp plan thật lên một dịch vụ công khai hoặc đính kèm cho người không được phép xem. Khi cần cộng tác, dùng nơi chia sẻ được phê duyệt và kiểm tra nội dung nhạy cảm trước khi gửi.

## 3. Đọc ba lớp bằng chứng trên một kế hoạch

### 3.1. Lần theo cạnh dữ liệu, không đoán từ vị trí trên màn hình

Bắt đầu bằng việc xác định operator nguồn và kết quả cuối. Theo mũi tên và quan hệ nguồn/đích của công cụ, ghi số dòng được chuyển qua từng cạnh. Đừng mặc định “trên xuống dưới” trong mọi hình là hướng dữ liệu.

Với phép ghép, cần biết riêng từng đầu vào và đầu ra. Một join nhận 40.000 dòng fact và 40.000 dòng chiều không bắt buộc trả 1,6 tỷ dòng; kết quả phụ thuộc điều kiện và quan hệ khớp. Ngược lại, hai đầu vào nhỏ vẫn có thể tạo fan-out lớn khi thiếu điều kiện ghép.

Với aggregation, ít dòng đầu ra không chứng minh ít công việc. Một operator trả 400 nhóm có thể đã xử lý hàng triệu dòng trước đó. Với filter, việc đầu ra ít chỉ cho biết tính chọn lọc tại vị trí ấy, chưa chứng minh hệ thống đã tránh đọc phần dữ liệu bị loại.

### 3.2. Ước tính và thực tế: cùng một cạnh, cùng một chỉ tiêu

Trong chế độ hiển thị phù hợp, SQL Analyzer có thể cho thấy số dòng thực tế và số ước tính trên cạnh; tài liệu [Change Query Plan Graph Settings](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/change-settings?locale=en-US&state=PRODUCTION&version=1.10.0) mô tả tùy chọn Actual Only và Actual + Estimated. Đọc nhãn/tooltip thay vì chỉ dựa vào dấu ngoặc trong ảnh đã cắt.

Để ghi nhận một sai lệch, dùng:

```text
R = actual_output_rows / estimated_output_rows
```

Chỉ tính khi mẫu số lớn hơn 0 và hai số cùng chỉ một output. Nếu ước tính bằng 0 nhưng thực tế dương, ghi ngoại lệ “ước tính 0/thực tế dương”, không chia cho 0 hoặc thay 0 bằng 1 mà không nói rõ. Nếu plan không cung cấp actual, ghi “không có actual”, không tự điền bằng estimate.

Ví dụ tự xây dựng: join được ước tính 400.000 dòng nhưng thực tế là 4.000.000 dòng, nên R = 10. Điều đó cho thấy lượng đầu ra lớn gấp mười ước tính tại cạnh ấy. Nó **không** chứng minh truy vấn chậm đúng mười lần và cũng chưa chỉ ra nguyên nhân là thống kê, tham số, khóa ghép hay phân bố dữ liệu.

Hãy phân biệt hai câu hỏi độc lập:

1. **Ước lượng có sát không?** So estimate với actual của cùng phép toán.
2. **Phép toán có đúng nghiệp vụ không?** So actual với grain, tập khóa và ngữ nghĩa dự kiến.

Một join có actual khớp estimate vẫn có thể nhân sai chứng từ nếu cả hai đều phản ánh một điều kiện join sai. Còn join có estimate lệch nhưng kết quả đúng có thể chủ yếu là vấn đề hiệu năng cần điều tra, không phải chứng từ sai.

### 3.3. Exclusive, inclusive, CPU và wall time

Khi đọc thời gian, phải ghi cả **tên chỉ số, chế độ và đơn vị**. Theo [Read the Visualized SQL Query Plan](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/read-visualized-execution-plan?version=1.5.1), exclusive time loại thời gian của các operator con, inclusive time bao gồm phần con; CPU time là chỉ tiêu nên dùng khi phân tích HEX theo hướng dẫn của công cụ. Vì vậy thanh dài nhất chưa chắc là operator có phần việc riêng lớn nhất.

| Khái niệm | Cách dùng trong điều tra | Cách hiểu sai cần tránh |
|---|---|---|
| Exclusive time | Tìm phần thời gian quy cho bản thân operator theo chế độ đang chọn | Đồng nhất mọi giá trị exclusive với CPU |
| Inclusive time | Tìm nhánh bao hàm lâu, sau đó mở phần con | Cộng mọi inclusive trong cây thành thời gian truy vấn |
| Cumulative Active Time | Đọc thời gian hoạt động, không tính thời gian chờ tài nguyên theo định nghĩa công cụ | Gọi đây là thời gian người dùng đợi |
| Inclusive Wall Time | Đọc khoảng thời gian có cả chờ theo định nghĩa chế độ; tài liệu loại sleep time khỏi phép tính | Suy đây là toàn bộ thời gian người dùng đợi hoặc mọi thời gian lớn đều là tính toán CPU |
| CPU Time | Đọc chi phí CPU trong chế độ hỗ trợ, đặc biệt với HEX | So trực tiếp một cột CPU với cột wall của lần khác |
| Thời gian ứng dụng | Theo dõi từ yêu cầu đến khi nhận/hiển thị xong | Quy toàn bộ thời gian SAC hoặc mạng thành thời gian của join |

Các chế độ active/wall/CPU được mô tả trong [Change Query Plan Graph Settings](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/change-settings?locale=en-US&state=PRODUCTION&version=1.10.0). [Change Global Settings](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/change-global-settings) phân biệt thiết lập mặc định toàn công cụ với thiết lập riêng từng PLV; CPU Time không phải tùy chọn global và HEX mở ở CPU Time mặc định. Tên cột có thể thay đổi theo engine và phiên bản. Với HEX, không áp máy móc cách cộng/trừ thời gian của một cây operator tuần tự sang hoạt động pipeline/song song.

Dùng [Timeline](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/timeline?version=1.9.1) để nhìn quan hệ chạy song song/tuần tự và phần chờ khi bằng chứng có sẵn. Trong ví dụ tự xây dựng, hai nhánh A và B cùng chạy từ 0 đến 80 ms không tạo 160 ms thời gian chờ theo đồng hồ. Nếu mỗi nhánh có một operator cha inclusive 80 ms, cộng 80 + 80 tiếp tục đếm trùng khoảng chạy song song.

## 4. Quy trình đọc từ tổng thể đến một giả thuyết cụ thể

1. **Xác nhận đúng statement và ngữ cảnh.** Đối chiếu SQL/biến đầu vào với yêu cầu báo cáo, kiểm tra loại plan và phạm vi quyền đã được phép.
2. **Ghi mốc tổng thể.** Kết quả trả bao nhiêu dòng; thời gian nào đang được đo; có compile, fetch hoặc chờ nào cần tách không.
3. **Đọc dòng dữ liệu.** Chọn chuỗi từ nguồn đến kết quả, ghi các điểm tăng dòng hoặc giảm dòng lớn.
4. **Xem phần tốn kém.** Dùng exclusive/CPU phù hợp với engine; mở inner plan nếu nút đang là lớp bao. Với non-HEX và bằng chứng thích hợp, nhìn thêm nhánh dài và timeline.
5. **Đọc điều kiện.** Join dùng những cột nào; filter thật sự ở đâu; tham số có được truyền đến lớp cần thiết không; phạm vi tiền tệ và cấp tổng hợp có còn đúng không.
6. **Viết giả thuyết có thể bác bỏ.** Ví dụ: “Nếu thu hẹp fact về đúng công ty/kỳ trước phép ghép mà vẫn giữ ngữ nghĩa, lượng dòng đầu vào join có thể giảm.”
7. **Đặt phép thử nhỏ nhất.** Một thay đổi logic mỗi lần; giữ truy vấn và ngữ cảnh so sánh tương đương; chưa cần sửa hint, metadata hoặc cấu hình toàn hệ thống.
8. **Chấp nhận bằng hai cửa.** Cửa kết quả/quyền phải đạt trước, cửa hiệu năng được đo sau. Nhanh hơn nhưng sai tập khóa hoặc thiếu một công ty không đạt.

Chỉ viết “đã xác định nguyên nhân” khi có kiểm chứng tương ứng. Từ một plan, thường mới xác định được nơi đáng điều tra và các giả thuyết ưu tiên. Sự thận trọng này giúp hồ sơ tối ưu dùng được cho nhóm xây dựng sản phẩm dữ liệu, thay vì chỉ là ảnh chụp một thanh màu.

### 4.1. Luồng quyết định khi đọc bằng chứng

Sơ đồ dưới là quy trình phân tích của bài, không phải physical plan sinh từ HANA. Nhánh thiếu bằng chứng và nhánh kết quả sai phải được xử lý trước khi diễn giải lợi ích tốc độ.

```mermaid
flowchart TD
    A["Chốt statement, tham số, snapshot và quyền"] --> B["Xác định loại plan, engine, mode và đơn vị"]
    B --> C{"Có bằng chứng đúng câu hỏi?"}
    C -->|"Chưa"| D["Ghi rõ giới hạn và yêu cầu bằng chứng được phép"]
    C -->|"Có"| E["Theo dòng và chọn bước ghép hoặc lọc đáng điều tra"]
    E --> F["Viết giả thuyết và kiểm tra rào cản ngữ nghĩa"]
    F --> G["Đối chiếu khóa, thuộc tính, tổng và phạm vi quyền"]
    G --> H{"Cửa kết quả đạt?"}
    H -->|"Không"| I["Bác bỏ thay đổi và giữ ngoại lệ"]
    H -->|"Có"| J["So thời gian cùng ranh giới và điều kiện đo"]
    J --> K["Lưu kết luận, biến thiên và điều chưa chứng minh"]
    D --> K
    I --> K
```

## 5. Bộ chứng từ giả lập để kiểm tra ngữ nghĩa

### 5.1. Hợp đồng dữ liệu nhỏ

Fixture sau là mô hình học tập, không phải tên bảng/trường chuẩn SAP. Tất cả dòng cùng nguồn SYN, client 100, ledger 0L và đơn vị tiền EUR; các thuộc tính cố định này được chốt ở hợp đồng và không viết lặp vào SQL. Khóa dòng trong fixture là `(COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID, ITEM_ID, SNAPSHOT_ID)`. Khi mang cách kiểm sang nguồn khác, phải lấy khóa thật của nguồn, không sao chép khóa fixture một cách mặc định.

Yêu cầu báo cáo: công ty 1000, năm tài chính 2026, kỳ 011, POSTED, snapshot S1; làm giàu tên sản phẩm tiếng Việt, giữ mọi dòng nguồn dù thiếu tên. Đầu ra chi tiết phải giữ từng khóa và số tiền. Khi tổng hợp, nhóm theo PRODUCT_ID và tiền tệ đã chốt; không gộp các sản phẩm thiếu tên thành một mã chung.

| STT | Công ty | Năm | Kỳ | Trạng thái | Snapshot | Chứng từ/dòng | Sản phẩm | EUR |
|---:|---|---:|---|---|---|---|---|---:|
| 1 | 1000 | 2026 | 011 | POSTED | S1 | D01/10 | P1 | 100.00 |
| 2 | 1000 | 2026 | 011 | POSTED | S1 | D01/20 | P2 | 50.00 |
| 3 | 1000 | 2026 | 011 | POSTED | S1 | D02/10 | P1 | 100.00 |
| 4 | 1000 | 2026 | 011 | POSTED | S1 | D03/10 | P3 | -40.00 |
| 5 | 1000 | 2026 | 011 | POSTED | S1 | D04/10 | P4 | 40.00 |
| 6 | 1000 | 2026 | 011 | POSTED | S1 | D05/10 | P9 | 0.00 |
| 7 | 1000 | 2026 | 011 | POSTED | S1 | D06/10 | P2 | 70.00 |
| 8 | 1000 | 2026 | 011 | POSTED | S1 | D07/10 | P3 | 30.00 |
| 9 | 2000 | 2026 | 011 | POSTED | S1 | E01/10 | P1 | 999.00 |
| 10 | 1000 | 2026 | 012 | POSTED | S1 | D08/10 | P2 | 500.00 |
| 11 | 1000 | 2025 | 011 | POSTED | S1 | D09/10 | P1 | 700.00 |
| 12 | 1000 | 2026 | 011 | DRAFT | S1 | D10/10 | P3 | 9999.00 |
| 13 | 2000 | 2026 | 012 | POSTED | S1 | E02/10 | P4 | 888.00 |
| 14 | 1000 | 2026 | 011 | POSTED | S0 | D11/10 | P1 | 900.00 |

Bảng tên có đúng một dòng cho mỗi cặp `(PRODUCT_ID, LANGUAGE_CODE)` trong dữ liệu học tập. P1, P2, P3, P4 mỗi mã có hai ngôn ngữ vi/en; P9 không có dòng tên. Trong SQL, các nhãn tiếng Việt được viết không dấu chỉ để bộ literal ngắn và dễ quan sát.

| PRODUCT_ID | vi | en |
|---|---|---|
| P1 | Bom | Pump |
| P2 | Van | Valve |
| P3 | Phu kien | Accessory |
| P4 | Dich vu | Service |

Mốc đúng cho phạm vi báo cáo là **8 dòng, 8 khóa dòng, 7 chứng từ, tổng 350 EUR**. Phần dương 390 EUR, phần âm -40 EUR, trị tuyệt đối 430 EUR. P9 vẫn còn một dòng, dù tên là NULL và tiền bằng 0. Loại P9 sẽ không làm đổi tổng nhưng làm sai tập khóa.

### 5.2. SQL chỉ đọc: so phạm vi lọc sớm và muộn

Đoạn sau tự chứa. `q_late` ghép tên đúng rồi lọc thuộc tính fact; `q_early` lọc fact trước rồi ghép tên đúng. `q_wrong` cố ý thiếu ngôn ngữ để làm đối chứng sai. Dùng mã này để kiểm ngữ nghĩa, **không** dùng thời gian của CTE vài dòng làm bằng chứng về hiệu năng bảng lớn. Optimizer có thể biến hai cách viết đúng thành cùng một physical plan; vị trí viết CTE không ép vị trí thực thi.

```sql
WITH
f (COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD, DOC_STATUS,
   SNAPSHOT_ID, DOCUMENT_ID, ITEM_ID, PRODUCT_ID, AMOUNT) AS (
    SELECT '1000', 2026, '011', 'POSTED', 'S1', 'D01', '10', 'P1',
           CAST(100.00 AS DECIMAL(15,2)) FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D01','20','P2',50.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D02','10','P1',100.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D03','10','P3',-40.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D04','10','P4',40.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D05','10','P9',0.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D06','10','P2',70.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S1','D07','10','P3',30.00 FROM DUMMY
    UNION ALL SELECT '2000',2026,'011','POSTED','S1','E01','10','P1',999.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'012','POSTED','S1','D08','10','P2',500.00 FROM DUMMY
    UNION ALL SELECT '1000',2025,'011','POSTED','S1','D09','10','P1',700.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','DRAFT','S1','D10','10','P3',9999.00 FROM DUMMY
    UNION ALL SELECT '2000',2026,'012','POSTED','S1','E02','10','P4',888.00 FROM DUMMY
    UNION ALL SELECT '1000',2026,'011','POSTED','S0','D11','10','P1',900.00 FROM DUMMY
),
t (PRODUCT_ID, LANGUAGE_CODE, PRODUCT_TEXT) AS (
    SELECT 'P1','vi','Bom' FROM DUMMY
    UNION ALL SELECT 'P1','en','Pump' FROM DUMMY
    UNION ALL SELECT 'P2','vi','Van' FROM DUMMY
    UNION ALL SELECT 'P2','en','Valve' FROM DUMMY
    UNION ALL SELECT 'P3','vi','Phu kien' FROM DUMMY
    UNION ALL SELECT 'P3','en','Accessory' FROM DUMMY
    UNION ALL SELECT 'P4','vi','Dich vu' FROM DUMMY
    UNION ALL SELECT 'P4','en','Service' FROM DUMMY
),
f_scope AS (
    SELECT * FROM f
    WHERE COMPANY_CODE = '1000' AND FISCAL_YEAR = 2026
      AND FISCAL_PERIOD = '011' AND DOC_STATUS = 'POSTED'
      AND SNAPSHOT_ID = 'S1'
),
j_late AS (
    SELECT f.*, t.PRODUCT_TEXT
    FROM f LEFT OUTER JOIN t
      ON f.PRODUCT_ID = t.PRODUCT_ID AND t.LANGUAGE_CODE = 'vi'
),
q_late AS (
    SELECT * FROM j_late
    WHERE COMPANY_CODE = '1000' AND FISCAL_YEAR = 2026
      AND FISCAL_PERIOD = '011' AND DOC_STATUS = 'POSTED'
      AND SNAPSHOT_ID = 'S1'
),
q_early AS (
    SELECT f_scope.*, t.PRODUCT_TEXT
    FROM f_scope LEFT OUTER JOIN t
      ON f_scope.PRODUCT_ID = t.PRODUCT_ID AND t.LANGUAGE_CODE = 'vi'
),
q_wrong AS (
    SELECT f_scope.*, t.PRODUCT_TEXT
    FROM f_scope LEFT OUTER JOIN t
      ON f_scope.PRODUCT_ID = t.PRODUCT_ID
)
SELECT 'LATE_OK' AS SCENARIO, COUNT(*) AS LINE_ROWS,
       SUM(AMOUNT) AS NET_EUR,
       SUM(CASE WHEN AMOUNT > 0 THEN AMOUNT ELSE 0 END) AS POS_EUR,
       SUM(CASE WHEN AMOUNT < 0 THEN AMOUNT ELSE 0 END) AS NEG_EUR,
       SUM(ABS(AMOUNT)) AS ABS_EUR
FROM q_late
UNION ALL
SELECT 'EARLY_OK', COUNT(*), SUM(AMOUNT),
       SUM(CASE WHEN AMOUNT > 0 THEN AMOUNT ELSE 0 END),
       SUM(CASE WHEN AMOUNT < 0 THEN AMOUNT ELSE 0 END), SUM(ABS(AMOUNT))
FROM q_early
UNION ALL
SELECT 'MISSING_LANGUAGE_WRONG', COUNT(*), SUM(AMOUNT),
       SUM(CASE WHEN AMOUNT > 0 THEN AMOUNT ELSE 0 END),
       SUM(CASE WHEN AMOUNT < 0 THEN AMOUNT ELSE 0 END), SUM(ABS(AMOUNT))
FROM q_wrong;
```

Kết quả kỳ vọng tính từ bảng, chưa phải log HANA:

| SCENARIO | LINE_ROWS | NET_EUR | POS_EUR | NEG_EUR | ABS_EUR |
|---|---:|---:|---:|---:|---:|
| LATE_OK | 8 | 350 | 390 | -40 | 430 |
| EARLY_OK | 8 | 350 | 390 | -40 | 430 |
| MISSING_LANGUAGE_WRONG | 15 | 700 | 780 | -80 | 860 |

Với bộ dữ liệu nhỏ này, `j_late` có 14 dòng; sau lọc chỉ còn 8. `q_early` đưa đúng 8 dòng fact vào join và giữ 8 dòng sau join. Chỉ số logic này giải thích giả thuyết “có thể tránh ghép các dòng ngoài phạm vi”. Nó không bảo đảm hai câu SQL thực thi khác nhau: optimizer được quyền đẩy bộ lọc tương đương xuống sớm.

### 5.3. Kiểm đầy đủ khóa và thuộc tính, không dừng ở tổng

Để dùng các truy vấn tiếp theo, giữ nguyên toàn bộ phần `WITH ... q_wrong AS (...)` ở trên và **thay SELECT cuối cùng** bằng đúng một SELECT bên dưới. Không dán hai SELECT cuối vào cùng một CTE. Đây là các truy vấn độc lập, không cộng dồn thay đổi qua nhiều bài tập.

Trước khi so một-một, kiểm tính duy nhất của đầu ra; kiểm tương tự với `q_late`, `q_early` và `f_scope` bằng cách thay tên nguồn. Với dữ liệu gốc, cả ba đều không trả dòng ngoại lệ.

```sql
SELECT COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID, ITEM_ID, SNAPSHOT_ID,
       COUNT(*) AS OCCURRENCES
FROM q_early
GROUP BY COMPANY_CODE, FISCAL_YEAR, DOCUMENT_ID, ITEM_ID, SNAPSHOT_ID
HAVING COUNT(*) <> 1;
```

Chỉ sau khi kiểm khóa hai phía đạt, mới đối chiếu hai chiều theo đầy đủ khóa. Không nối chuỗi các thành phần khóa để giả lập tính duy nhất.

```sql
SELECT a.DOCUMENT_ID AS LATE_DOC, a.ITEM_ID AS LATE_ITEM,
       b.DOCUMENT_ID AS EARLY_DOC, b.ITEM_ID AS EARLY_ITEM,
       a.AMOUNT AS LATE_EUR, b.AMOUNT AS EARLY_EUR,
       a.PRODUCT_TEXT AS LATE_TEXT, b.PRODUCT_TEXT AS EARLY_TEXT
FROM q_late a
FULL OUTER JOIN q_early b
  ON a.COMPANY_CODE = b.COMPANY_CODE
 AND a.FISCAL_YEAR = b.FISCAL_YEAR
 AND a.DOCUMENT_ID = b.DOCUMENT_ID
 AND a.ITEM_ID = b.ITEM_ID
 AND a.SNAPSHOT_ID = b.SNAPSHOT_ID
WHERE a.DOCUMENT_ID IS NULL OR b.DOCUMENT_ID IS NULL
   OR a.FISCAL_PERIOD <> b.FISCAL_PERIOD
   OR a.DOC_STATUS <> b.DOC_STATUS
   OR a.PRODUCT_ID <> b.PRODUCT_ID
   OR a.AMOUNT <> b.AMOUNT
   OR (a.PRODUCT_TEXT <> b.PRODUCT_TEXT)
   OR (a.PRODUCT_TEXT IS NULL AND b.PRODUCT_TEXT IS NOT NULL)
   OR (a.PRODUCT_TEXT IS NOT NULL AND b.PRODUCT_TEXT IS NULL);
```

Kỳ vọng là **0 dòng khác biệt**. Phép so này dựa vào hợp đồng rằng khóa, period, status, product và amount trong fixture đều không NULL; chỉ tên có thể NULL. Nếu nguồn thật cho phép NULL ở thuộc tính khác, phải bổ sung so sánh NULL thích hợp, không bê nguyên WHERE rồi kết luận không có sai khác. Nếu khóa NULL/trùng, dừng phép so một-một và ghi ngoại lệ trước.

Mốc tổng hợp theo sản phẩm lấy bằng SELECT cuối sau:

```sql
SELECT PRODUCT_ID, SUM(AMOUNT) AS NET_EUR, COUNT(*) AS LINE_ROWS
FROM q_early
GROUP BY PRODUCT_ID
ORDER BY PRODUCT_ID;
```

| PRODUCT_ID | NET_EUR | LINE_ROWS |
|---|---:|---:|
| P1 | 200 | 2 |
| P2 | 120 | 2 |
| P3 | -10 | 2 |
| P4 | 40 | 1 |
| P9 | 0 | 1 |

Fixture nhỏ đã chứng minh các mốc tính toán cần giữ. Nó không có analytical privilege thật. Câu WHERE lọc công ty trong CTE chỉ là giới hạn dữ liệu học tập, **không phải cơ chế phân quyền hàng của hệ thống**.

## 6. Sản phẩm mẫu: hồ sơ đọc và đối chiếu hai kế hoạch giả lập

### 6.1. Không nhầm kế hoạch bài tập với kết quả của SQL ở mục 5

Phần này là **tình huống hiệu năng lớn độc lập**, không phải phóng to tự động 14 chứng từ ở trên và không phải PLV sinh từ SQL CTE. Bộ dữ kiện được cung cấp để tập đọc kế hoạch; không có cơ sở dữ liệu lớn nào đã được tạo hay chạy. Kết quả của bài tập là cách lập luận và hồ sơ giả thuyết, không phải tuyên bố đo được tốc độ HANA.

Hợp đồng tình huống lớn: hai phương án A/B cùng trả 400 nhóm, cùng tập dữ liệu đã chốt, cùng đơn vị tiền, cùng phạm vi quyền được phê duyệt và cùng logic chọn công ty/kỳ/trạng thái. 4.000.000 dòng fact trước lọc; phạm vi báo cáo còn 40.000 dòng. Bảng tên có 80.000 dòng cho nhiều ngôn ngữ; lọc vi còn 40.000 dòng, duy nhất theo khóa sản phẩm của tình huống này. Left join giữ từng dòng fact, kể cả không có tên. Không suy tổng tiền của tình huống lớn từ fixture nhỏ.

Giả định riêng để học thời gian: đây là **non-HEX**, chế độ Inclusive Wall Time, đơn vị ms; không có thời gian chờ trong sơ đồ đơn giản này. Hai nhánh nguồn bắt đầu cùng mốc 0; sau khi hai nhánh hoàn tất, các bước tiếp theo chạy nối tiếp, không pipeline. Đây là giả định của bài tập, không phải cách mọi truy vấn HANA thực thi.

### 6.2. Phương án A: ghép đúng nhưng phạm vi fact thu hẹp muộn

| ID | Phép toán giả lập | Actual output | Estimated output | Exclusive wall ms | Inclusive wall ms |
|---|---|---:|---:|---:|---:|
| A1 | Đọc fact | 4.000.000 | 4.000.000 | 120 | 120 |
| A2 | Đọc tên | 80.000 | 80.000 | 25 | 25 |
| A3 | Lọc tên vi từ A2 | 40.000 | 40.000 | 15 | 40 |
| A4 | Left join A1 với A3 | 4.000.000 | 400.000 | 900 | 1.020 |
| A5 | Lọc công ty/kỳ/trạng thái từ A4 | 40.000 | 40.000 | 130 | 1.150 |
| A6 | Tổng hợp từ A5 | 400 | 400 | 80 | 1.230 |
| A7 | Trả kết quả từ A6 | 400 | 400 | 10 | 1.240 |

Cách đọc:

- A7 có inclusive lớn nhất vì bao toàn nhánh; exclusive riêng chỉ 10 ms. Chọn A7 làm điểm sửa chỉ vì thanh dài nhất là không hợp lý.
- A4 có exclusive 900 ms, đáng điều tra trước trong bộ dữ kiện này. Nó nhận 4 triệu fact dù báo cáo cuối chỉ cần 40 nghìn.
- A5 loại 3.960.000/4.000.000 = **99%** số dòng đi ra từ join. Đây là tín hiệu về lọc muộn trong plan giả lập, chưa chứng minh mọi filter đều có thể di chuyển.
- A4 có actual/estimate = 10. Cần ghi nhận sai lệch ước lượng, nhưng vẫn kiểm điều kiện join và tập khóa thay vì khẳng định ngay “chỉ do statistics”.
- Join giữ 4 triệu dòng, không có fan-out theo giả định hợp đồng. Không được sửa thành inner join hoặc bỏ tên để làm đầu ra ít hơn.

Timeline tương ứng: A1 chạy 0–120; nhánh A2/A3 chạy 0–25 rồi 25–40; A4 chạy 120–1.020; A5 chạy 1.020–1.150; A6 chạy 1.150–1.230; A7 chạy 1.230–1.240 ms. Tổng exclusive các node bằng 1.280 ms, lớn hơn 1.240 ms của nhánh cuối vì 40 ms nhánh tên chồng với nhánh fact. Trong trường hợp này không có “40 ms bị mất”.

### 6.3. Phương án B: thực thi lọc fact trước phép ghép

| ID | Phép toán giả lập | Actual output | Estimated output | Exclusive wall ms | Inclusive wall ms |
|---|---|---:|---:|---:|---:|
| B1 | Đọc fact với predicate phạm vi | 40.000 | 40.000 | 180 | 180 |
| B2 | Đọc tên | 80.000 | 80.000 | 25 | 25 |
| B3 | Lọc tên vi từ B2 | 40.000 | 40.000 | 15 | 40 |
| B4 | Left join B1 với B3 | 40.000 | 40.000 | 70 | 250 |
| B5 | Tổng hợp từ B4 | 400 | 400 | 25 | 275 |
| B6 | Trả kết quả từ B5 | 400 | 400 | 5 | 280 |

B1 có thời gian riêng lớn hơn A1, vì ở đây công việc đọc kèm predicate được biểu diễn trong cùng operator. Không thể kết luận B tệ hơn từ việc so riêng hai node nguồn. Tổng công việc downstream mới là điều giả thuyết nhắm tới.

Join trong B xử lý 40.000 thay vì 4.000.000 dòng fact. Phần đầu ra join giảm 100 lần; con số đó khác mức cải thiện thời gian truy vấn. Với thời gian giả lập 1.240 và 280 ms, tỉ lệ thời gian là khoảng 4,43 lần và mức giảm là `(1240 - 280) / 1240 × 100 ≈ 77,4%`. Không nói “giảm 100 lần thời gian”.

B1 trả 40.000 dòng **không cho biết đã chỉ đọc vật lý 40.000 dòng**. Hệ thống có thể vẫn phải kiểm tra một phạm vi dữ liệu lớn để tìm chúng. Cần chỉ số truy cập/phân vùng phù hợp nếu muốn kết luận có pruning hoặc giảm số dòng được quét. Bài tập không cung cấp các chỉ số đó nên để câu hỏi này mở.

### 6.4. Hồ sơ giả thuyết đã điền

| Mục | Nội dung dựa trên bộ dữ kiện học tập |
|---|---|
| Hiện tượng | A mất 1.240 ms theo sơ đồ giả lập; A4 có phần việc riêng lớn nhất |
| Bằng chứng ưu tiên | A4 nhận 4 triệu fact; A5 ngay sau đó loại 99%; join không fan-out theo hợp đồng |
| Giả thuyết | Predicate chỉ phụ thuộc fact có thể được thực hiện sớm hơn mà giữ nguyên left join làm giàu |
| Thay đổi cần thử | Kiểm tra truyền tham số/predicate đến lớp fact và rào cản ngữ nghĩa; chỉ thay một yếu tố mỗi lần trong sandbox được phép |
| Quyết định 1 | Giữ left join và điều kiện ngôn ngữ ở quan hệ làm giàu để không làm mất sản phẩm thiếu tên |
| Quyết định 2 | Kiểm cùng grain, khóa và tiền trước/sau; 400 nhóm giống nhau chưa đủ chứng minh giá trị giống nhau |
| Quyết định 3 | So cùng engine, mode, tham số, snapshot, tải và quyền; không lấy tài khoản rộng hơn làm baseline khác |
| Kết quả bài tập | B có công việc join nhỏ hơn và thời gian giả lập thấp hơn; chưa phải kết quả đã đo trên HANA |
| Ngoại lệ cần dừng | Nếu bộ lọc ảnh hưởng rank/aggregation hoặc nhánh dùng chung, chưa được đẩy xuống khi chưa chứng minh tương đương |
| Điều còn thiếu ở hệ thật | Plan thực tế hai phía, đối chiếu đầy đủ kết quả được phép và các lần đo lặp trong điều kiện kiểm soát |

Lưu cả bằng chứng bác bỏ giả thuyết. Nếu physical plan của hai cách viết giống nhau và mức thời gian không khác có ý nghĩa, kết luận “chưa thấy lợi ích từ thay đổi này”, không tìm một lần chạy nhanh nhất để kể thành thành công.

### 6.5. Tiêu chí chấp nhận của sản phẩm bàn giao

Đầu ra hoàn chỉnh là hồ sơ mục 6.4 đi kèm các bảng operator A/B, timeline A, bảng năm lần đo ở mục 8.2 và bằng chứng kết quả phù hợp với từng bộ dữ kiện. Fixture nhỏ mục 5 chỉ kiểm ngữ nghĩa; không dùng 350 EUR làm tổng của tình huống lớn. Người nhận hồ sơ phải đọc được quyết định sau mà không cần đoán số nào là thật.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra và quyết định bắt buộc (Then) |
|---|---|---|
| Cặp plan lớn giả lập, non-HEX, Inclusive Wall Time, không wait/pipeline như mục 6.1 | Theo cạnh và đọc phần việc riêng | Ưu tiên A4: 900 ms, 4 triệu fact; A5 loại 99%; chưa quy nguyên nhân cho statistics hoặc hứa hiệu quả triển khai |
| Fixture nhỏ với hai cách viết đúng q_late/q_early | Kiểm khóa hai phía rồi so chi tiết và các tổng | Cùng 8 khóa/7 chứng từ, 350 EUR, phần dương 390, âm -40, trị tuyệt đối 430; không có dòng khác biệt và vẫn giữ P9 |
| Biến thể độc lập chuyển lọc tên sang WHERE | So tập khóa dù tổng không đổi | Chỉ 7 dòng, thiếu D05/10/P9, tổng vẫn 350 EUR; **không đạt cửa kết quả**, không dùng thời gian nhanh hơn để chấp nhận |
| Cặp plan lớn cùng hợp đồng và bảng năm lần giả lập | Tách cửa kết quả khỏi phép tính hiệu năng | Median A/B là 1.240/280 ms, khoảng giảm 77,4% trên bộ số đã cho; ghi rõ chưa có phép đo HANA hoặc xác nhận đầy đủ kết quả lớn ở runtime |

Ba quyết định trong hồ sơ mục 6.4 bảo vệ ba điều khác nhau: left join bảo vệ dòng thiếu mô tả; đối chiếu theo grain/khóa bảo vệ giá trị; ngữ cảnh đo bảo vệ tính so sánh. Nếu filter liên quan rank, aggregation hoặc node chung, dừng đề xuất di chuyển và yêu cầu chứng minh tương đương trước. Nếu không có actual hoặc plan không hoàn tất, ghi phần nào chưa đo được; không điền estimate thay actual. Đây là các nhánh ngoại lệ của quy trình bàn giao, không phải lý do tự thu thêm trace hay mở quyền trên hệ thật.

## 7. Filter pushdown: đúng vị trí chưa đủ, phải đúng ngữ nghĩa

SAP Learning mô tả các vị trí filter và lưu ý việc nhiều nhánh dùng chung một node có thể ngăn pushdown để giữ ngữ nghĩa trong bài [Filtering Data](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/filtering-data_ba03aade-f9a2-46aa-a52a-5026b87bf7bb). Khi gặp một filter ở cao, trước hết hỏi vì sao nó còn ở đó. Không bật một thuộc tính tối ưu chỉ để làm hình trông gọn.

### 7.1. Predicate trên phía được giữ của left join

Trong fixture, filter công ty/năm/kỳ/status/snapshot chỉ phụ thuộc fact, là phía được giữ của left join. Bảng tên chỉ làm giàu, duy nhất theo sản phẩm/ngôn ngữ. Chuyển việc chọn **cùng phạm vi fact** trước phép ghép giữ nguyên các dòng hợp lệ theo hợp đồng này.

Đó là lý do ngữ nghĩa cho `q_late` và `q_early`; không phải quy tắc cho mọi join. Trước mỗi đề xuất phải xác định filter đang nói về phía nào, khóa ghép nào, và kết quả có phụ thuộc dòng không khớp hay không.

### 7.2. Predicate trên phía phải có thể làm mất dòng không khớp

Trong fixture, giữ `t.LANGUAGE_CODE = 'vi'` trong `ON` vẫn giữ D05/10/P9 với tên NULL. Nếu người sửa bỏ điều kiện đó khỏi ON rồi đặt `WHERE t.LANGUAGE_CODE = 'vi'` sau left join, P9 bị loại. Kết quả còn 7 dòng và vẫn tổng 350 EUR vì P9 bằng 0.

Đây là phép sửa sai dù một chỉ số tổng và thời gian có vẻ tốt hơn. Phải kiểm tập khóa và số lần xuất hiện, không chỉ tổng tiền. Chuyển sang inner join cũng không đáp ứng hợp đồng giữ sản phẩm thiếu tên.

### 7.3. Lọc dòng và lọc nhóm là hai câu hỏi khác nhau

Với fixture gốc, yêu cầu “chỉ giữ sản phẩm có tổng tiền lớn hơn 60 EUR” cho P1 = 200 và P2 = 120, tổng 320 EUR. Đây là điều kiện sau tổng hợp theo sản phẩm.

Nếu sửa thành “chỉ giữ dòng chứng từ có AMOUNT > 60 trước tổng hợp”, chỉ còn hai dòng 100 của P1 và dòng 70 của P2. Kết quả P2 thành 70 và tổng chỉ còn 270 EUR. Cả hai phương án trả hai mã sản phẩm nhưng không cùng số tiền. Plan nhỏ hơn không bù được việc đổi câu hỏi nghiệp vụ.

Tương tự, đưa filter qua rank có thể đổi tập ứng viên được xếp hạng; lọc trước một tỷ lệ có thể đổi mẫu số. Với node dùng chung cho nhiều nhánh, filter dành cho một nhánh có thể không được áp dụng lên toàn bộ node chung. Cần mô tả tác động lên từng nhánh trước khi đề xuất thay đổi.

### 7.4. Tối ưu join không phải khai lại cardinality để che sai

Nếu operator ghép sinh quá nhiều dòng, kiểm điều kiện, khóa phạm vi, ngôn ngữ, hiệu lực thời gian và tính duy nhất phía chiều. Phân biệt fan-out do sai join với quan hệ một-nhiều thực sự. Không dùng `DISTINCT`, chia tổng hay ép `n..1` để làm số dòng đẹp hơn.

[SAP Learning — Optimizing Joins](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/optimizing-joins_c2a47077-c573-4ca3-95e2-be564528354d) cảnh báo cardinality sai có thể làm sai kết quả khi tối ưu join; đề xuất từ dữ liệu tại một thời điểm cũng cần tiếp tục được kiểm chứng. Vì vậy thay đổi metadata không phải bước chẩn đoán đầu tiên trong bài này.

## 8. Kiểm chứng một đề xuất trước khi gọi là cải thiện

### 8.1. Cửa kết quả và quyền

Lập đối chiếu trước/sau trên cùng phạm vi được phép:

- Đúng và đủ khóa ở cả hai chiều; khóa NULL/trùng phải được xử lý như ngoại lệ, không che bằng join nhiều-nhiều.
- Số lần mỗi khóa xuất hiện, thuộc tính phân loại, số tiền và trường ngữ nghĩa cần giữ không đổi.
- Cùng đồng tiền/đơn vị, công thức quy đổi, thứ tự làm tròn và mốc tỷ giá khi bài toán có quy đổi.
- Tổng theo các chiều kiểm soát, phần dương/âm và tập nhóm không có dữ liệu được đọc đúng theo hợp đồng.
- Người dùng vẫn chỉ thấy đúng công ty/phạm vi đã được duyệt. Bài này không cấp thêm quyền, không kiểm bằng cách đọc ngoài phạm vi cho phép.
- Các trường hợp thiếu tên, số tiền âm/0, nhiều dòng bằng tiền, nhóm không dòng và đầu vào cực trị vẫn có kết quả đúng.

Không dùng một hash tổng không nêu cách mã hóa/thứ tự/NULL làm bằng chứng duy nhất. Không thay đối chiếu theo khóa bằng việc “hai báo cáo đều có 400 dòng”. Nếu đích đã tổng hợp, phải có bằng chứng phù hợp ở grain ấy và một đường truy vết được phép khi cần điều tra chi tiết.

### 8.2. Cửa hiệu năng

Sau khi cửa kết quả đạt, mới diễn giải số đo trước/sau. Ghi rõ có tính compile, fetch toàn bộ hay chỉ lấy trang đầu; cùng engine và mode; dữ liệu đã chốt; tài nguyên và tải có thay đổi không; cache ấm/lạnh được phân loại thế nào. Thu thập ít lần có chủ đích trong sandbox, không lặp vô hạn một truy vấn lớn trên hệ đang phục vụ người dùng.

Bảng dưới **vẫn là số đo giả lập**, chỉ để tập tính thống kê:

| Lần | A, wall ms | B, wall ms |
|---:|---:|---:|
| 1 | 1.240 | 280 |
| 2 | 1.260 | 290 |
| 3 | 1.220 | 270 |
| 4 | 1.250 | 285 |
| 5 | 1.230 | 275 |

Median A = 1.240 ms, median B = 280 ms. Khoảng quan sát A = 1.220–1.260; B = 270–290 ms. Kết luận trong bài tập là B tốt hơn trên bộ số giả lập đã cho, không phải cam kết SLA. Năm lần như vậy không đủ suy ra p95/p99 tải sản xuất đáng tin cậy; muốn kết luận về cao tải cần thiết kế đo riêng phù hợp.

Không xóa cache, thay cấu hình, tạo index hoặc cập nhật statistics chỉ để làm phép thử trong bài này. Những thay đổi ấy thuộc công việc có phạm vi/đánh giá ảnh hưởng riêng. Với bằng chứng hiện có, đề xuất điều tra là đủ; chưa có căn cứ để sửa vận hành.

### 8.3. Khi số database tốt mà người dùng vẫn đợi

Nếu thời gian thực thi phía database giảm nhưng thời gian báo cáo không giảm tương ứng, giữ kết luận ở đúng ranh giới. Kiểm riêng thời gian truyền/lấy hết dữ liệu, xử lý ở lớp trung gian, số truy vấn do một lần tương tác tạo ra và thời gian dựng biểu đồ. Với nguồn từ xa, cần bằng chứng phía liên quan để biết chờ đến từ đâu.

Không suy một hệ thống nguồn chậm chỉ từ tên operator hoặc inclusive lớn. Khi thiếu timeline/chỉ số truy cập/quyền xem bằng chứng, ghi rõ thiếu gì và chuyển câu hỏi cụ thể cho người có trách nhiệm; không tự mở rộng quyền hoặc tải dữ liệu nhạy cảm để điều tra.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Sửa nút cuối chỉ vì inclusive lớn nhất | Nút bao thời gian các con; A7 chỉ có 10 ms riêng dù inclusive 1.240 | Mở nhánh con, đọc exclusive/CPU đúng mode; với ca A ưu tiên A4 và ghi lý do |
| Đổi prepared cost 8.900 thành 8,9 giây | Cost không có nghĩa là runtime theo ms; chưa có lần thực thi tương ứng | Ghi là ước tính, lấy đúng SQL/ngữ cảnh và yêu cầu bằng chứng runtime đã được phép |
| Đổi join nhiều dòng thành inner hoặc ép n..1 | Có thể làm mất dòng thiếu master hoặc khiến metadata trái dữ liệu | Kiểm grain, số lần khớp và điều kiện join; giữ left join cùng P9 theo hợp đồng |
| Đẩy mọi filter xuống vì một filter loại 99% | Filter qua outer join/aggregation/rank/node chung có thể đổi câu hỏi và kết quả | Phân loại predicate, chứng minh tương đương; không chuyển lọc tổng sản phẩm thành lọc AMOUNT từng dòng |
| Kết luận scan chỉ đọc vật lý 1% vì output còn 1% | Output không đo số dòng đã kiểm tra; chưa có bằng chứng pruning | Ghi đúng output cardinality, yêu cầu chỉ số truy cập/phân vùng phù hợp nếu cần kết luận về quét |
| Cho rằng actual bằng estimate nghĩa là nghiệp vụ đúng | Hai con số cùng mô tả một logic join sai vẫn có thể khớp | So tập khóa, số lần xuất hiện, thuộc tính và tiền với hợp đồng độc lập |
| Quy chậm gấp mười do statistics từ actual/estimate = 10 | Sai lệch ước lượng không định lượng độ chậm hay tự chỉ ra nguyên nhân | Ghi rõ tỷ lệ tại cạnh A4, kiểm tham số/phân bố/điều kiện; tách giả thuyết khỏi nguyên nhân đã xác minh |
| Xem CTE viết sớm là bằng chứng filter thực thi sớm | Optimizer có thể chuẩn hóa hai cách viết thành cùng physical plan | Kiểm plan thực và các điểm đọc dòng; không tuyên bố đã ép vị trí chỉ từ văn bản SQL |
| Chấp nhận tổng tiền khớp mà bỏ kiểm khóa | Mất dòng P9 bằng 0 không đổi 350 EUR; dòng âm/dương có thể bù nhau | So khóa hai chiều và giá trị từng khóa, kèm dương/âm/absolute khi cần |
| So thời gian bằng tài khoản khác phạm vi | Tập dữ liệu hoặc quyền khác làm phép so không cùng điều kiện | Chốt cùng danh tính/phạm vi đã duyệt; không mở quyền hoặc bỏ công ty để làm baseline dễ so |
| Chỉ chọn một lần nhanh nhất để báo cải thiện | Cache/tải và biến thiên có thể tạo khác biệt nhất thời | Ghi các lần đo cùng ranh giới, median và khoảng; giữ cả bằng chứng chưa cải thiện |
| Cộng thời gian các nhánh rồi gọi wall thấp hơn là lỗi | Song song đếm công việc nhiều nhánh trong cùng khoảng đồng hồ; inclusive còn bao con | Đối chiếu mode/đơn vị và timeline; ca A có tổng exclusive 1.280 nhưng wall 1.240 do chồng 40 ms |

## Bài thực hành

Các bài độc lập; trở lại fixture/bộ số gốc trước mỗi bài. Không có bài nào yêu cầu chạy trên hệ SAP thật.

### Bài 1. Bằng chứng nào còn thiếu?

Một đồng nghiệp gửi prepared plan ghi cost 8.900 và nói join “mất 8,9 giây”. Hãy viết lại kết luận hợp lệ và nêu ba dữ kiện cần thêm để bắt đầu kiểm tra lời phàn nàn của người dùng.

<details>
<summary>Tự đối chiếu bài 1</summary>

Cost 8.900 không cho phép kết luận thời gian 8,9 giây. Kết luận hợp lệ: prepared plan cho thấy một cấu trúc/ước tính cần xem thêm, chưa đo được operator tốn thời gian trong lần chạy cụ thể. Cần tối thiểu SQL cùng tham số/phạm vi, bằng chứng thực thi được phép gắn với đúng lần/ngữ cảnh và loại chỉ số/đơn vị/ràng buộc thời gian. Ghi thêm snapshot, phiên bản và phạm vi quyền để so sánh có ý nghĩa.

</details>

### Bài 2. Chọn điểm điều tra đầu tiên

Dùng phương án A ở mục 6. Vì sao không chọn A7 dù inclusive của nó là 1.240 ms? Chọn một operator cần điều tra trước, nêu hai bằng chứng và một điều chưa biết. Giải thích vì sao tổng exclusive là 1.280 ms không mâu thuẫn sơ đồ.

<details>
<summary>Tự đối chiếu bài 2</summary>

A7 bao cả chuỗi con nhưng chỉ có 10 ms việc riêng. A4 đáng điều tra trước vì exclusive 900 ms và nhận 4 triệu dòng trước khi A5 loại 99%; ngoài ra actual/estimate tại đầu ra A4 là 10. Chưa biết vì sao filter không được thực hiện sớm trong một hệ thật, và chưa biết thay đổi nào vừa đúng vừa có lợi. Nhánh tên 40 ms chạy song song với nhánh fact 120 ms; cộng mọi exclusive đếm cả hai nhánh trong khi đồng hồ chỉ chờ nhánh dài 120 ms. Với giả định tuần tự sau join, mốc cuối vẫn là 1.240 ms.

</details>

### Bài 3. Phân biệt hai tỉ lệ

A4 có actual 4.000.000, estimate 400.000. B4 có actual 40.000. Hãy tính tỉ lệ sai lệch ước lượng tại A4, tỉ lệ giảm dòng đầu ra join A/B và mức giảm thời gian từ 1.240 xuống 280 ms. Ba con số có thay thế nhau được không?

<details>
<summary>Tự đối chiếu bài 3</summary>

Sai lệch ước lượng A4 = 10 lần. Đầu ra join A/B = 100 lần, tương đương giảm 99%. Thời gian A/B xấp xỉ 4,43 lần, tương đương giảm khoảng 77,4%. Đây là ba câu hỏi khác nhau; không suy ra tốc độ từ một hệ số số dòng hoặc estimate. Tất cả thời gian trong phép tính vẫn là giả lập.

</details>

### Bài 4. Tổng đúng nhưng mất khóa

Trên fixture nhỏ, một người chuyển điều kiện ngôn ngữ từ ON sang WHERE sau left join. Dự đoán số dòng và tổng. Khóa nào mất? Vì sao chưa được chấp nhận dù tổng không đổi?

<details>
<summary>Tự đối chiếu bài 4</summary>

Còn 7 dòng, tổng 350 EUR; khóa của D05/10/P9 tại công ty 1000/năm 2026/S1 biến mất vì không có tên để thỏa WHERE. Dòng ấy có số tiền 0 nên SUM không đổi. Hợp đồng yêu cầu giữ mọi khóa nguồn và theo dõi thiếu tên; phải trả lại left join làm giàu đúng ngữ nghĩa, không công nhận mất dòng là tối ưu.

</details>

### Bài 5. Có thể đẩy filter nhóm xuống dòng không?

Yêu cầu là sản phẩm có tổng lớn hơn 60 EUR. Tính kết quả theo fixture và so với cách lọc AMOUNT > 60 trước tổng hợp. Cả hai cách đều trả hai mã sản phẩm; điều đó có đủ chứng minh tương đương không?

<details>
<summary>Tự đối chiếu bài 5</summary>

Lọc tổng: P1 = 200, P2 = 120; tổng hai nhóm 320 EUR. Lọc dòng: P1 = 200, P2 = 70; tổng 270 EUR. Không tương đương dù tập mã sản phẩm giống nhau. Phải kiểm giá trị theo grain yêu cầu, không chỉ số nhóm hoặc số dòng kết quả.

</details>

### Bài 6. Một thay đổi không làm plan khác đi

Sau khi viết lại SQL để có CTE `f_scope`, hai phương án đúng có cùng physical plan và thời gian đo dao động chồng lên nhau. Hãy viết hai câu kết luận, phân biệt điều đã kiểm được với điều chưa chứng minh được. Có cần ép hint để bảo vệ đề xuất ban đầu không?

<details>
<summary>Tự đối chiếu bài 6</summary>

Có thể kết luận hai cách viết giữ kết quả trên phạm vi đã kiểm nếu các phép so khóa/thuộc tính/quyền đều đạt. Chưa thấy lợi ích hiệu năng từ việc viết lại trong điều kiện đo này, có thể optimizer đã thực hiện biến đổi tương đương. Không cần và không được tự ép hint để tạo khác biệt; giữ bằng chứng không cải thiện và xét giả thuyết khác trong phạm vi được giao.

</details>

### Bài 7. Tài khoản khác và số liệu khác

Một lần thử có thêm quyền nhìn công ty 2000 nên fixture theo cùng năm/kỳ/status/S1 trả thêm dòng E01/10 = 999 EUR. Số dòng và tổng bây giờ là bao nhiêu? Có thể lấy thời gian lần này so với báo cáo công ty 1000 để chấp nhận phương án không?

<details>
<summary>Tự đối chiếu bài 7</summary>

Nếu mở phạm vi dữ liệu bài tập sang cả 1000 và 2000 với các điều kiện còn lại, có 9 dòng và tổng 1.349 EUR. Không thể dùng kết quả khác phạm vi làm chứng minh tương đương hoặc cải thiện của báo cáo công ty 1000. Phạm vi rộng chỉ được xét trong tình huống mô phỏng đã nêu; trong hệ thật không tự cấp quyền hoặc đọc công ty ngoài phạm vi được phép. Muốn so A/B cần chốt lại cùng ngữ cảnh được duyệt và cùng yêu cầu.

</details>

### Bài 8. Viết kết luận có giới hạn

Dùng bảng năm lần ở mục 8 và hồ sơ giả thuyết mục 6. Viết một đoạn bàn giao bốn câu: hiện tượng, bằng chứng ưu tiên, điều kiện đúng số/quyền, và phần chưa có bằng chứng thực thi. Không được mô tả số giả lập như kết quả đã đo tại khách hàng.

<details>
<summary>Tự đối chiếu bài 8</summary>

Một cách viết: “Trong bộ kế hoạch học tập, A4 có exclusive wall 900 ms và nhận 4 triệu dòng trước khi filter loại 99%, nên đây là điểm điều tra ưu tiên. Phương án B giả lập lọc fact sớm, có median wall 280 ms so với 1.240 ms của A trên các lần giả lập đã cho. Chỉ chấp nhận một thay đổi thật khi đối chiếu cùng khóa, giá trị, grain và phạm vi quyền đều đạt, rồi đo lại dưới cùng điều kiện. Chưa có PLV, log hay phép đo HANA thật để xác nhận hiệu quả triển khai.”

</details>

## Câu hỏi tự kiểm tra

1. Một cached plan được xuất thành PLV có tự chứng minh runtime của lần người dùng vừa báo chậm không? Vì sao?
2. Vì sao phải đọc engine và time mode trước khi xếp hạng các operator tốn kém?
3. Actual output của join bằng estimate nhưng sai khóa ghép thì có thể vẫn sai báo cáo không?
4. Khi estimate bằng 0 nhưng actual dương, nên ghi chỉ tiêu sai lệch thế nào để không ngụy tạo một hệ số?
5. Vì sao node dùng chung có thể là rào cản hợp lý đối với filter pushdown?
6. Cùng 400 nhóm và cùng grand total đã đủ để chấp nhận một thay đổi hiệu năng chưa?
7. Khi thời gian database giảm nhưng thời gian người dùng đợi không giảm, nên giữ kết luận và điều tra tiếp ở ranh giới nào?

<details>
<summary>Gợi ý trả lời tự kiểm tra 1–7</summary>

1. **Không.** Cached plan cho biết phương án được lưu để tái sử dụng; cần gắn đúng SQL, tham số, mốc dữ liệu và bằng chứng thực thi với lần cần phân tích. Không đổi một plan có sẵn thành nhật ký runtime chưa có.
2. **Mỗi chế độ đo một đại lượng.** Với ca non-HEX của bài, exclusive wall giúp tách phần việc riêng; với HEX, tài liệu khuyến nghị CPU do đặc điểm pipeline/song song. Không so một cột CPU với wall rồi gọi đó là cùng chi phí.
3. **Có.** Estimate sát actual chỉ nói ước lượng sát đầu ra của phép toán ấy. Nghiệp vụ đúng còn phải giữ grain, khóa, giá trị và quy tắc ghép theo nguồn độc lập; ước lượng đúng không sửa điều kiện sai.
4. **Ghi ngoại lệ “estimate 0, actual dương”, kèm hai giá trị và cạnh.** Tỷ lệ không xác định vì mẫu số 0; không thay mẫu bằng 1 hay gán vô cực như một số đo thực tế để xếp hạng tốc độ.
5. **Một filter của một nhánh không nhất thiết thuộc các nhánh còn lại.** Đưa nó vào nguồn chung có thể loại dữ liệu mà nhánh khác cần. Phải chứng minh tính tương đương trên toàn bộ nơi tiêu thụ trước khi đề xuất thay đổi thuộc tính hoặc thiết kế.
6. **Chưa.** Hai nhóm có thể lệch bù nhau, mất khóa 0 hoặc đổi thuộc tính mà tổng chung vẫn khớp. Cần kiểm ở grain hợp đồng, độ phủ và tần suất khóa, giá trị theo nhóm/khóa cùng phạm vi quyền; sau đó mới xét phép đo hiệu năng tương đương.
7. **Chỉ xác nhận cải thiện trong ranh giới database đã đo.** Tách fetch/truyền toàn bộ kết quả, xử lý trung gian, số truy vấn và dựng giao diện nếu có bằng chứng được phép. Không tự quy mạng hay SAC là nguyên nhân chỉ từ phần chênh thời gian còn lại.

</details>

## Checklist nghiệm thu

- [ ] Đã ghi đúng statement, tham số, grain, snapshot và phạm vi dữ liệu/quyền cần giữ.
- [ ] Loại prepared/cached/executed và giới hạn bằng chứng được nêu rõ; cost không bị đổi thành ms.
- [ ] Engine, physical/logical mode, time mode và đơn vị của từng bảng được xác nhận.
- [ ] Actual và estimate được so trên cùng cạnh/chỉ tiêu; mẫu 0 hoặc thiếu actual được ghi ngoại lệ.
- [ ] Điểm điều tra có bằng chứng số dòng và phần việc riêng, không chọn chỉ từ inclusive lớn nhất.
- [ ] Lọc fact được phân biệt với lọc nhánh phải, lọc nhóm/rank và filter trên node dùng chung.
- [ ] Fixture nhỏ giữ 8 khóa/7 chứng từ, 350 EUR và P9; ca thiếu ngôn ngữ trả 15 dòng/700 EUR và bị từ chối.
- [ ] Đối chiếu hai chiều diễn ra sau kiểm NULL/trùng khóa; có so thuộc tính, số lần xuất hiện và giá trị.
- [ ] Mỗi phương án giữ đúng phạm vi quyền đã duyệt; không dùng bộ lọc báo cáo thay bằng chứng phân quyền.
- [ ] Timeline và số đo được đọc đúng ranh giới; median/khoảng không bị biến thành p95/p99 hoặc SLA.
- [ ] Hồ sơ tách fixture nhỏ khỏi plan lớn giả lập và tách kết quả kỳ vọng khỏi runtime chưa thực hiện.
- [ ] Ngoại lệ, bằng chứng bác bỏ và điều còn thiếu được bàn giao; không tự thu trace, cấp quyền hay sửa cấu hình hệ thật.

## 9. Kết luận và mẫu ghi nhớ khi làm việc

Đọc plan là nối một chỉ số runtime với một phép toán và một yêu cầu nghiệp vụ. Bắt đầu từ đúng statement/ngữ cảnh; phân biệt prepared với executed; theo dòng dữ liệu; chọn chỉ tiêu thời gian phù hợp; mở node bao; rồi viết giả thuyết đủ cụ thể để kiểm chứng. Kế hoạch chỉ là bằng chứng của phạm vi nó mô tả, không thay thế hợp đồng dữ liệu.

Mẫu ghi ngắn đã điền cho tình huống lớn (không dùng thay log thực thi):

```text
Statement / phạm vi: tình huống lớn mục 6; cùng hợp đồng công ty/kỳ/quyền đã chốt.
Loại bằng chứng: hai kế hoạch học tập A/B; không phải PLV hoặc log SAP thật.
Engine / mode / đơn vị: non-HEX / Inclusive Wall Time / ms; giả định không wait/pipeline.
Operator ưu tiên: A4; đầu vào fact 4.000.000, đầu ra 4.000.000; A5 còn 40.000.
Actual / estimate A4: 4.000.000 / 400.000 = 10; chưa xác định nguyên nhân lệch.
Thời gian A4: exclusive 900, inclusive 1.020; thời gian cuối A7 là 1.240.
Giả thuyết: thực hiện predicate chỉ thuộc fact trước join, vẫn giữ ngoại lệ thiếu tên.
Cửa kết quả: cần chứng minh khóa, giá trị, grain và quyền tương đương trên phạm vi lớn.
Cửa hiệu năng giả lập: median A/B 1.240/280; cần điều kiện đo tương đương khi thử thật.
Kết luận: ưu tiên điều tra A4; chưa đủ bằng chứng để xác nhận cải thiện triển khai.
```

## Tài liệu tham khảo

1. [SAP SQL Analyzer Tool for SAP HANA Guide, phiên bản 1.9.1](https://help.sap.com/doc/2e7f8912e56c4358a4e2fe85612cfce1/1.9.1/en-US/a5438beb1be14768a086ba2b13b57102_1.pdf): loại plan và các khu vực phân tích; chọn tài liệu khớp công cụ đang dùng.
2. [SAP Help — Read the Visualized SQL Query Plan](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/read-visualized-execution-plan?version=1.5.1): đọc operator/cạnh và ý nghĩa thời gian inclusive/exclusive, lưu ý CPU với HEX.
3. [SAP Help — Change Query Plan Graph Settings, phiên bản 1.10.0](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/change-settings?locale=en-US&state=PRODUCTION&version=1.10.0): lựa chọn metric và hiển thị actual/estimated.
4. [SAP Help — Change Global Settings](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/change-global-settings): định nghĩa các chế độ hiển thị chung.
5. [SAP Help — Timeline](https://help.sap.com/docs/sql-analyzer/sap-hana-sql-analyzer/timeline?version=1.9.1): đọc quan hệ thời gian của các thao tác.
6. [SAP Help — SQL Analyzer Tool for SAP HANA trong HANA Cloud Administration Guide](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-administration-guide/sql-analyzer-tool-for-sap-hana-f0c2cd381a39460aab7c20d9bb11f74d): công cụ phân tích kế hoạch SQL và tệp PLV.
7. [SAP Learning — Analyzing executions with the SQL Analyzer](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/analyzing-executions-with-the-sql-analyzer_e112a5ae-429d-4be6-bf56-6556d13e849f): phân tích hiệu năng thực thi calculation view.
8. [SAP Learning — Filtering Data](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/filtering-data_ba03aade-f9a2-46aa-a52a-5026b87bf7bb): filter trong node và rào cản ngữ nghĩa khi pushdown.
9. [SAP Learning — Optimizing Joins](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/optimizing-joins_c2a47077-c573-4ca3-95e2-be564528354d): cardinality và điều kiện tối ưu join.

Các fixture, bảng kế hoạch, timeline, số tiền, số lần đo và câu hỏi là nội dung học tập tự xây dựng. Các nguồn SAP giải thích khái niệm/công cụ, không phải nguồn chứng nhận cho kết quả triển khai hay các thời gian giả lập trong bài.
