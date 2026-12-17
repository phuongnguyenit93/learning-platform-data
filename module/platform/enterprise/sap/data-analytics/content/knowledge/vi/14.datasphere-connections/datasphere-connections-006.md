# Kiểm tra bộ lọc được đẩy về nguồn khi đọc từ xa

> **Trọng tâm bài học:** Kiểm chứng bộ lọc nào thực sự đi tới nguồn trong đúng lượt đọc từ xa, thay vì suy vị trí xử lý từ bộ lọc trên báo cáo. **Nguyên tắc cốt lõi:** Chỉ chấp nhận phép chuyển điều kiện khi tập khóa, giá trị, ngữ nghĩa chỉ tiêu và phạm vi quyền vẫn đúng; sau đó mới kết luận về vị trí thực thi và hiệu năng bằng những bằng chứng riêng.

## Mục tiêu học tập

- Phân biệt điều kiện logic, predicate gửi nguồn, residual local và chính sách truy cập bằng bảng ánh xạ của cùng một lượt đọc.
- Lập manifest kiểm chứng có đối tượng, persona, snapshot, grain, tham số và loại bằng chứng, đồng thời chỉ rõ phần chưa được quan sát.
- Tính và đối chiếu tập khóa, số dòng, số chứng từ và NET/COST/MARGIN theo từng tiền tệ cho U_A và U_AB trên fixture S1.
- Bác bỏ phép chuyển filter làm sai left join/NULL, ngưỡng sau tổng hợp hoặc mẫu số tỷ trọng bằng phản ví dụ và kết quả kỳ vọng.
- Phân tích estimate, actual, fetched rows/size và các ranh giới thời gian; tính mức giảm mà không suy diễn thành source scan, CPU hoặc SLA.
- Hoàn thiện hồ sơ A/B gồm sản phẩm kiểm chứng, nhánh ngoại lệ, cổng nghiệm thu và kết luận có giới hạn, không tự mở rộng quyền hay chạy thử trên SAP thật.

Một báo cáo Datasphere chỉ hiển thị tháng 11 không có nghĩa nguồn chỉ phải trả dữ liệu tháng 11. Cùng một kết quả bốn nhóm tiền có thể được tạo bằng hai đường: nguồn gửi một tập rất lớn rồi Datasphere lọc tại chỗ, hoặc nguồn thực hiện điều kiện phù hợp trước khi trả dữ liệu. Bài học này hướng dẫn **chứng minh vị trí lọc bằng bằng chứng của đúng lượt đọc**, đồng thời giữ nguyên tập chứng từ, số tiền và phạm vi truy cập.

Trong module SAP Data Analytics, mục đích không phải làm một biểu đồ chạy nhanh bằng mọi giá. Phải giải thích được từ chứng từ nguồn tới đầu ra Datasphere và báo cáo tiêu thụ: dòng nào được chọn, điều kiện nào được thực thi ở đâu, số nào chỉ là ước lượng, và thay đổi có làm sai ý nghĩa chỉ tiêu không.

Bài sử dụng hoàn toàn dữ liệu tổng hợp. Tên nguồn, connection, view, danh tính, mã lượt và kế hoạch đều là thiết kế học tập, không phải đối tượng SAP chuẩn. SQL chỉ đọc hằng số; JavaScript chỉ tính trong bộ nhớ, không có kết nối mạng. Không đăng nhập SAP, không lấy trace hay đọc monitoring ngoài quyền, không thay cấu hình bảo mật hoặc khởi chạy thử tải hệ thống thật. Các bảng thời gian bên dưới là giả lập, không phải số đo đã thực thi.

## 1. Bối cảnh và bộ bằng chứng cần bàn giao

Sau khi hoàn thành bài, người học cần lập được một hồ sơ kiểm chứng gồm:

- Hợp đồng phạm vi đọc: đối tượng, phiên bản, snapshot, danh tính, công ty, kỳ, trạng thái, tiền tệ và grain.
- Bảng điều kiện yêu cầu, điều kiện xuất hiện trong lời gọi nguồn và điều kiện còn xử lý tại Datasphere.
- Bộ số kỳ vọng độc lập, có khóa, số dòng, số chứng từ và số tiền theo từng currency.
- Bằng chứng của đúng lượt thực thi: câu lệnh đi nguồn đầy đủ hoặc tham số tương ứng, trạng thái, số dòng và metric có đơn vị.
- Kết luận tách ba cửa: đúng dữ liệu, có căn cứ về vị trí thực thi, và có cải thiện trong điều kiện đo tương đương.

**Nguyên tắc làm việc:** không chuyển một điều kiện xuống thấp hơn chỉ vì nhìn có vẻ tiết kiệm. Trước tiên phải chứng minh phép chuyển giữ nguyên câu hỏi nghiệp vụ. Sau đó mới xác minh adapter và bộ tối ưu có thực thi điều kiện tại nguồn trong lượt cần kiểm hay không.

### 1.1. Bốn câu nói có mức bảo đảm khác nhau

| Câu kết luận | Bằng chứng thực sự cần | Điều chưa thể suy ra |
|---|---|---|
| Báo cáo đã lọc đúng tháng 11 | Tập khóa và thuộc tính đầu ra khớp hợp đồng | Vị trí thực thi bộ lọc |
| Điều kiện ngày nằm trong yêu cầu gửi nguồn | Lời gọi nguồn đầy đủ của đúng lượt và binding đã xác nhận | Nguồn dùng index hay quét bao nhiêu dòng |
| Số dòng qua ranh giới remote đã giảm | Runtime metric đúng lượt, trạng thái hoàn tất, cùng grain | CPU nguồn giảm tương ứng |
| Phương án mới tốt hơn cho sản phẩm này | Đúng số/quyền trước–sau, bằng chứng vị trí, phép đo cùng ranh giới | SLA sản xuất hoặc mọi truy vấn đều tốt hơn |

Một ô tổng khớp không thay thế ba loại bằng chứng còn lại. Tương tự, một câu lệnh chứa `WHERE` không chứng minh dữ liệu trả về đủ khóa hoặc không bị nhân bởi phép ghép phía sau.

## 2. Tách các lớp thường bị gọi chung là “lọc ở nguồn”

### 2.1. Đường đi của một yêu cầu báo cáo

Trong mô hình federated, remote table đại diện cho dữ liệu ở hệ thống khác. SAP mô tả các cơ chế truy cập và khả năng sao chép riêng trong [Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f). Vì thế, trước khi nói về pushdown, phải xác nhận lượt đọc thật sự đi qua nguồn từ xa, hay đã dùng bản local/replica/cache theo thiết kế.

```mermaid
flowchart TD
    A["Chốt báo cáo, persona và snapshot"] --> B["Ghi điều kiện logic của lượt đọc"]
    B --> C["Xác nhận remote hay bản đã lưu"]
    C --> D["Đọc kế hoạch và lời gọi nguồn được phép"]
    D --> E["Tách điều kiện remote và residual local"]
    E --> F["So khóa, giá trị, nhóm và tiền tệ"]
    F --> G{"Giữ đúng hợp đồng dữ liệu và quyền?"}
    G -->|Không| H["Bác phương án, giữ ngoại lệ"]
    G -->|Có| I["Đọc actual, estimate và số dòng qua ranh giới"]
    I --> J["So thời gian và tải cùng phạm vi đo"]
    J --> K["Kết luận có giới hạn và điều kiện kiểm lại"]
    H --> K
```

Sơ đồ là quy trình lập luận, không phải thứ tự vật lý bắt buộc của optimizer. Một truy vấn logic có thể được viết lại, tách thành nhiều yêu cầu hoặc thực thi một phần tại nguồn theo khả năng của connection/adapter và loại biểu thức.

### 2.2. Các vị trí khác nhau

| Vị trí | Ví dụ của bài | Cách kiểm đúng |
|---|---|---|
| Chính sách đọc nguồn | Danh tính nguồn chỉ được A100/B200 | Xác nhận riêng với người phụ trách, không thay bằng filter báo cáo |
| Lựa chọn nghiệp vụ trong query | Năm 2026, kỳ 011, POSTED, ngày trong tháng 11 | So yêu cầu, binding và tập khóa kỳ vọng |
| Điều kiện được gửi tới nguồn | Điều kiện ngày thuộc lời gọi outbound đã tương quan | Đọc đúng phần remote, không chỉ SQL bao ngoài |
| Điều kiện còn local | Chuẩn hóa hoặc biểu thức chưa được thực thi remote | Đọc kế hoạch và giải thích residual filter |
| Lọc sau tổng hợp | Chỉ nhận nhóm có NET từ 600 trở lên | So theo grain nhóm, không đổi thành lọc dòng |
| Lọc giao diện | Chọn P1 trên visual đã có tập dữ liệu | Kiểm tác động lên measure, mẫu số, cache và query mới |
| Giới hạn mẫu | Chỉ lấy một số dòng để preview | Không coi mẫu bị cắt là toàn bộ kết quả |
| Bộ lọc khi nạp replica | Giới hạn dữ liệu của một lần sao chép | Không dùng log nạp thay bằng chứng của query federated |

Bài này kiểm **điều kiện của lượt truy vấn remote**. Nó không hướng dẫn thay bộ lọc nạp hay chuyển phương thức lưu trữ. Một bản replica ít dòng có thể chạy nhanh nhưng mang mốc dữ liệu khác; đó là thay đổi kiến trúc cần hồ sơ và nghiệm thu riêng.

### 2.3. Pushdown không phải quyền truy cập

Filter nghiệp vụ chọn một phần dữ liệu người chạy được phép đọc. Chính sách quyền quyết định giới hạn có thể đọc. Hai việc không thay nhau.

Trong case, tài khoản nguồn mô phỏng `RT_AB1` được phê duyệt đọc A100/B200; persona báo cáo `U_AB` cũng có phạm vi hai công ty. `U_A` chỉ có A100 và có kỳ vọng riêng. Không bỏ điều kiện công ty khi thử hiệu năng, không dùng một nguồn rộng hơn để làm kết quả đầy đủ rồi lọc lại cho người xem.

Nếu quyền chỉ cho đầu ra tổng hợp, người kiểm không tự xin raw hoặc chuyển sang đối tượng thấp hơn. Họ ghi rõ mức bảo đảm còn thiếu và yêu cầu bằng chứng từ người có trách nhiệm qua quy trình được duyệt. Trong bài, mọi trường hợp vượt phạm vi là đầu ra sai được dựng sẵn từ fixture, không phải chỉ dẫn tạo đường đọc vượt quyền.

## 3. Chốt đối tượng, danh tính và loại bằng chứng

### 3.1. Phiếu ngữ cảnh của case PD-06

| Mục | Giá trị học tập đã chốt | Vì sao phải giữ |
|---|---|---|
| Bài toán | Báo cáo NET/COST/MARGIN tháng 11 từ chứng từ tổng hợp | Không đổi chỉ tiêu khi tối ưu |
| Nguồn/đối tượng | SYN / `SRC_DOC_PD06` | Không suy là bảng SAP vận hành |
| Datasphere | HANA database space mô phỏng `SP_ANALYTICS` | Không áp khả năng này nguyên xi cho file space |
| Connection/remote table | `CONN_PD06` / `RT_DOC_PD06` | Ghi đúng identity và data access hiệu lực |
| Mô hình | `V_PD06` phiên bản thiết kế V1, runtime cần xác nhận riêng | Save và deploy không đồng nghĩa |
| Mốc dữ liệu | S1, source as of 2026-11-30 10:00+07:00 | Hai lần so phải cùng dữ kiện |
| Phạm vi kỹ thuật | SYN, client 100, ledger 0L, năm tài chính 2026 | Khóa và lát nguồn có phạm vi |
| Lát nghiệp vụ | Kỳ 011, POSTED, từ 01/11 bao gồm tới 01/12 không bao gồm | Không lọt ngày ranh giới |
| Đơn vị | Tiền giao dịch có dấu, USD/EUR tách riêng | Không tạo tổng chéo currency |
| Persona | U_A hoặc U_AB; chốt một persona cho mỗi lượt so | Không dùng chênh quyền làm hiệu năng giả |
| Dữ liệu đầu ra chi tiết | Một dòng trên khóa chứng từ đầy đủ | So khóa trước khi so tổng |
| Mức báo cáo | COMPANY/CURRENCY và tỷ lệ từ các tổng | Không cộng tỷ lệ dòng |

Năm/kỳ tài chính và khoảng ngày là hai điều kiện độc lập trong fixture. Bài không cho phép suy rằng kỳ 011 luôn chính là tháng 11 của mọi hệ thống SAP. Triển khai thật phải theo lịch tài chính của nguồn và định nghĩa ngày dùng cho chỉ tiêu.

### 3.2. Đủ định danh để tìm đúng lượt

Hồ sơ không cần chứa endpoint hoặc bí mật. Nó cần các tham chiếu đã được duyệt: connection ID, object/version, RUN_ID, thời gian có timezone, persona, danh tính hiệu lực được xác nhận, snapshot và các tham số thực dùng. Nếu cùng một visual phát nhiều truy vấn, gắn các request con với lượt gốc, không chỉ chọn request trông nhanh nhất.

Một câu lệnh được lưu từ hôm trước có thể đúng cú pháp nhưng không phải câu lệnh của lượt đo hôm nay. Tên view bằng nhau cũng không chứng minh cùng runtime, adapter hoặc trạng thái replica. Khi không tương quan được bằng chứng, trạng thái là **chưa xác minh**, không phải “không có pushdown” hay “đã pushdown”.

### 3.3. Nguồn bằng chứng và giới hạn

SAP có [Remote Queries monitor](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md) để quan sát yêu cầu đi qua federation. Hồ sơ học tập chỉ dùng bảng mô phỏng của các thông tin cần đọc, không yêu cầu truy cập monitor thật. Khi được giao kiểm ở sandbox, người có quyền xác nhận phần statement đầy đủ, tham số và trạng thái của đúng lượt.

Không dùng sự vắng mặt của một entry làm bằng chứng duy nhất: cần xét loại đường đọc, thời điểm, giới hạn hiển thị và quyền quan sát. Tài liệu monitor cũng phân biệt phạm vi federation với Data Flows; một lần Data Flow không có entry ở đây không tự chứng minh đã lỗi hoặc không chạy.

Với kế hoạch, phân biệt `estimated` là dự đoán của optimizer và `actual` là quan sát lúc thực thi. Chỉ có explain plan thì chưa được ghi đã quan sát remote row count. Nếu một công cụ phân tích có tùy chọn simulation hoặc thực thi, nó có thể tiêu thụ tài nguyên. Không tự bật tracing hoặc chạy View Analyzer để bổ sung bằng chứng khi chưa được phép; dùng hồ sơ đã được người phụ trách cung cấp.

## 4. Fixture chứng từ và kết quả chuẩn

### 4.1. Dữ liệu S1

Tất cả dòng thuộc SOURCE=SYN, CLIENT=100. Bảng ghi thêm ledger/year để làm lộ sai phạm vi. Khóa dòng là SOURCE/CLIENT/LEDGER/COMPANY/FY/DOC/ITEM. `LINE_ID` chỉ là alias dễ đọc của fixture; không thay định nghĩa khóa nguồn khi triển khai thật. Amount có hai chữ số thập phân, bảng dùng số nguyên để dễ tự tính.

| LINE_ID | LEDGER | COMPANY | FY | PERIOD | POSTED_ON | STATE | DOC | ITEM | PRODUCT | CURR | NET | COST |
|---|---|---|---:|---|---|---|---|---|---|---|---:|---:|
| L01 | 0L | A100 | 2026 | 011 | 2026-11-01 | POSTED | D001 | 10 | P1 | USD | 1000 | 600 |
| L02 | 0L | A100 | 2026 | 011 | 2026-11-05 | POSTED | D001 | 20 | P2 | USD | 200 | 150 |
| L03 | 0L | A100 | 2026 | 011 | 2026-11-10 | POSTED | D002 | 10 | P1 | USD | -100 | -60 |
| L04 | 0L | A100 | 2026 | 011 | 2026-11-15 | POSTED | D003 | 10 | P9 | USD | 0 | 0 |
| L05 | 0L | A100 | 2026 | 011 | 2026-11-20 | POSTED | D004 | 10 | P3 | EUR | 300 | 210 |
| L06 | 0L | A100 | 2026 | 011 | 2026-11-30 | POSTED | D005 | 10 | P2 | USD | 100 | 70 |
| L07 | 0L | B200 | 2026 | 011 | 2026-11-02 | POSTED | D001 | 10 | P1 | USD | 500 | 325 |
| L08 | 0L | B200 | 2026 | 011 | 2026-11-18 | POSTED | D006 | 10 | P2 | USD | -50 | -35 |
| L09 | 0L | B200 | 2026 | 011 | 2026-11-25 | POSTED | D007 | 10 | P3 | EUR | 100 | 70 |
| L10 | 0L | B200 | 2026 | 011 | 2026-11-30 | POSTED | D008 | 10 | P9 | USD | 50 | 40 |
| L11 | 0L | C300 | 2026 | 011 | 2026-11-12 | POSTED | D009 | 10 | P1 | USD | 700 | 490 |
| L12 | 0L | A100 | 2026 | 010 | 2026-10-31 | POSTED | D010 | 10 | P1 | USD | 800 | 560 |
| L13 | 0L | A100 | 2026 | 012 | 2026-12-01 | POSTED | D011 | 10 | P1 | USD | 900 | 630 |
| L14 | 0L | A100 | 2026 | 011 | 2026-11-22 | DRAFT | D012 | 10 | P2 | USD | 400 | 280 |
| L15 | 0L | A100 | 2025 | 011 | 2025-11-21 | POSTED | D013 | 10 | P1 | USD | 500 | 350 |
| L16 | 2L | A100 | 2026 | 011 | 2026-11-23 | POSTED | D014 | 10 | P2 | USD | 60 | 40 |

S1 có 16 dòng tổng hợp. Theo hồ sơ RT_AB1, đường đọc kỹ thuật chỉ được A100/B200, nên tập nguồn được phép của case có 15 dòng, không có L11. Từ tập được phép ấy, lát nghiệp vụ chính giữ L01–L10. Đây là hai phép chọn khác nhau; việc fixture có L11 không cấp phép đọc một dòng C300 trên nguồn thật.

L01 và L07 có cùng DOC/ITEM nhưng khác công ty, nên khác khóa. L01/L02 cùng chứng từ A100/D001. Vì vậy U_AB có 10 dòng nhưng 9 chứng từ, không phải 8. Không đếm DOC đơn lẻ xuyên công ty rồi lấy kết quả làm độ phủ chứng từ.

### 4.2. Kết quả theo công ty và tiền tệ

| Persona/nhóm | Số dòng | Chứng từ trong nhóm | NET | COST | MARGIN | MARGIN/NET |
|---|---:|---:|---:|---:|---:|---:|
| U_A, A100/USD | 5 | 4 | 1200 | 760 | 440 | 36.666667% |
| U_A, A100/EUR | 1 | 1 | 300 | 210 | 90 | 30% |
| U_AB, B200/USD | 3 | 3 | 500 | 330 | 170 | 34% |
| U_AB, B200/EUR | 1 | 1 | 100 | 70 | 30 | 30% |

Hai nhóm A100 của U_AB trùng đúng hai nhóm U_A khi giữ cùng S1 và ngữ nghĩa. U_A có 6 dòng/5 chứng từ; U_AB có 10 dòng/9 chứng từ. Tổng theo currency của U_AB là USD 1700/1090/610 và EUR 400/280/120 cho NET/COST/MARGIN. Tỷ lệ USD tính `610/1700`, khoảng 35.882353%, không lấy trung bình 36.666667% và 34%.

Bộ kiểm bổ sung cho U_AB/USD: NET dương 1850, NET âm -150, NET trị tuyệt đối 2000. Tổng có dấu 1700 không thay thế các giá trị này và các phép so khóa. Chúng hỗ trợ khoanh vùng chứ cũng không chứng minh mọi dòng đúng.

### 4.3. Text để kiểm phép ghép phía sau bộ lọc

| PRODUCT | LANG | PRODUCT_TEXT |
|---|---|---|
| P1 | vi | Bơm |
| P1 | en | Pump |
| P2 | vi | Van |
| P2 | en | Valve |
| P3 | vi | Dịch vụ |
| P3 | en | Service |

Text không có P9. Hợp đồng làm giàu yêu cầu **giữ mọi fact**, lấy text tiếng Việt nếu có, và ghi trạng thái thiếu text. Khi ghép đúng, L04/L10 vẫn còn với text NULL. Đây là ngoại lệ master data, không phải lý do xóa fact trước khi so hiệu năng.

## 5. SQL chỉ đọc để kiểm câu hỏi, không để giả lập optimizer

### 5.1. Truy vấn tự chứa trên hằng số

Câu lệnh dưới dùng cú pháp HANA SQL cho fixture, không đọc một remote table thật. Nó giúp tính đường cơ sở, không chứng minh pushdown vật lý. Chưa có xác nhận runtime HANA cho bài; các kết quả được kiểm bằng oracle cục bộ ở mục 9.

```sql
WITH raw_data
(LINE_ID, LEDGER_ID, COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD,
 POSTED_ON_TEXT, DOC_STATE, DOCUMENT_ID, ITEM_ID, PRODUCT_ID,
 CURRENCY_CODE, NET_INPUT, COST_INPUT) AS (
 SELECT 'L01','0L','A100',2026,'011','2026-11-01','POSTED','D001','10','P1','USD',1000,600 FROM DUMMY
 UNION ALL SELECT 'L02','0L','A100',2026,'011','2026-11-05','POSTED','D001','20','P2','USD',200,150 FROM DUMMY
 UNION ALL SELECT 'L03','0L','A100',2026,'011','2026-11-10','POSTED','D002','10','P1','USD',-100,-60 FROM DUMMY
 UNION ALL SELECT 'L04','0L','A100',2026,'011','2026-11-15','POSTED','D003','10','P9','USD',0,0 FROM DUMMY
 UNION ALL SELECT 'L05','0L','A100',2026,'011','2026-11-20','POSTED','D004','10','P3','EUR',300,210 FROM DUMMY
 UNION ALL SELECT 'L06','0L','A100',2026,'011','2026-11-30','POSTED','D005','10','P2','USD',100,70 FROM DUMMY
 UNION ALL SELECT 'L07','0L','B200',2026,'011','2026-11-02','POSTED','D001','10','P1','USD',500,325 FROM DUMMY
 UNION ALL SELECT 'L08','0L','B200',2026,'011','2026-11-18','POSTED','D006','10','P2','USD',-50,-35 FROM DUMMY
 UNION ALL SELECT 'L09','0L','B200',2026,'011','2026-11-25','POSTED','D007','10','P3','EUR',100,70 FROM DUMMY
 UNION ALL SELECT 'L10','0L','B200',2026,'011','2026-11-30','POSTED','D008','10','P9','USD',50,40 FROM DUMMY
 UNION ALL SELECT 'L11','0L','C300',2026,'011','2026-11-12','POSTED','D009','10','P1','USD',700,490 FROM DUMMY
 UNION ALL SELECT 'L12','0L','A100',2026,'010','2026-10-31','POSTED','D010','10','P1','USD',800,560 FROM DUMMY
 UNION ALL SELECT 'L13','0L','A100',2026,'012','2026-12-01','POSTED','D011','10','P1','USD',900,630 FROM DUMMY
 UNION ALL SELECT 'L14','0L','A100',2026,'011','2026-11-22','DRAFT','D012','10','P2','USD',400,280 FROM DUMMY
 UNION ALL SELECT 'L15','0L','A100',2025,'011','2025-11-21','POSTED','D013','10','P1','USD',500,350 FROM DUMMY
 UNION ALL SELECT 'L16','2L','A100',2026,'011','2026-11-23','POSTED','D014','10','P2','USD',60,40 FROM DUMMY
), typed_data AS (
 SELECT 'SYN' AS SOURCE_ID, '100' AS CLIENT_ID,
        LINE_ID, LEDGER_ID, COMPANY_CODE, FISCAL_YEAR, FISCAL_PERIOD,
        CAST(POSTED_ON_TEXT AS DATE) AS POSTED_ON,
        DOC_STATE, DOCUMENT_ID, ITEM_ID, PRODUCT_ID, CURRENCY_CODE,
        CAST(NET_INPUT AS DECIMAL(18,2)) AS NET_AMOUNT,
        CAST(COST_INPUT AS DECIMAL(18,2)) AS COST_AMOUNT
 FROM raw_data
), scoped AS (
 SELECT * FROM typed_data
 WHERE SOURCE_ID = 'SYN' AND CLIENT_ID = '100'
   AND LEDGER_ID = '0L' AND FISCAL_YEAR = 2026
   AND FISCAL_PERIOD = '011' AND DOC_STATE = 'POSTED'
   AND COMPANY_CODE IN ('A100','B200')
   AND POSTED_ON >= DATE'2026-11-01'
   AND POSTED_ON < DATE'2026-12-01'
)
SELECT COMPANY_CODE, CURRENCY_CODE,
       COUNT(*) AS ROW_COUNT,
       COUNT(NET_AMOUNT) AS KNOWN_NET_COUNT,
       COUNT(COST_AMOUNT) AS KNOWN_COST_COUNT,
       SUM(NET_AMOUNT) AS NET_AMOUNT,
       SUM(COST_AMOUNT) AS COST_AMOUNT,
       SUM(NET_AMOUNT)-SUM(COST_AMOUNT) AS MARGIN_AMOUNT,
       (SUM(NET_AMOUNT)-SUM(COST_AMOUNT))
           / NULLIF(SUM(NET_AMOUNT),0) AS MARGIN_RATE
FROM scoped
GROUP BY COMPANY_CODE, CURRENCY_CODE
ORDER BY COMPANY_CODE, CURRENCY_CODE;
```

Kết quả có bốn nhóm theo bảng mục 4.2. Bộ đếm KNOWN bằng ROW_COUNT trong fixture gốc; nếu có tiền NULL, đây chỉ là phần tổng đã biết, chưa được công bố là tổng đầy đủ. Bài không dùng CAST hay COALESCE để hợp thức hóa một số tiền thiếu.

Muốn kiểm chi tiết, giữ nguyên các CTE và thay duy nhất SELECT cuối bằng danh sách cột cần so theo khóa; muốn kiểm số chứng từ, nhóm theo đầy đủ SOURCE/CLIENT/LEDGER/COMPANY/FY/DOCUMENT rồi đếm các nhóm. Không lắp hai SELECT cuối vào cùng một statement và không dùng tổng bốn nhóm để tự suy số chứng từ toàn phạm vi.

### 5.2. Hai hình thức logic tương đương trong phạm vi hẹp

Với một nguồn, một snapshot và phép chọn chỉ phụ thuộc các thuộc tính nguyên gốc của fact, hai cách sau mô tả cùng tập S1 đã chốt: lọc các fact được phép trước bước làm giàu, hoặc lọc cùng fact ở phía trên một phép làm giàu đã được chứng minh không làm mất/nhân fact. Điều này cần các điều kiện về join, biểu thức và quyền giữ nguyên.

Không biến lập luận đó thành khẳng định optimizer chắc chắn sẽ tạo một remote statement cụ thể. SQL do người viết trình bày là **ý định logic**; vị trí vật lý cần bằng chứng runtime/kế hoạch của đúng đường. Đặc biệt, một CTE trong SQL không tự là hàng rào materialization, không có nghĩa nó luôn chạy trước hoặc luôn local.

Các biến thể statement minh họa ở mục 6 chỉ dùng để đọc hồ sơ. Không sao chép tên `SRC_DOC_PD06` vào tenant để thử tìm nguồn. Việc cấp quyền, triển khai model hoặc chạy một query trên nguồn thật không nằm trong bài này.

## 6. Đọc bằng chứng remote và local trên cùng một lượt

### 6.1. Điều kiện nằm ở đâu?

Bảng sau là bản ghi **giả lập** của hai phương án A/B, cùng U_AB/RT_AB1/S1, cùng cột đầu ra. “Remote” là ranh giới gửi yêu cầu tới hệ nguồn; nó không đồng nghĩa mọi bộ lọc bên trong database nguồn đều dùng index.

| Điều kiện | Yêu cầu nghiệp vụ | A: outbound giả lập | A: local | B: outbound giả lập | B: local |
|---|---|---|---|---|---|
| Công ty A100/B200 | Có, đồng thời phù hợp phạm vi được duyệt | Có | Kiểm bảo toàn | Có | Kiểm bảo toàn |
| Ledger 0L, FY 2026 | Có | Chưa có | Có | Có | Có thể kiểm lại |
| Kỳ 011, POSTED | Có | Chưa có | Có | Có | Có thể kiểm lại |
| Khoảng ngày nửa mở | Có | Chưa có | Có | Có | Có thể kiểm lại |
| Chọn text vi | Làm giàu, giữ fact | Xử lý tại lớp text của case | Có | Không suy được từ filter fact | Có |
| Margin rate | Tỷ lệ ở grain báo cáo | Không | Từ SUM NET/COST | Không | Từ SUM NET/COST |

Một điều kiện xuất hiện cả remote và local không tự là lỗi. Có thể một bước local vẫn kiểm lại điều kiện. Cần đọc biểu thức, grain và kết quả, không xóa một residual predicate chỉ để sơ đồ trông sạch.

### 6.2. Bản mô tả outbound của A/B

```text
HỒ SƠ MINH HỌA, KHÔNG PHẢI LOG SAP HAY LỆNH ĐỂ CHẠY
RUN A: source identity RT_AB1, snapshot S1, trạng thái hoàn tất.
Remote request: chọn cùng bộ cột fact; giới hạn COMPANY vào A100/B200.
Local residual: LEDGER=0L, FY=2026, PERIOD=011, STATE=POSTED,
                POSTED_ON >= 2026-11-01 và POSTED_ON < 2026-12-01.

RUN B: cùng source identity, snapshot và bộ cột với A.
Remote request: giới hạn COMPANY, LEDGER, FY, PERIOD, STATE,
                và hai cận POSTED_ON như hợp đồng.
Local: làm giàu text vi bằng left join đã kiểm duy nhất;
       tổng hợp COMPANY/CURRENCY; tính tỷ lệ từ các tổng.
```

Trên fixture nhỏ, A có thể đưa 15 dòng được phép qua ranh giới rồi còn 10 sau lọc local. B có thể đưa đúng 10 dòng qua ranh giới. **Hai tập cuối phải có cùng L01–L10 và cùng giá trị**, không chỉ cùng số nhóm.

Hồ sơ trên cố ý không nêu cú pháp adapter. Với SQL nguồn, điều kiện có thể xuất hiện qua bí danh hoặc bind parameter. Với giao thức khác, điều kiện có thể được diễn đạt theo cơ chế riêng. Không tìm một chuỗi `WHERE` nguyên văn rồi kết luận chung cho mọi loại source. Phải ánh xạ biểu thức và giá trị thực có hiệu lực bằng tài liệu đúng type/feature.

### 6.3. Prepared/explain, actual và lời gọi thật không thay nhau

| Bằng chứng | Đọc được | Không đủ để kết luận |
|---|---|---|
| Mã SQL hoặc graphical filter | Ý định điều kiện ở design-time | Đã có remote pushdown |
| Explain/estimated plan | Phương án và ước lượng tại thời điểm lập kế hoạch | Số dòng fetched thực tế |
| Executed plan của đúng query | Operator/metric đã ghi trong lượt thực thi | Mọi thống kê nguồn đều sẵn có |
| Outbound statement đầy đủ/binding | Điều kiện được gửi trong request cụ thể | Nguồn không scan dòng nào khác |
| Remote query hoàn tất và row metric | Phần giao tiếp quan sát được theo định nghĩa metric | Đã đọc toàn bộ detail của báo cáo |
| Kết quả đối chiếu fixture | Tính đúng logic trên tập học tập | Tenant thật đã đạt |

[Getting Started with View Analyzer](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/e0aeddba00b14be29b5e49b47001d43b.html) phân biệt các chế độ phân tích, trong đó một số chế độ chạy simulation. Nếu hồ sơ dùng bằng chứng từ đó, cần ghi loại thao tác, đối tượng, thời gian và quyền phù hợp. Bài không yêu cầu thực hiện các chế độ này.

## 7. Những phép chuyển filter dễ làm đúng hiệu năng nhưng sai nghiệp vụ

### 7.1. Chuyển điều kiện text từ ON sang WHERE

Hợp đồng là giữ toàn bộ fact và chỉ lấy text vi. Với left join, ràng buộc ngôn ngữ ở nhánh text hoặc điều kiện ON giúp P9 vẫn tồn tại khi thiếu mô tả. Nếu đưa `LANG='vi'` thành điều kiện WHERE sau ghép, các dòng không có text có LANG NULL và bị loại.

Trong fixture U_AB, L04 và L10 biến mất: còn 8 dòng, USD NET/COST/MARGIN thành 1650/1050/600; EUR giữ 400/280/120. L04 có tiền 0 nên mất riêng nó không đổi tổng, còn L10 làm tổng USD giảm 50. Không gọi kết quả này là tối ưu tương đương; nó đã đổi hợp đồng bảo toàn fact.

Nếu bỏ hẳn ngôn ngữ, tám fact có P1/P2/P3 khớp hai text, hai fact P9 vẫn giữ một lần. Kết quả thành 18 dòng; USD NET/COST là 3350/2140, EUR 800/560. Đây là lỗi fan-out của join, không phải bằng chứng filter fact đã hoặc chưa được pushdown.

### 7.2. Thay HAVING của nhóm bằng WHERE của dòng

Câu hỏi “công ty/tiền tệ nào có tổng NET ít nhất 600” cần gộp trước rồi chọn nhóm. Trong fixture, nhóm A100/USD có 1200 và được giữ, bao gồm cả L03=-100 và L04=0. Nếu đổi thành “chỉ lấy dòng NET từ 600”, chỉ còn L01=1000.

Hai kết quả khác nhau dù truy vấn sau có thể đọc ít dòng hơn. Một filter measure ở giao diện còn phải biết đó là lọc dòng nguồn, lọc member hay lọc aggregate. Tên field NET giống nhau không làm ba loại điều kiện tương đương.

SAP Learning [Filtering Data](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/filtering-data_ba03aade-f9a2-46aa-a52a-5026b87bf7bb) mô tả hành vi filter theo node của HANA calculation view. Khi mô hình nguồn là calculation view, phải đọc ngữ nghĩa đúng node đó; không áp tùy chọn từ công cụ khác hoặc suy bằng vị trí hộp trên hình.

### 7.3. Giữ số tiền nhưng làm đổi mẫu số

Một chỉ tiêu khác của case là tỷ trọng NET P1 trên toàn USD trong lát báo cáo U_AB. P1 có L01/L03/L07, NET=1400 USD; mẫu số toàn USD là 1700, tỷ trọng khoảng 82.352941%.

Nếu đẩy PRODUCT=P1 vào trước bước tính mẫu số, bộ dữ liệu chỉ còn P1 và tỷ trọng thành 100%, mặc dù ô NET P1 vẫn là 1400. Phải tách yêu cầu “chỉ hiện P1” với yêu cầu “chỉ tính trên P1”. Đối chiếu cả thành phần tử/mẫu và ngữ cảnh của measure; một grand total khớp không xác nhận tỷ trọng giữ nguyên.

Tương tự, không chuyển một filter xuống trước rank/top-N, window calculation hoặc aggregation mà chưa chứng minh quy tắc tập chọn. Bài không đưa một quy tắc ép mọi filter xuống nguồn. Nó yêu cầu nêu nơi **không được** di chuyển do hợp đồng nghiệp vụ.

### 7.4. NULL, kiểu dữ liệu và ngày có timezone

- Với predicate so sánh, NULL không được hiểu thành 0 hoặc chuỗi rỗng. Một dòng thiếu POSTED_ON có thể bị loại khỏi điều kiện ngày; cần ca chất lượng dữ liệu riêng trước khi kết luận tập đủ.
- Nếu L02 có NET=NULL, SUM của phần USD đã biết là 1500, nhưng tổng USD đầy đủ chưa biết. Giữ KNOWN_COUNT và trạng thái thiếu, không đổi NULL thành 0 để đạt số kỳ vọng.
- Tránh chuyển kiểu ngày của cột chỉ để khớp chuỗi giao diện mà không đọc kiểu nguồn. Predicate trên DATE khác so sánh chuỗi hoặc cắt timestamp theo timezone khác.
- Khoảng nửa mở trong fixture giữ 30/11 và loại 01/12. Với timestamp nguồn, hai cận phải có quy ước timezone nhất quán; không mặc định ngày người xem bằng ngày hệ nguồn.
- CAST, hàm chuỗi, phép tính động hoặc table function có thể làm thay đổi khả năng thực thi remote. Không khẳng định chỉ bỏ một hàm là chắc chắn có pushdown; cần kiểm lại tương đương và bằng chứng đúng adapter.

### 7.5. DISTINCT, LIMIT và aggregation có thể che lỗi

`DISTINCT` không sửa một join sai: hai text khác nhau vẫn tạo hai dòng; khử theo amount còn làm mất giao dịch hợp lệ có cùng tiền. `LIMIT` hoặc preview bị cắt có thể giảm số fetched nhưng không chứng minh filter đã được gửi.

Nếu aggregation được thực thi tại nguồn, đầu ra qua ranh giới có thể chỉ còn bốn nhóm. Bốn không phải số fact đóng góp và cũng không phải số dòng nguồn đã scan. Cần kết quả nhóm đúng và bằng chứng chi tiết phù hợp với mức chấp nhận. Không buộc một đầu ra aggregate phải có mười dòng chi tiết; cũng không bịa đã so mười khóa từ một bảng bốn dòng.

## 8. Đọc số dòng và thời gian mà không phóng đại kết quả

### 8.1. Metric nào nói về ranh giới nào?

Tài liệu HANA Cloud [M_REMOTE_STATEMENTS](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-data-access-guide/20b9a2217519101483f6949244f55513.html?locale=en-US&version=2026_3_QRC) phân biệt các metric như fetched records/size, thời gian remote và metric phía server. Khi hồ sơ được cung cấp có những trường đó, giữ đúng đơn vị: thời gian remote tổng thể dùng ms, một số thời gian xử lý/CPU phía server dùng microsecond. Không cộng hoặc so hai giá trị số trần.

`FETCHED_RECORD_COUNT` không phải số dòng scan tại nguồn. `FETCHED_SIZE` cũng không tự là toàn bộ lưu lượng network. Một số metric có thể bằng 0 khi nguồn không cung cấp thông tin. Khi thiếu ý nghĩa hoặc dữ liệu, ghi UNKNOWN; không nói nguồn không dùng CPU chỉ vì ô CPU là 0.

### 8.2. Hai kế hoạch lớn giả lập độc lập với fixture nhỏ

Bảng này không phải phóng đại chính xác 16 dòng thành dữ liệu thật. Nó là bài tập riêng để đọc vị trí filter và tính metric. Cả A/B giữ cùng hợp đồng, cùng identity, S1, bộ cột và kết quả kỳ vọng; tính đúng của tập lớn chưa có runtime để xác minh.

| Điểm quan sát | A: lọc nghiệp vụ local | B: predicate hợp lệ ở remote | Cách đọc |
|---|---:|---:|---|
| Ước lượng dòng trả từ remote | 1200000 | 30000 | Estimate, chưa phải actual |
| Dòng trả từ remote trong bản ghi giả lập | 1500000 | 25000 | Actual được giả định cho bài tính |
| Dòng qua filter nghiệp vụ trước làm giàu | 25000 | 25000 | Cùng tập logic là điều kiện bắt buộc |
| Nhóm cuối COMPANY/CURRENCY | 4 | 4 | Không thay bằng chứng 25000 fact |
| Độ rộng logic mỗi dòng cho bài tính | 200 byte | 200 byte | Giữ cố định để không trộn hiệu ứng chọn cột |
| Payload logic tính bằng dòng × độ rộng | 300000000 byte | 5000000 byte | Không gọi đây là byte network đo thật |

Dòng qua ranh giới giảm `1500000/25000=60` lần, tương đương giảm khoảng 98.333333%. Payload logic giảm từ 300 MB xuống 5 MB nếu dùng MB thập phân, 1 MB=1000000 byte. Không đổi sang MiB mà giữ nguyên số 300/5.

Không kết luận scan giảm 60 lần: nguồn có thể vẫn scan nhiều dòng để trả 25000. Không kết luận CPU hoặc tiền dịch vụ giảm 98.333333%; chưa có metric hay mô hình giá. Dữ liệu giả lập cũng không chứng minh adapter cụ thể có kế hoạch B.

### 8.3. Năm lần quan sát giả lập

| Lần | A end-to-end, ms | B end-to-end, ms |
|---:|---:|---:|
| 1 | 1580 | 410 |
| 2 | 1620 | 390 |
| 3 | 1600 | 400 |
| 4 | 1570 | 420 |
| 5 | 1630 | 380 |

Median A=1600 ms, B=400 ms: thời gian B bằng một phần tư A, mức giảm là 75%. Không diễn đạt “nhanh hơn 60 lần” từ tỉ lệ dòng. Năm lần cũng không đủ suy p95/p99 hoặc tải sản xuất.

Trong hồ sơ bổ sung giả lập, median remote request A=1200 ms, B=250 ms. Đây là ranh giới đo khác end-to-end, không cộng thẳng vào median 1600/400. Không trừ hai median rồi gọi phần còn lại chính xác là network hoặc local CPU. Fetch, chờ, xử lý và hoạt động song song cần timeline/định nghĩa metric cụ thể để phân rã.

### 8.4. Không có entry remote hoặc không có actual

Nếu query dùng replica đã được phê duyệt, có thể không phát sinh cùng loại request từ xa. Phải báo đổi data access và mốc nguồn, không gắn kết quả đó cho hiệu quả predicate pushdown. Nếu không có entry do giới hạn quan sát, giao đúng đầu mối xác nhận; không mở rộng quyền hoặc đọc nguồn khác để tự lấp chỗ trống.

Nếu chỉ có explain B ước lượng 30000 nhưng không có actual, kết luận đúng là “kế hoạch ước lượng cho thấy hướng cần kiểm”. Nếu request đang Executing hoặc lỗi, không lấy số dòng tại thời điểm đó làm kích thước hoàn chỉnh. Có vài dòng hiển thị trên báo cáo sau lỗi cũng có thể là dữ liệu cũ.

## 9. Oracle cục bộ: kiểm tính đúng trước khi bàn hiệu năng

Chương trình JavaScript sau tự chứa, không đọc file, không network, không SDK SAP. Tiền chuyển sang cent bằng BigInt trong fixture; ký tự `n` là literal BigInt. Kết quả là kiểm tính toán học tập, không phải kiểm compiler HANA, optimizer, adapter, quyền hoặc runtime.

```javascript
const rows = [
 ["L01","0L","A100",2026,"011","2026-11-01","POSTED","D001","10","P1","USD",1000,600],
 ["L02","0L","A100",2026,"011","2026-11-05","POSTED","D001","20","P2","USD",200,150],
 ["L03","0L","A100",2026,"011","2026-11-10","POSTED","D002","10","P1","USD",-100,-60],
 ["L04","0L","A100",2026,"011","2026-11-15","POSTED","D003","10","P9","USD",0,0],
 ["L05","0L","A100",2026,"011","2026-11-20","POSTED","D004","10","P3","EUR",300,210],
 ["L06","0L","A100",2026,"011","2026-11-30","POSTED","D005","10","P2","USD",100,70],
 ["L07","0L","B200",2026,"011","2026-11-02","POSTED","D001","10","P1","USD",500,325],
 ["L08","0L","B200",2026,"011","2026-11-18","POSTED","D006","10","P2","USD",-50,-35],
 ["L09","0L","B200",2026,"011","2026-11-25","POSTED","D007","10","P3","EUR",100,70],
 ["L10","0L","B200",2026,"011","2026-11-30","POSTED","D008","10","P9","USD",50,40],
 ["L11","0L","C300",2026,"011","2026-11-12","POSTED","D009","10","P1","USD",700,490],
 ["L12","0L","A100",2026,"010","2026-10-31","POSTED","D010","10","P1","USD",800,560],
 ["L13","0L","A100",2026,"012","2026-12-01","POSTED","D011","10","P1","USD",900,630],
 ["L14","0L","A100",2026,"011","2026-11-22","DRAFT","D012","10","P2","USD",400,280],
 ["L15","0L","A100",2025,"011","2025-11-21","POSTED","D013","10","P1","USD",500,350],
 ["L16","2L","A100",2026,"011","2026-11-23","POSTED","D014","10","P2","USD",60,40]
].map(([id,ledger,company,fy,period,date,state,doc,item,product,currency,net,cost]) =>
 ({source:"SYN",client:"100",id,ledger,company,fy,period,date,state,
   doc,item,product,currency,net:BigInt(net)*100n,cost:BigInt(cost)*100n}));
const policy = {U_A:["A100"], U_AB:["A100","B200"]};
const key = r => JSON.stringify([r.source,r.client,r.ledger,r.company,r.fy,r.doc,r.item]);
const docKey = r => JSON.stringify([r.source,r.client,r.ledger,r.company,r.fy,r.doc]);
const assert = (ok,label) => {if(!ok) throw Error(label);};
const eq = (a,b,label) => assert(a===b,label);
const business = r => r.source==="SYN" && r.client==="100" && r.ledger==="0L"
 && r.fy===2026 && r.period==="011" && r.state==="POSTED"
 && r.date!==null && r.date>="2026-11-01" && r.date<"2026-12-01";
const choose = (data,persona) => {
 assert(Object.hasOwn(policy,persona),"UNKNOWN_PERSONA");
 return data.filter(r=>policy[persona].includes(r.company) && business(r));
};
const sum = (data,field) => data.reduce((s,r)=>s+(r[field]??0n),0n);
const controls = data => {
 const groups = new Map();
 for (const r of data) {
  const k=JSON.stringify([r.company,r.currency]);
  if(!groups.has(k)) groups.set(k,{company:r.company,currency:r.currency,
    count:0,docs:new Set(),knownNet:0,knownCost:0,net:0n,cost:0n});
  const g=groups.get(k); g.count++;g.docs.add(docKey(r));
  if(r.net!==null){g.knownNet++;g.net+=r.net;}
  if(r.cost!==null){g.knownCost++;g.cost+=r.cost;}
 }
 return [...groups.values()].map(g=>({...g,documentCount:g.docs.size,
  complete:g.knownNet===g.count&&g.knownCost===g.count,
  margin:g.net-g.cost}));
};
const currencyTotal = (data,currency,field) => sum(data.filter(r=>r.currency===currency),field);
const compare = (expected,observed) => {
 const mapUnique = data => {
  const m=new Map(),duplicates=[];
  for(const r of data){const k=key(r);if(m.has(k))duplicates.push(k);else m.set(k,r);}
  return {m,duplicates};
 };
 const e=mapUnique(expected),o=mapUnique(observed);
 const missing=[...e.m.keys()].filter(k=>!o.m.has(k));
 const unexpected=[...o.m.keys()].filter(k=>!e.m.has(k));
 const deltaByCurrency={},changed=[],incomplete=[];
 if(e.duplicates.length||o.duplicates.length)
  return {pass:false,duplicates:[...e.duplicates,...o.duplicates],missing,unexpected,
          comparable:false,deltaByCurrency};
 for(const [k,x] of e.m){
  const y=o.m.get(k);if(!y)continue;
  const attrs=["currency","period","date","state","product"];
  if(attrs.some(f=>x[f]!==y[f])){changed.push(k);continue;}
  if(x.net===null||x.cost===null||y.net===null||y.cost===null){incomplete.push(k);continue;}
  const d=y.net-x.net,c=y.cost-x.cost;
  const g=deltaByCurrency[x.currency]??={netSigned:0n,netAbs:0n,costSigned:0n,costAbs:0n};
  g.netSigned+=d;g.netAbs+=d<0n?-d:d;
  g.costSigned+=c;g.costAbs+=c<0n?-c:c;
  if(d!==0n||c!==0n)changed.push(k);
 }
 return {pass:!missing.length&&!unexpected.length&&!changed.length&&!incomplete.length,
         missing,unexpected,changed,incomplete,comparable:true,deltaByCurrency};
};
const A=choose(rows,"U_A"),AB=choose(rows,"U_AB");
eq(rows.length,16,"SOURCE_ROWS");eq(A.length,6,"A_ROWS");eq(AB.length,10,"AB_ROWS");
eq(new Set(A.map(docKey)).size,5,"A_DOCS");
eq(new Set(AB.map(docKey)).size,9,"AB_DOCS");
eq(currencyTotal(A,"USD","net"),120000n,"A_USD_NET");
eq(currencyTotal(A,"USD","cost"),76000n,"A_USD_COST");
eq(currencyTotal(AB,"USD","net"),170000n,"AB_USD_NET");
eq(currencyTotal(AB,"USD","cost"),109000n,"AB_USD_COST");
eq(currencyTotal(AB,"EUR","net"),40000n,"AB_EUR_NET");
eq(currencyTotal(AB,"EUR","cost"),28000n,"AB_EUR_COST");
eq(controls(AB).length,4,"FOUR_GROUPS");
const remoteA=rows.filter(r=>policy.U_AB.includes(r.company));
const finalA=remoteA.filter(business),remoteB=choose(rows,"U_AB");
eq(remoteA.length,15,"A_FETCH_MODEL");eq(remoteB.length,10,"B_FETCH_MODEL");
assert(compare(finalA,remoteB).pass,"LOGICAL_EQUIVALENCE_ONLY");
const missingZero=AB.filter(r=>r.id!=="L04");
eq(currencyTotal(missingZero,"USD","net"),170000n,"ZERO_NET_UNCHANGED");
assert(!compare(AB,missingZero).pass,"DETECT_MISSING_ZERO");
const offset=AB.map(r=>({...r,net:r.id==="L02"?r.net+2500n:r.id==="L06"?r.net-2500n:r.net}));
const offsetCheck=compare(AB,offset);
eq(offsetCheck.deltaByCurrency.USD.netSigned,0n,"OFFSET_SIGNED");
eq(offsetCheck.deltaByCurrency.USD.netAbs,5000n,"OFFSET_ABS");
assert(!offsetCheck.pass,"OFFSET_FAIL");
const cross=AB.map(r=>({...r,net:r.id==="L02"?r.net+1000n:r.id==="L05"?r.net-1000n:r.net}));
const crossCheck=compare(AB,cross);
eq(crossCheck.deltaByCurrency.USD.netSigned,1000n,"USD_DELTA");
eq(crossCheck.deltaByCurrency.EUR.netSigned,-1000n,"EUR_DELTA");
assert(!crossCheck.pass,"NO_CROSS_CURRENCY_OFFSET");
assert(!compare(AB,[...AB,{...AB[0]}]).pass,"DUPLICATE_FAIL");
assert(!compare(AB,[...AB,{...rows[10]}]).pass,"EXTRA_COMPANY_FAIL");
const nullNet=AB.map(r=>({...r,net:r.id==="L02"?null:r.net}));
assert(!compare(AB,nullNet).pass,"NULL_FAIL");
eq(currencyTotal(nullNet,"USD","net"),150000n,"KNOWN_NOT_APPROVED");
const langWhere=AB.filter(r=>r.product!=="P9");
eq(langWhere.length,8,"LANG_WHERE_ROWS");
eq(currencyTotal(langWhere,"USD","net"),165000n,"LANG_WHERE_NET");
eq(currencyTotal(langWhere,"USD","cost"),105000n,"LANG_WHERE_COST");
assert(!compare(AB,langWhere).pass,"LANG_WHERE_NOT_EQUIVALENT");
const texts=["P1","P2","P3"].flatMap(product=>["vi","en"].map(lang=>({product,lang})));
const joinTexts=(facts,viOnly)=>facts.flatMap(r=>{
 const matches=texts.filter(t=>t.product===r.product&&(!viOnly||t.lang==="vi"));
 return (matches.length?matches:[null]).map(t=>({...r,lang:t?.lang??null}));
});
const goodJoin=joinTexts(AB,true),fanout=joinTexts(AB,false);
eq(goodJoin.length,10,"GOOD_LEFT_JOIN");assert(compare(AB,goodJoin).pass,"GOOD_JOIN_KEYS");
eq(fanout.length,18,"FANOUT_ROWS");
eq(currencyTotal(fanout,"USD","net"),335000n,"FANOUT_USD_NET");
eq(currencyTotal(fanout,"USD","cost"),214000n,"FANOUT_USD_COST");
eq(currencyTotal(fanout,"EUR","net"),80000n,"FANOUT_EUR_NET");
const groupThreshold=controls(AB).filter(g=>g.net>=60000n);
eq(groupThreshold.length,1,"HAVING_GROUP_COUNT");eq(groupThreshold[0].net,120000n,"HAVING_AMOUNT");
const lineThreshold=AB.filter(r=>r.net>=60000n);
eq(lineThreshold.length,1,"WHERE_LINE_COUNT");eq(sum(lineThreshold,"net"),100000n,"WHERE_AMOUNT");
const p1=AB.filter(r=>r.currency==="USD"&&r.product==="P1");
eq(sum(p1,"net"),140000n,"P1_NET");
const correctShare=Number(sum(p1,"net"))/Number(currencyTotal(AB,"USD","net"));
assert(Math.abs(correctShare-14/17)<1e-12,"P1_SHARE");
eq(Number(sum(p1,"net"))/Number(sum(p1,"net")),1,"NARROW_DENOMINATOR");
const median=xs=>[...xs].sort((a,b)=>a-b)[Math.floor(xs.length/2)];
eq(median([1580,1620,1600,1570,1630]),1600,"MEDIAN_A");
eq(median([410,390,400,420,380]),400,"MEDIAN_B");
eq(1500000/25000,60,"ROW_RATIO");eq(1-400/1600,0.75,"TIME_REDUCTION");
console.log("PD-06: fixture, equivalence, semantic traps and metric arithmetic PASS; SAP runtime NOT_EXECUTED");
```

Bộ so không lọc observed theo danh sách công ty/khóa expected trước khi tìm ngoại lệ; làm vậy sẽ giấu dòng thừa. Nó cũng không tạo một delta tiền hợp lệ cho khóa trùng hoặc hai currency khác nhau. Những delta trong output dùng cent và phải luôn được đọc cùng currency.

`controls` tính phần tiền đã biết để điều tra, nhưng có `complete` riêng. Không lấy `net` của một nhóm `complete=false` để công bố tổng đầy đủ. Trong triển khai cần kiểm thêm trường khóa bắt buộc trước so; fixture gốc đã công bố đầy đủ và oracle không thay thế bộ validation schema của nguồn.

## 10. Sản phẩm mẫu: hồ sơ kiểm chứng PD-06 đã điền

### 10.1. Bộ hiện vật bàn giao

| Hiện vật | Nội dung tối thiểu | Trạng thái của bài |
|---|---|---|
| Hợp đồng PD-06/V1 | Scope, grain, khóa, S1, persona và công thức | Đã ghi trên dữ liệu tổng hợp |
| Expected chi tiết | L01–L10 cho U_AB, giá trị từng khóa | Tính từ fixture |
| Expected nhóm | Bốn nhóm COMPANY/CURRENCY và ratio từ tổng | Tính từ fixture |
| Predicate map | Yêu cầu, outbound và residual A/B | Bản ghi giả lập |
| Plan/metric | Estimated/actual, row/size/time và đơn vị | Bản ghi giả lập độc lập |
| Runtime evidence | Metadata, identity, request và output thực | Chưa thực hiện |
| Quyết định | Đề nghị thẩm định B có điều kiện | Không phải nghiệm thu tenant |

Ba quyết định thiết kế:

1. **Đẩy điều kiện chỉ phụ thuộc fact, giữ ngữ nghĩa làm giàu.** Ledger, năm/kỳ, trạng thái và ngày có thể được xét như ứng viên filter sớm trong hợp đồng này. LANG vẫn tuân thủ left join giữ P9; không đổi ON thành WHERE để giảm dòng.
2. **Giữ đường bằng chứng chi tiết bên cạnh báo cáo nhóm.** Query báo cáo chỉ trả bốn nhóm, nên số nhóm không chứng minh đủ mười fact. Đường đối chiếu chi tiết phải được phê duyệt cùng scope, không thay bằng việc dùng một tài khoản rộng hơn.
3. **Tách cửa correctness khỏi cửa vị trí và hiệu năng.** Oracle cho thấy tương đương logic A/B trên fixture. Nó không chứng minh SAP đã tạo B; cần lời gọi/metric thực riêng. Bảng thời gian giả lập chỉ dùng để luyện cách tính và giới hạn kết luận.

### 10.2. Biên bản kết luận mẫu

```text
CASE: PD-06/V1
INPUT: SYN/100/0L, FY2026/011, POSTED, S1.
PERSONA: U_AB, source identity RT_AB1 theo hồ sơ mô phỏng đã duyệt.
EXPECTED_DETAIL: L01-L10, 10 dòng/9 chứng từ, mỗi khóa một lần.
EXPECTED_USD: NET/COST/MARGIN 1700/1090/610.
EXPECTED_EUR: NET/COST/MARGIN 400/280/120.
LOGIC: A/B tương đương trên fixture; P9 và dòng 0 giữ nguyên.
PLACEMENT: bản ghi A/B là giả lập, chưa có outbound runtime thực.
PERFORMANCE: median 1600/400 ms là dữ liệu học tập, không phải phép đo SAP.
DECISION: đưa B vào danh sách cần kiểm trong sandbox được phép;
          chưa ghi runtime PASS hoặc cam kết tải/độ trễ.
OPEN: metadata/version, data access, identity, đầy đủ request/binding,
      actual row/size và đối chiếu output thực còn chờ xác nhận.
```

Ngoại lệ cần đứng cạnh kết luận: nếu thiếu text P9, hợp đồng fact có thể vẫn đúng nhưng yêu cầu “mọi dòng có mô tả” chưa đạt. Nếu chỉ có output nhóm, giữ kết luận mức nhóm, không ghi đã so khóa chi tiết. Nếu phát hiện dòng ngoài quyền, dừng đọc thêm, không phân phối và chuyển bằng chứng tối thiểu tới chủ trách nhiệm.

### 10.3. Cổng nghiệm thu đầu-cuối của hồ sơ mẫu

Các điều kiện sau là tiêu chí kiểm cho hồ sơ PD-06, không phải biên bản đã thực thi trên SAP. Mỗi ca sai bắt đầu lại từ S1; không cộng dồn lỗi hoặc đổi persona giữa hai vế A/B.

| Given — điều kiện ban đầu | When — thao tác kiểm chứng | Then — điều kiện đạt hoặc lý do chặn |
|---|---|---|
| S1, U_AB, ledger 0L, năm 2026/kỳ 011, POSTED và khoảng ngày tháng 11 như manifest | Đối chiếu toàn bộ output chi tiết A/B với bộ số chuẩn, rồi nhóm theo currency | Đủ L01–L10, không trùng/thừa/thiếu; 10 dòng/9 chứng từ; USD NET/COST/MARGIN = 1700/1090/610, EUR = 400/280/120. Các nhóm phải khớp mục 4.2; tổng đúng nhưng sai khóa vẫn bị chặn. |
| Hợp đồng left join giữ mọi fact, P9 chưa có text | Đặt LANG=vi ở WHERE sau join thay vì tại nhánh text/ON | Bác phương án vì chỉ còn 8 dòng, mất L04/L10 và USD còn 1650/1050. Cách giữ 10 dòng với text NULL là đúng hợp đồng; ghi thiếu text như ngoại lệ riêng. |
| Chỉ tiêu P1/USD dùng mẫu số toàn USD của cùng U_AB/S1 | Kiểm cả tử số và phạm vi mẫu số trước/sau chuyển PRODUCT=P1 | Tử số 1400 và mẫu số 1700 cho 14/17, khoảng 82.352941%; kết quả 100% do mẫu số bị lọc sớm không đạt dù NET P1 còn đúng. |
| Bộ quan sát lớn giả lập có A fetched 1500000, B fetched 25000, output fact cùng 25000; median end-to-end 1600/400 ms | Tính riêng mức giảm dòng, thời gian và kiểm loại bằng chứng cho placement | Tính được 60 lần/98.333333% giảm dòng và 75% giảm median. Chỉ ghi kết quả học tập; thiếu outbound/binding và actual của đúng lượt SAP thì cửa runtime vẫn chưa xác minh, không nâng thành PASS vận hành. |

### 10.4. Điều kiện thử lại

Chỉ thử lại sau khi có phê duyệt cho đúng sandbox, query và mức tài nguyên. Giữ nguyên ngữ cảnh, xác nhận không còn lượt cũ chưa rõ trạng thái, và dùng RUN_ID mới. Không tự tạo hàng loạt lần chạy, thay đổi adapter, bật trace, tăng timeout hoặc cấp quyền để biến hồ sơ thành đạt.

Sau thay đổi model, connector, cấu hình data access, object nguồn, trường ngày, tham số hoặc quyền, phải xem lại khả năng áp dụng của kết luận cũ. Một lần B tốt không đảm bảo một query mới thêm dimension hoặc phép tính vẫn có cùng pushdown.

## 11. Ma trận kiểm tra tối thiểu

Mỗi ca bắt đầu từ fixture gốc trừ khi ghi rõ. Không cộng dồn thay đổi của các ca, không lấy số của persona này làm chuẩn cho persona khác.

| Mã | Ca độc lập | Kỳ vọng và cách bác bỏ |
|---|---|---|
| P01 | U_AB/S1 đúng | 10 dòng/9 chứng từ, bốn nhóm, USD 1700/1090 và EUR 400/280 |
| P02 | U_A/S1 đúng | 6 dòng/5 chứng từ, USD 1200/760 và EUR 300/210 |
| P03 | A/B cùng scope, khác placement giả lập | Cùng L01–L10 từng giá trị; logic tương đương, runtime chưa xác minh |
| P04 | Mất riêng L04=0 | Thiếu khóa, còn 9 dòng/8 chứng từ U_AB dù tổng không đổi |
| P05 | L02 +25 USD, L06 -25 USD | Signed NET delta USD=0, abs=50; không đạt chi tiết |
| P06 | L02 +10 USD, L05 -10 EUR | Hai delta riêng, không bù chéo tiền |
| P07 | Thêm bản sao L01 | Khóa trùng làm thất bại trước delta dòng |
| P08 | Có L11/C300 ngoài U_AB | Fail phạm vi dù tổng nhìn hợp lý; không lọc bỏ observed trước so |
| P09 | L02 NET=NULL | Tổng phần USD biết 1500, KNOWN_NET thiếu một; chưa công bố |
| P10 | LANG vi đặt tại WHERE sau left join | Mất L04/L10; USD 1650/1050, không tương đương |
| P11 | Bỏ điều kiện LANG | 18 dòng; USD 3350/2140, EUR 800/560; fan-out |
| P12 | HAVING nhóm NET>=600 đổi thành lọc dòng | 1200 của A100/USD khác 1000 của L01; bác phép chuyển |
| P13 | P1 hiển thị với mẫu số toàn USD | NET 1400 và share 14/17; lọc sớm mẫu số thành 100% là sai |
| P14 | Chỉ có estimate 30000 | Chưa ghi fetched actual hoặc mức giảm thực |
| P15 | Remote trả bốn nhóm do aggregation | So đúng grain nhóm; chưa suy số scan hay so mười khóa |
| P16 | Không entry remote hoặc query dùng replica | Chưa kết luận pushdown; kiểm đường và mốc dữ liệu |
| P17 | Request lỗi/đang chạy hoặc preview bị cắt | Không coi row count là output đầy đủ |
| P18 | Số giả lập lớn A/B | 60 lần dòng, 98.333333% giảm dòng; median 1600/400, giảm 75% thời gian |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Hướng xử lý có thể kiểm lại |
|---|---|---|
| Có filter tháng trên visual nên ghi đã pushdown | UI chỉ chứng minh lựa chọn; tập rộng có thể đã được tải | Tương quan RUN_ID, outbound/binding, plan và output |
| Tìm WHERE ở SQL ngoài rồi bỏ qua remote block | Điều kiện có thể vẫn local hoặc thuộc request khác | Ánh xạ từng predicate vào ranh giới và giá trị hiệu lực |
| Không thấy nguyên chuỗi literal nên kết luận không lọc | Request có thể dùng alias hoặc bind parameter | Kiểm biểu thức cùng binding, đúng source type |
| Chọn request nhanh nhất trong nhiều request con | Bỏ sót một phần công việc của cùng visual | Ghi đủ phạm vi lượt và đối chiếu tất cả request liên quan |
| Đổi ON sang WHERE để ít dòng hơn | P9 mất do NULL, hợp đồng giữ fact bị đổi | Giữ left join và điều kiện text đúng vị trí, so tập khóa |
| Đẩy filter measure xuống dòng | Thay câu hỏi theo nhóm bằng câu hỏi giao dịch | Viết grain và kỳ vọng trước chuyển filter |
| So NET P1 nhưng bỏ mẫu số tỷ trọng | NET không đổi, share sai từ 14/17 thành 1 | Kiểm cả tử/mẫu và ngữ cảnh chỉ tiêu |
| Dùng DISTINCT hoặc LIMIT làm bằng chứng tối ưu | Khử hoặc cắt dữ liệu có thể làm kết quả thiếu | Giải quyết đúng grain, giữ đủ khóa, phân biệt mẫu và toàn tập |
| Gọi fetched rows là source scanned rows | Hai ranh giới khác nhau | Ghi metric đúng định nghĩa; source scan còn UNKNOWN nếu thiếu |
| Metric 0 bị diễn giải không tốn CPU | Nguồn có thể không cung cấp metric | Ghi khả dụng/đơn vị và giới hạn, không nội suy từ số 0 |
| Dùng thời gian replica để so với federation | Đường đọc và độ mới đổi | Tách thí nghiệm kiến trúc, căn chỉnh snapshot và quyền |
| Chạy View Analyzer với simulation mà không dự trù | Một công cụ phân tích có thể thực thi công việc và dùng tài nguyên | Chỉ dùng bằng chứng được phép; hỏi đúng chủ vận hành khi thiếu |
| Tổng khớp rồi bỏ đối chiếu khóa | Mất dòng 0, bù trừ hoặc quyền sai có thể lọt | So thiếu/thừa/trùng, giá trị và đơn vị trước kết luận |
| Tăng quyền, tắt bảo vệ hoặc đọc thêm nguồn để đủ bằng chứng | Thay ranh giới đã duyệt, tăng rủi ro lộ dữ liệu | Giữ BLOCKED ở đúng cửa, chuyển đầu mối với bằng chứng tối thiểu |

## Bài thực hành

### Bài 1. Tính đường cơ sở và hai phạm vi

Từ bảng S1, lập tập LINE_ID, số dòng/chứng từ, NET/COST theo currency cho U_A/U_AB. Giải thích tại sao DOC=D001 không phải định danh chứng từ toàn cục, và tại sao EUR không được cộng vào USD.

### Bài 2. Chọn kết luận đủ căn cứ

Một hồ sơ có SQL thiết kế, explain ước lượng remote trả 30000 dòng, không có actual hoặc outbound của đúng lượt. Báo cáo hiện đủ bốn nhóm. Hãy viết hai câu được phép kết luận và hai câu chưa có bằng chứng.

### Bài 3. Điều kiện text và độ phủ

So sánh ba cách: text vi tại nhánh text/ON; LANG vi ở WHERE sau left join; không lọc LANG. Tính số dòng và bộ tiền USD của từng cách cho U_AB. Cách nào giữ hợp đồng? Có được gọi cách ít dòng nhất là nhanh hơn tương đương không?

### Bài 4. Hai lỗi tổng vẫn đẹp

Ca A bỏ L04. Ca B tăng L02 thêm 25 USD và giảm L06 đi 25 USD. Nêu phép kiểm bắt từng ca, tính số dòng/chứng từ hoặc signed/abs delta cần thiết. Trong ca C, tăng L02 thêm 10 USD và giảm L05 đi 10 EUR, có được gọi signed delta chung bằng 0 không?

### Bài 5. Filter dòng, nhóm và mẫu số

Tính kết quả của nhóm NET>=600 so với dòng NET>=600. Với P1/USD của U_AB, tính NET và tỷ trọng trên toàn USD. Giải thích vì sao đẩy PRODUCT=P1 vào trước tính mẫu số không giữ đúng tỷ trọng.

### Bài 6. Đọc đúng metric và viết kết luận

Dùng bảng lớn giả lập: tính tỉ lệ dòng và median end-to-end. Một bạn kết luận “source scan giảm 60 lần, CPU giảm 98.33%, SLA nhanh 4 lần, remote 0 nghĩa là không tốn tài nguyên”. Sửa từng phần chưa có căn cứ và viết kết luận giới hạn đúng cho bài.

### Bài 7. Hồ sơ chặn nghiệm thu

Một lần so dùng U_AB/S1 federated; lần sau dùng U_A và replica cũ, chạy nhanh hơn. Remote monitor không có entry mới. Hãy lập danh sách cổng thất bại, việc có thể tiếp tục làm trên hồ sơ và điều không được tự làm để hoàn tất kiểm chứng.

### Gợi ý tự đối chiếu bài thực hành

<details>
<summary>Mở lời giải và lập luận Bài 1–7</summary>

**Bài 1.** U_A=L01–L06, sáu dòng/năm chứng từ; USD 1200/760 và EUR 300/210. U_AB=L01–L10, mười dòng/chín chứng từ; USD 1700/1090, EUR 400/280. D001 ở A100 khác D001 ở B200, còn D001 của A100 có hai item. Khóa chứng từ phải giữ source/client/ledger/company/fiscal year cùng document. Không có quy tắc đổi tiền trong hợp đồng, nên không tạo một tổng 1700+400 mang tên doanh thu.

**Bài 2.** Có thể nói: “Ý định logic có bộ lọc của lát nghiệp vụ; explain gợi ý một phương án remote cần kiểm.” Và: “Bốn nhóm đầu ra cần được so với bộ số kỳ vọng ở đúng ngữ cảnh.” Chưa thể nói fetched actual=30000, bộ lọc đã thực thi remote trong lượt báo cáo, hoặc nguồn đã giảm scan/CPU. Bốn nhóm cũng không chứng minh đủ mười khóa.

**Bài 3.** Left join đúng giữ 10 dòng, USD 1700/1090. WHERE LANG vi làm mất L04/L10, còn 8 dòng và USD 1650/1050. Không lọc LANG tạo 18 dòng, USD 3350/2140. Chỉ cách đầu giữ fact của hợp đồng; chưa có phép đo runtime để so nhanh/chậm, và một kết quả khác tập khóa không phải tối ưu tương đương.

**Bài 4.** Ca A còn 9 dòng/8 chứng từ, tiền không đổi; phép so tập khóa tìm thiếu L04. Ca B signed NET delta USD bằng 0, abs delta 50 USD, hai khóa sai; tập khóa vẫn đủ. Ca C giữ riêng USD +10 và EUR -10, abs mỗi currency 10; không có signed delta chung hợp lệ. Không lọc observed về expected trước khi kiểm thừa hoặc ghép sai currency để trừ tiền.

**Bài 5.** Sau GROUP BY COMPANY/CURRENCY, chỉ A100/USD với 1200 đạt ngưỡng 600. Lọc dòng NET>=600 chỉ giữ L01=1000. P1/USD gồm L01/L03/L07, NET 1400; tỷ trọng 1400/1700=14/17≈82.352941%. Nếu mẫu số bị thu hẹp còn P1, tỷ trọng 100% đã trả lời câu hỏi khác dù NET P1 không đổi.

**Bài 6.** Dòng qua ranh giới giảm 60 lần/98.333333%; median end-to-end 1600→400 ms, giảm 75%. Đây là số giả lập. Không suy scan, CPU, phí hoặc SLA từ nó; metric 0 có thể là chưa được cung cấp. Câu sửa: “Trong hồ sơ học tập, phương án B giảm lượng dòng trả remote và median như trên, với điều kiện giữ đúng kết quả/quyền. Cần runtime đúng lượt, đầy đủ metric và đối chiếu output của hệ thật trước khi kết luận vận hành.”

**Bài 7.** Thất bại ở persona/phạm vi, snapshot, data access và tương quan request; chưa có phép so hiệu năng hợp lệ. Có thể rà manifest, tính lại expected cho từng ngữ cảnh, ghi yêu cầu bằng chứng và người phụ trách. Không tăng quyền, đổi tài khoản nguồn, tự bật trace hoặc chạy thử tải. Không có entry mới chỉ là điều cần giải thích, không phải bằng chứng tự đủ về pushdown.

</details>

## Câu hỏi tự kiểm tra

1. Outbound có predicate ngày chứng minh điều gì, và chưa chứng minh điều gì về source scan?
2. Vì sao remote trả bốn dòng không đồng nghĩa nguồn chỉ đọc bốn chứng từ?
3. Một residual filter local có nhất thiết chứng minh không có pushdown không?
4. Vì sao giới hạn preview và việc query chưa hoàn tất cần được ghi trong hồ sơ?
5. Nếu cùng NET nhưng share khác, cần kiểm phần ngữ nghĩa nào trước khi so thời gian?
6. Khi thiếu metric hoặc không có quyền xem, trạng thái kết luận phù hợp là gì?
7. Đổi adapter, phiên bản model hoặc data access có ảnh hưởng khả năng tái sử dụng kết luận cũ không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Chứng minh request đó mang điều kiện tương ứng sau khi xác nhận binding và đúng lượt. Chưa chứng minh optimizer nguồn dùng index hoặc scan ít dòng; cần bằng chứng nguồn đúng phạm vi.
2. Có thể aggregation ở remote đã gộp nhiều fact; grain của output khác grain chứng từ. Chỉ đọc bốn nhóm thì kết luận mức nhóm, không bịa đã đối chiếu chi tiết.
3. Không. Một phần điều kiện có thể đã remote, phần khác còn local hoặc được kiểm lại. Cần predicate map và bằng chứng đúng adapter/lượt.
4. Số dòng có thể chỉ là phần được fetch hoặc hiển thị, chưa đại diện toàn tập. Không lấy mẫu/công việc lỗi hoặc còn chạy làm kết quả đã nghiệm thu.
5. Kiểm tập chọn của mẫu số, nơi tính tử/mẫu và việc filter có đổi câu hỏi không. Một NET đúng không xác nhận tỷ lệ đúng.
6. UNKNOWN/chưa xác minh ở đúng cửa, ghi rõ thiếu gì và chủ xác nhận. Không biến thiếu bằng chứng thành 0, PASS hoặc tự mở quyền.
7. Có. Những thay đổi đó có thể đổi kế hoạch, đường đọc, tính năng và thời điểm dữ liệu; phải kiểm lại điều kiện áp dụng, không mang một kết luận cũ sang mọi query.

</details>

## Checklist nghiệm thu hồ sơ kiểm filter remote

- [ ] Đúng đối tượng, runtime/version, connection/adapter và data access của lượt cần kiểm.
- [ ] Persona, danh tính nguồn, snapshot và hợp đồng thời gian giống nhau trước–sau.
- [ ] Từng predicate có vị trí dự kiến, outbound/binding và residual được ghi riêng.
- [ ] Không dùng filter báo cáo thay chính sách truy cập hoặc thay đổi quyền để làm số khớp.
- [ ] U_A giữ L01–L06, 6 dòng/5 chứng từ; U_AB giữ L01–L10, 10 dòng/9 chứng từ; NET/COST/MARGIN và bốn nhóm khớp mục 4.2 theo từng currency, không có khóa trùng/thừa/thiếu.
- [ ] Đã thử mất dòng 0, bù trừ, trùng, thiếu tiền, thừa phạm vi và currency khác.
- [ ] Left join/text giữ L04/L10 dù text NULL; HAVING nhóm A100/USD giữ 1200 thay vì lọc dòng còn 1000; tỷ trọng P1/USD giữ 14/17 thay vì 100%.
- [ ] Estimate khác actual; fetched khác scanned; row count khác group count.
- [ ] Statement đầy đủ và trạng thái hoàn tất được tương quan đúng lượt; mẫu giới hạn không bị coi là toàn tập.
- [ ] Metric có định nghĩa/đơn vị; dữ liệu không sẵn có giữ UNKNOWN thay vì nội suy từ 0.
- [ ] Thời gian end-to-end, remote request và source processing không bị cộng/trừ tùy ý.
- [ ] Dữ liệu giả lập, kết quả oracle và runtime được tách rõ; chỉ đóng cửa runtime khi đủ bằng chứng của đúng lượt được phép, còn bài này giữ NOT_EXECUTED/chưa xác minh.

## 12. Tổng kết

Kiểm filter pushdown là nối đúng ba chuỗi bằng chứng: điều kiện logic, vị trí thực thi và tập dữ liệu có ý nghĩa nghiệp vụ. Đừng bắt đầu bằng kết luận “đẩy càng nhiều càng tốt”. Bắt đầu bằng phạm vi không được đổi, tìm điều kiện có thể chuyển tương đương, rồi đọc đúng request và metric của cùng lượt.

Trong PD-06, A/B có thể giữ cùng 10 dòng/9 chứng từ U_AB với USD 1700/1090 và EUR 400/280. Những cách giảm dòng bằng WHERE trên text, lọc measure sai cấp hay thu hẹp mẫu số đều không tương đương. Oracle chỉ xác nhận phần tính toán của fixture; hồ sơ vẫn chờ bằng chứng runtime được phép trước khi nói một hệ thống SAP đã pushdown đúng và chạy tốt hơn.

## Tài liệu tham khảo

Các nguồn sau là SAP chính thức. Tình huống PD-06, fixture, thời gian, ma trận kiểm và tiêu chí nghiệm thu do bài học tự xây dựng, không phải cấu hình mặc định hoặc chứng nhận của SAP. SAP Learning/SAP-docs được đọc trực tiếp; các trang Help không trả đầy đủ văn bản được đối chiếu qua chỉ mục chính thức. Khi áp dụng phải tra đúng source/adapter/feature và release.

1. [SAP Learning — Optimizing Data Federation Performance](https://learning.sap.com/courses/mastering-sap-data-architecture/optimizing-data-federation-performance_c39f5e82-f690-4edf-9110-6e4d0dba2e64): chọn cột, filter/aggregation tại nguồn và yếu tố độ trễ, không phải cam kết hiệu năng.
2. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): bản chất remote table và phân biệt federation/replication.
3. [SAP-docs — Monitoring Remote Queries](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md): phạm vi monitor, outgoing statement, trạng thái và các trường runtime của đúng lượt.
4. [SAP Help — M_REMOTE_STATEMENTS System View, HANA Cloud QRC3/2026](https://help.sap.com/docs/hana-cloud-database/sap-hana-cloud-sap-hana-database-data-access-guide/20b9a2217519101483f6949244f55513.html?locale=en-US&version=2026_3_QRC): định nghĩa fetched rows/size, remote duration, đơn vị metric và giới hạn khả dụng.
5. [SAP Help — Getting Started with View Analyzer](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/e0aeddba00b14be29b5e49b47001d43b.html): phân biệt phân tích, explain và các chế độ simulation có thể thực thi công việc.
6. [SAP Help — Authorization and Permissions, View Analyzer](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/e5f9e8172d0340528c6bd1696d321e40.html): quyền theo nhiệm vụ và giới hạn quan sát; bài không thực hiện cấp quyền.
7. [SAP-docs — Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md): mối liên hệ giữa remote retrieval/filter và lượng trung gian, không suy từ đó mọi filter đều chuyển được.
8. [SAP Learning — Filtering Data](https://learning.sap.com/courses/developing-data-models-with-sap-hana-cloud/filtering-data_ba03aade-f9a2-46aa-a52a-5026b87bf7bb): ngữ nghĩa filter theo node của HANA calculation view.
9. [SAP Help — SELECT Statement, HANA Cloud SQL Reference](https://help.sap.com/docs/HANA_CLOUD_DATABASE/c1d3f60099654ecfb3fe36ac93c121bb/20fcf24075191014a89e9dc7b8408b26.html): cú pháp chọn, ghép và tổng hợp; không dùng tài liệu Data Lake Relational Engine thay cho HANA Database.
10. [SAP-docs — Remote Tables in Data Access Remote Only vs Remote and Replication](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/remote-tables-in-data-access-remote-only-vs-data-access-remote-and-replication-9b9db14.md): phân biệt khả năng theo cấu hình data access và đường kiểm tương ứng.
