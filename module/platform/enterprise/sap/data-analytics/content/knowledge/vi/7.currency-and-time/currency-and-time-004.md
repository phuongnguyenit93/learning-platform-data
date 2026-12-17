# Ngăn cộng chung số tiền có đơn vị tiền tệ khác nhau

> **Trọng tâm bài học:** ngăn một KPI tiền gộp các số tiền chưa có cùng đơn vị bằng hai đường rõ ràng: tách tổng theo tiền nguồn hoặc quy đổi theo hợp đồng rồi tổng hợp. **Nguyên tắc cốt lõi:** mọi kết quả phải giữ đúng cặp amount–currency, tập khóa và tính đầy đủ trong phạm vi quyền; đổi nhãn thành USD không phải quy đổi và tổng đúng chưa chứng minh đủ dòng.

## Mục tiêu học tập

1. Phân biệt định dạng tiền, gắn metadata, tách nhóm tiền nguồn và quy đổi thực sự.
2. Thiết kế hợp đồng measure có vai trò tiền, cấp hạt, phạm vi, chính sách tỷ giá và quy tắc làm tròn.
3. Tính và đối chiếu tổng theo từng tiền nguồn với tổng USD có thể truy về từng chứng từ.
4. Phát hiện dòng thiếu currency/rate, dòng bị mất hoặc nhân bản và lỗi cộng nhiều biểu diễn của một giao dịch.
5. Viết tiêu chí nghiệm thu cho KPI, chi tiết và export khi đổi bộ lọc, đổi chính sách hoặc đổi phạm vi quyền.

Một ô KPI có thể hiện `92.000` rất đẹp nhưng không đo được bất cứ điều gì. Nếu con số đó được tạo từ `800 EUR + 1.200 USD + 90.000 JPY`, lỗi không nằm ở định dạng: ba số hạng chưa có chung đơn vị. Gắn chữ USD sau kết quả không biến phép cộng ấy thành doanh thu bằng USD.

Bài học xây dựng hai đường xử lý có thể nghiệm thu: giữ nguyên tiền nguồn và tách tổng theo mã tiền; hoặc quy đổi hợp lệ về một đồng tiền đích rồi tổng hợp. Trọng tâm là bảo toàn cặp **số tiền–mã tiền**, ngữ nghĩa của measure, tập chứng từ và bằng chứng quy đổi xuyên suốt CDS, lớp mô hình dữ liệu và báo cáo. Các tên trường, mã chứng từ, tỷ giá và ngày trong ví dụ là dữ liệu học tập tự thiết kế, không phải tên view chuẩn hay tỷ giá thị trường.

## 1. Điều kiện để một phép cộng tiền có nghĩa

### 1.1. Số tiền không phải một con số đứng riêng

Một giá trị tiền cần ít nhất cặp thông tin:

```text
Amount = 1000.00
Currency = EUR
```

Trong báo cáo thực tế còn phải biết measure là gì: phát sinh doanh thu thuần hay số dư phải thu, tiền chứng từ hay tiền công ty, dữ liệu gốc hay số đã quy đổi. `1000 USD` của doanh thu không được cộng với `1000 USD` của số dư phải thu chỉ vì cùng mã tiền. Tương tự, tiền chứng từ và tiền công ty là hai cách biểu diễn của cùng giao dịch, không phải hai phần doanh thu độc lập.

Một điều kiện cộng an toàn gồm:

- Cùng định nghĩa nghiệp vụ và quy tắc dấu.
- Cùng vai trò số tiền hoặc cùng chính sách đo lường đã chốt.
- Cùng đơn vị tiền tệ tại điểm cộng.
- Cùng phạm vi thời gian, snapshot và bộ lọc được công bố.
- Cùng cấp hạt, không lặp chứng từ do join hoặc do nạp hai phiên bản biểu diễn.
- Cùng phạm vi được phép đọc; không dùng quyền rộng hơn để làm tổng khớp.

Các điều kiện này là đồng thời. Chỉ thỏa mãn “cùng mã tiền” chưa đủ.

### 1.2. Những thao tác dễ bị đánh đồng

| Thao tác | Thay đổi thực sự | Có tạo được tổng đa tiền hợp lệ không? |
| --- | --- | --- |
| Định dạng `1000` thành `1.000,00 EUR` | Cách đọc số và nhãn | Không; phải có mã tiền đúng từ trước |
| Gán mã USD cố định cho một cột còn chứa EUR/JPY | Chỉ thay metadata/nhãn, làm sai nghĩa | Không; đây là lỗi cần chặn |
| Quy đổi từng phần theo hợp đồng được duyệt | Tạo số tiền mới ở tiền đích và giữ dấu vết nguồn | Có, khi dữ liệu, tỷ giá và mức tính đủ hợp lệ |
| Tách nhóm theo tiền nguồn | Không quy đổi, giữ nhiều kết quả có đơn vị riêng | Có tổng riêng từng mã tiền, không có một grand total tiền chung |

Không xử lý lỗi bằng cách bỏ thuộc tính Currency để công cụ “cho cộng”. Nếu một semantic engine hiển thị dấu hiệu tổng hỗn hợp hoặc không trả một số tổng duy nhất, cần xem đó là thông tin về ngữ nghĩa và kiểm tra cấu hình, không phải chướng ngại giao diện cần lách.

### 1.3. Giới hạn của tự động bảo vệ

SAP có cơ chế gắn amount với currency và có các quy tắc xử lý tiền khi phân tích. Tuy nhiên, hành vi phụ thuộc loại mô hình, engine, aggregation, phiên bản và kênh tiêu thụ. Không khẳng định rằng mọi SQL view, API, preview, story và file Excel đều tự chặn cùng một kiểu lỗi.

Một cột số bị xuất khỏi mô hình mà không mang mã tiền có thể lại bị cộng như số thuần. Vì vậy, nghiệm thu phải bao gồm truy vấn nguồn, mô hình phân tích, hiển thị, export và các phép tính do người dùng tạo trong phạm vi được hỗ trợ.

## 2. Định nghĩa hợp đồng measure trước khi sửa biểu đồ

Giả sử cần báo cáo **phát sinh doanh thu thuần có dấu**, không phải doanh thu đã thu tiền hay số dư công nợ. Hợp đồng mẫu:

| Thành phần | Quy ước của bài |
| --- | --- |
| Đơn vị nguồn | Tiền chứng từ; cặp `SignedDocumentAmount`–`DocumentCurrency` |
| Cấp hạt | Một dòng chứng từ đã ghi sổ; mỗi khóa xuất hiện một lần |
| Khóa dòng | `SourceSystem`, `CompanyCode`, `FiscalYear`, `DocumentNo`, `ItemNo` |
| Phạm vi | Hai công ty 1000 và 2000, kỳ tháng 01/2027, theo `PostingDate` |
| Trạng thái | Chỉ `POSTED`; số tiền đã mang dấu, không đổi dấu thêm ở báo cáo |
| Snapshot | `REV_S1`, chốt dữ liệu 08:00 ngày 01/02/2027, UTC+07:00 |
| Đường tiền nguồn | Tổng theo `DocumentCurrency`; không tạo tổng gộp đa tiền |
| Đường báo cáo | Measure mới `RevenueReportUSD`, tiền đích USD |
| Chính sách quy đổi | `EDU_FIXED_20270131_V1`, ngày tham chiếu cố định 31/01/2027 |
| Tỷ giá | Bộ tỷ giá giả lập trong mục 4; chiều yết giá là đơn vị USD trên một đơn vị tiền nguồn |
| Làm tròn | Từng dòng USD đến 2 chữ số thập phân, half-up; sau đó cộng dòng |
| Thiếu dữ liệu | Không xuất bản tổng báo cáo mới như kết quả đầy đủ; giữ cờ lỗi và danh sách dòng chưa xử lý |
| Quyền | Chỉ các dòng người dùng được phép đọc tham gia kết quả của người đó |

Mục tiêu của chính sách giả lập là làm phép tính dễ kiểm chứng. Không suy từ đây rằng mọi chỉ tiêu SAP đều phải dùng ngày cuối tháng hoặc làm tròn từng dòng. Khi triển khai, phải dùng loại tỷ giá, ngày, đường quy đổi và độ chính xác đã được phê duyệt cho chỉ tiêu; có thể khác giữa báo cáo quản trị và số kế toán đã lưu.

`RevenueSource` và `RevenueReportUSD` phải có tên phân biệt. Không tái sử dụng một cột Amount lúc là tiền nguồn, lúc là USD mà không có thuộc tính nhận diện rõ ràng.

## 3. Luồng kiểm soát từ chứng từ tới KPI

```mermaid
flowchart TD
    A["Dòng chứng từ trong phạm vi và quyền"] --> B["Kiểm tra khóa, amount và currency"]
    B -->|"Lỗi dữ liệu"| C["Chặn công bố mới và lưu bằng chứng lỗi"]
    B -->|"Hợp lệ"| D{"Chọn đường đo lường"}
    D -->|"Giữ tiền nguồn"| E["Nhóm theo mã tiền và cùng ngữ nghĩa"]
    E --> F["Nhiều tổng có đơn vị, không gộp đa tiền"]
    D -->|"Một tiền báo cáo"| G["Chốt chính sách và kiểm tra tỷ giá"]
    G -->|"Thiếu hoặc trùng tỷ giá"| C
    G -->|"Đủ và duy nhất"| H["Tạo amount đích cùng currency đích"]
    H --> I["Đối chiếu từng khóa và cộng tổng đích"]
    I --> J["KPI, chi tiết và export cùng hợp đồng"]
```

Kiểm tra dữ liệu phải xảy ra trước khi một dòng lỗi bị phép join hoặc filter làm biến mất. Quyền phải được thực thi tại lớp dữ liệu/dịch vụ phù hợp, không phải chỉ ẩn mã công ty trên giao diện.

Tách hai đường không có nghĩa là phải nhân bản vật lý dữ liệu. Có thể là hai measure hoặc hai truy vấn có cùng tập dòng gốc, tùy mô hình và yêu cầu hiệu năng. Điều cần bảo toàn là ý nghĩa và khả năng đối chiếu.

## 4. Ví dụ hoàn chỉnh: sáu dòng, ba tiền nguồn, một tiền báo cáo

### 4.1. Dữ liệu nguồn chuẩn

Tất cả các dòng dưới đây thuộc `SourceSystem=S4D`, `FiscalYear=2027`, trạng thái `POSTED`, snapshot `REV_S1`. `ItemNo=001` cho mọi dòng. Số tiền được trình bày theo giá trị nghiệp vụ đã chuẩn hóa ở đơn vị tiền tương ứng, không phải giá trị CURR thô cần tự dịch dấu thập phân.

| ID | Công ty | DocumentNo | PostingDate | SignedDocumentAmount | DocumentCurrency |
| --- | --- | --- | --- | --- | --- |
| R01 | 1000 | D101 | 05/01/2027 | 1000.00 | EUR |
| R02 | 1000 | D102 | 06/01/2027 | -200.00 | EUR |
| R03 | 1000 | D103 | 08/01/2027 | 500.00 | USD |
| R04 | 2000 | D201 | 10/01/2027 | 700.00 | USD |
| R05 | 2000 | D202 | 12/01/2027 | 100000 | JPY |
| R06 | 2000 | D203 | 15/01/2027 | -10000 | JPY |

R02 và R06 là các khoản giảm doanh thu hợp lệ đã có dấu âm. Không loại chúng để “tránh tiền âm”, không đổi thành trị tuyệt đối. Mỗi dòng có khóa đầy đủ khác nhau; ID R01–R06 chỉ là nhãn giúp đọc ví dụ.

### 4.2. Đường A: giữ tiền nguồn

Kết quả hợp lệ cho người có quyền cả hai công ty:

| Tiền nguồn | Số dòng | Tổng có dấu | Diễn giải |
| --- | --- | --- | --- |
| EUR | 2 | 800.00 EUR | 1000 - 200 |
| USD | 2 | 1200.00 USD | 500 + 700 |
| JPY | 2 | 90000 JPY | 100000 - 10000 |

Không có dòng “Tổng tiền nguồn: 92000”. `92000` chỉ là phép cộng các chữ số sau khi đã bỏ đơn vị. Nó không phải `92000 USD`, cũng không phải `92000` một loại tiền tổng hợp.

Đối với báo cáo theo công ty, công ty 1000 vẫn có hai tổng `800 EUR` và `500 USD`. Biết một công ty có tiền công ty xác định không biến mọi dòng tiền chứng từ của công ty ấy thành cùng đồng tiền. Muốn dùng measure tiền công ty đã lưu, phải lấy đúng cặp trường của measure đó, không gắn mã tiền công ty lên amount chứng từ.

### 4.3. Đường B: quy đổi sang USD

Bảng giả lập có hiệu lực cho **đúng chính sách cố định** trong hợp đồng:

| Tiền nguồn | Tiền đích | Quy tắc cho bài | Hệ số USD trên 1 đơn vị nguồn |
| --- | --- | --- | --- |
| EUR | USD | Quy đổi theo bộ V1 tại 31/01/2027 | 1.10 |
| JPY | USD | Quy đổi theo bộ V1 tại 31/01/2027 | 0.0065 |
| USD | USD | Giữ nguyên vì đã là tiền đích | 1 theo quy tắc đồng nhất, không cần tạo dòng tỷ giá cùng tiền |

Cột hệ số là dữ kiện tính toán của bài. Nó không phải hướng dẫn chép nguyên hệ số vào mọi bảng SAP: cơ chế tỷ giá có thể có chiều trực tiếp/gián tiếp, hệ số đơn vị hoặc đường tiền trung gian. Phải hiểu cấu hình của công cụ rồi mới ánh xạ quy tắc.

Kết quả từng dòng:

| ID | Tiền nguồn và amount | Phép tính | RevenueReportUSD |
| --- | --- | --- | --- |
| R01 | 1000.00 EUR | 1000 × 1.10 | 1100.00 USD |
| R02 | -200.00 EUR | -200 × 1.10 | -220.00 USD |
| R03 | 500.00 USD | Giữ nguyên | 500.00 USD |
| R04 | 700.00 USD | Giữ nguyên | 700.00 USD |
| R05 | 100000 JPY | 100000 × 0.0065 | 650.00 USD |
| R06 | -10000 JPY | -10000 × 0.0065 | -65.00 USD |

```text
EUR đóng góp USD = 1100.00 - 220.00 = 880.00
USD đóng góp USD = 500.00 + 700.00 = 1200.00
JPY đóng góp USD = 650.00 - 65.00 = 585.00
Tổng báo cáo USD = 880.00 + 1200.00 + 585.00 = 2665.00

Công ty 1000 = 1100.00 - 220.00 + 500.00 = 1380.00 USD
Công ty 2000 = 700.00 + 650.00 - 65.00 = 1285.00 USD
1380.00 + 1285.00 = 2665.00 USD
```

Không dùng phép `92000 × một tỷ giá` vì không có một tiền nguồn chung cho 92000. Trong riêng fixture này, các dòng cùng mã tiền dùng cùng hệ số và không có chênh làm tròn, nên quy đổi tổng riêng từng mã tiền cho cùng kết quả. Đây là tính chất của **dữ kiện cụ thể**, không phải quy tắc chung cho các ngày tỷ giá khác nhau hoặc các chính sách làm tròn khác nhau.

### 4.4. Sản phẩm bàn giao đủ để tái lập

Một phiếu nghiệm thu mẫu phải giữ:

1. Bộ lọc thời gian và công ty, measure, snapshot `REV_S1` và danh tính/phạm vi quyền thử nghiệm.
2. Sáu khóa dòng nguồn; ba tổng tiền nguồn không gộp.
3. Chính sách V1, ngày cố định, tiền đích, quy tắc làm tròn và bảng hệ số giả lập.
4. Sáu dòng sau quy đổi, mỗi dòng còn truy được amount/currency nguồn.
5. Tổng `2665.00 USD`, phân rã `1380.00 + 1285.00` và bảng export có mã tiền.
6. Ca bỏ mã tiền khỏi trục: không được tạo ra `92000` như một amount tiền nguồn hợp lệ.
7. Ca thiếu tỷ giá: không được xuất bản `2080.00 USD` như tổng đầy đủ của sáu dòng.

Không ghi “đã chạy thành công trên SAP” chỉ vì đã tính tay fixture. Khi chưa có hệ thống thực hành, phiếu là thiết kế nghiệm thu và đối chiếu số học; thử nghiệm runtime là bước phải thực hiện trên đúng release và mô hình thực tế.

### 4.5. Vì sao chọn thiết kế này?

- **Giữ measure nguồn:** cần trả lời dữ liệu có bị thay đổi ở đầu vào không. Nếu chỉ giữ 2665 USD, không thể phân biệt lỗi tiền nguồn với lỗi quy đổi.
- **Tạo measure đích riêng:** ngăn việc người dùng cộng amount nguồn với amount đã quy đổi, đồng thời giữ rõ chính sách định giá.
- **Đối chiếu tới từng khóa:** tổng đúng có thể che lỗi mất cặp dòng triệt tiêu hoặc duplicate. Bộ khóa và số dòng bổ sung bằng chứng mà tổng tiền không cung cấp.
- **Công bố tính đầy đủ:** thiếu một tỷ giá là lỗi phạm vi đo lường, không phải giá trị 0. Chặn tổng mới tránh một con số thiếu bị dùng để ra quyết định.

### 4.6. Phiếu nghiệm thu đầu-cuối đã điền cho fixture

**Phạm vi phiếu:** người dùng thử UALL được phép đọc công ty 1000/2000; dữ liệu là đúng sáu khóa R01–R06 của mục 4.1, kỳ ghi sổ tháng 01/2027 và snapshot REV_S1. Đường tiền nguồn dùng measure RevenueSource; đường đích dùng RevenueReportUSD, chính sách EDU_FIXED_20270131_V1, ngày 31/01/2027, làm tròn half-up từng dòng đến hai chữ số. U1000 chỉ có quyền công ty 1000 và được thử ở một phiên riêng, không giả quyền bằng bộ lọc giao diện.

**Sản phẩm đầu ra chuẩn:** hồ sơ có sáu cặp amount–currency nguồn, sáu kết quả USD ở mục 4.3 và trạng thái xử lý theo từng khóa. R01/R02/R05/R06 là CONVERTED, R03/R04 là IDENTITY; có 6 khóa nguồn, 6 khóa đích, không khóa lặp, không dòng lỗi. Bảng tiền nguồn trả ba tổng 800 EUR, 1200 USD và 90000 JPY; ô tiền đích trả 2665.00 USD, phân rã theo công ty 1380.00/1285.00 USD. Export tiền nguồn giữ ba mã tiền, export đích giữ USD cùng định danh measure/chính sách; không cộng hai bản export với nhau.

Bảng dưới là **quan sát giả lập để minh họa quyết định**, không phải bằng chứng đã chạy trên SAP. Mỗi ca độc lập, khởi đầu lại từ dữ liệu và chính sách chuẩn trừ thay đổi nêu trong ca.

| Ca | Given và When | Quan sát giả lập | Kết luận và bằng chứng phải giữ |
| --- | --- | --- | --- |
| H01 | UALL đọc RevenueSource, rồi bỏ Currency khỏi trục | Vẫn có ba tổng theo tiền hoặc trạng thái nhiều tiền, không có amount 92000 được gắn USD | PASS nếu ngữ nghĩa được bảo toàn; giữ request, phạm vi, số dòng và ba tổng nguồn |
| H02 | UALL chuyển sang RevenueReportUSD/V1 và mở chi tiết/export | Sáu khóa có đúng các giá trị 1100, -220, 500, 700, 650, -65 USD; tổng 2665.00 USD | PASS số học fixture; giữ kết quả từng khóa và mốc REV_S1, không chỉ ảnh ô tổng |
| H03 | Bỏ riêng rate JPY→USD của V1, rồi yêu cầu tổng mới | Có sáu dòng nguồn, bốn dòng xử lý thành công và hai dòng MISSING_RATE; không công bố 2080 như tổng đầy đủ | PASS hành vi chặn; dữ liệu quy đổi vẫn chưa đủ điều kiện công bố. Người xử lý có quyền nhận khóa R05/R06 và sửa đúng rate trước khi chạy lại |
| H04 | Phiên U1000 đọc và export cùng measure V1 | Chỉ R01–R03, ba kết quả USD tổng 1380.00; không có dòng hay tổng ngoài quyền | PASS quyền trong phạm vi ca; giữ danh tính thử và tập khóa, không chia sẻ chứng từ công ty 2000 cho U1000 |

Nhánh H03 không được “sửa” bằng cách bỏ hai dòng lỗi, tự gán rate=1 hoặc nới quyền. Nếu sản phẩm vẫn hiển thị một snapshot cũ đã công bố thì phải ghi rõ mốc cũ và lỗi cập nhật; không nhận đó là tổng mới của lần chạy lỗi. Khi người có thẩm quyền khôi phục rate V1 đúng hợp đồng, chạy lại cả cổng đầu vào và đối chiếu từng khóa để nhận lại sáu kết quả hợp lệ cùng 2665.00 USD.

Quyết định bàn giao mẫu là: **đạt đối chiếu số học và đầy đủ thiết kế kiểm thử của fixture; chưa ký đạt runtime SAP khi chưa có quan sát thực tế**. Khi triển khai, thay cột quan sát giả lập bằng bằng chứng thực, ghi đúng release/mô hình và chạy ma trận ở mục 8. Bốn lý do ở mục 4.5 giải thích tại sao phiếu giữ đồng thời nguồn, đích, khóa và trạng thái đầy đủ thay vì chỉ giữ tổng.

## 5. Cổng dữ liệu và mẫu truy vấn an toàn

Các đoạn SQL dưới đây minh họa logic trên bảng học tập `RevenueFixture`, **không phải SQL/DDL triển khai cho mọi CDS hoặc SAP Datasphere tenant**. Khi hiện thực, dùng kiểu số thập phân, binding tham số, tên field và quy tắc amount/currency phù hợp công cụ. Không bỏ qua xử lý CURR và cấu hình số lẻ tiền tệ của hệ thống nguồn.

### 5.1. Kiểm tra trước khi tổng hợp

Cổng đầu tiên cần phát hiện:

- Khóa dòng thiếu hoặc lặp.
- Amount NULL, không phải số hoặc không giải thích được theo quy tắc nguồn.
- Currency NULL, chuỗi rỗng hoặc không ánh xạ được vào danh mục tiền được phê duyệt.
- Một field amount bị ghép nhầm với field currency của measure khác.
- Dòng có trạng thái, ngày hoặc snapshot ngoài phạm vi.

Đối với fixture, dữ liệu amount đã là giá trị nghiệp vụ chuẩn hóa. Không áp thêm một phép chia/multiply 100 theo suy đoán tiền JPY. Trên dữ liệu SAP thực, cần biết connector/API đã áp dụng biểu diễn bên ngoài hay chưa và kiểm tra bằng chứng từ mẫu có tiền có số lẻ khác nhau. Dịch dấu thập phân hai lần là một lỗi độc lập với cộng hỗn hợp.

```sql
-- Minh họa logic chất lượng trên tập dòng đã lọc đúng quyền/phạm vi.
SELECT
    COUNT(*) AS SourceRows,
    SUM(CASE
          WHEN SignedDocumentAmount IS NULL
            OR DocumentCurrency IS NULL
            OR TRIM(DocumentCurrency) = ''
          THEN 1 ELSE 0
        END) AS MissingAmountOrCurrencyRows
FROM RevenueFixture;
```

Kiểm tra mã tiền hợp lệ phải đối chiếu danh mục được duyệt, không chỉ điều kiện dài ba ký tự. Điều kiện trên mới bắt lỗi thiếu; mã `ZZZ` không trở thành hợp lệ chỉ vì không rỗng. Không tự sửa trường rỗng thành tiền của công ty nếu chưa có mapping nghiệp vụ và bằng chứng nguồn cho đúng measure.

Kiểm tra trùng khóa nên trả cả các khóa có `COUNT(*) > 1`. Một tổng khớp không miễn kiểm tra này.

### 5.2. Truy vấn tiền nguồn

Sau khi cổng đầu vào đạt, giữ currency trong nhóm:

```sql
SELECT
    DocumentCurrency,
    COUNT(*) AS SourceRows,
    SUM(SignedDocumentAmount) AS SourceRevenue
FROM RevenueFixture
GROUP BY DocumentCurrency;
```

Kết quả phải được tiêu thụ như cặp `(SourceRevenue, DocumentCurrency)`. Nếu người dùng tạo tổng qua nhiều hàng Currency, chính sách hiển thị phải giữ trạng thái nhiều tiền hoặc tách thành nhiều ô. Không hiển thị một số gộp không đơn vị như doanh thu.

Một KPI tiền nguồn duy nhất chỉ hợp lệ khi phạm vi thực tế có đúng một mã tiền, cổng đầu vào đạt và các ngữ nghĩa khác nhất quán. `COUNT(DISTINCT Currency)=1` **một mình chưa đủ**: nhiều hệ quản trị không đếm NULL, nên tập `USD, NULL` có thể bị hiểu sai là chỉ có USD. Cần kiểm tra thiếu/không hợp lệ trước, và phân biệt tập rỗng với tổng bằng 0.

```text
Nếu SourceRows = 0:
    trạng thái = NO_DATA, không tự khẳng định doanh thu bằng 0
Nếu InvalidRows > 0 hoặc DuplicateKeys > 0:
    trạng thái = INVALID_INPUT
Nếu dữ liệu hợp lệ và số Currency khác nhau = 1:
    có thể công bố tổng tiền nguồn với đúng mã đó
Nếu dữ liệu hợp lệ và số Currency khác nhau > 1:
    công bố các tổng theo mã; không công bố một amount nguồn gộp
```

Đây là chính sách thiết kế của bài, không phải cú pháp một hàm SAP hay cam kết về ký hiệu cụ thể mà giao diện sẽ hiển thị.

### 5.3. Quy đổi phải giữ dòng thiếu, không làm chúng biến mất

Một `INNER JOIN` từ dòng chứng từ sang bảng tỷ giá có thể bỏ dòng không khớp. Nếu sau đó tính SUM, kết quả còn lại trông hoàn toàn bình thường. Với thiếu JPY của fixture, bốn dòng EUR/USD cho `2080 USD`; thiếu `585 USD` của hai dòng JPY. Trong ca này, các dòng USD đã đi qua nhánh identity; phép join tỷ giá chỉ áp dụng cho phần cần đổi tiền.

Mẫu xử lý cần bảo toàn tập dòng nguồn qua bước đánh giá tỷ giá, ví dụ dùng cơ chế join/kiểm tra phù hợp để gán trạng thái:

```text
for each authorized source row:
    validate amount and source currency
    if source currency = target currency:
        keep amount; status = IDENTITY
    else:
        resolve rate under the exact conversion contract
        if no rate: status = MISSING_RATE
        if more than one applicable rate: status = AMBIGUOUS_RATE
        if exactly one valid rate: convert; status = CONVERTED

publish complete target total only when:
    all input checks pass
    each source key has exactly one target result
    every eligible row is IDENTITY or CONVERTED
    no target amount/currency is missing
```

Không dùng `COALESCE(rate, 1)` cho mọi dòng thiếu tỷ giá. Hệ số 1 của USD→USD là quy tắc đồng nhất đã nhận diện, không phải cách chữa EUR→USD hoặc JPY→USD bị thiếu. Không dùng `COALESCE(converted_amount, 0)` để giấu lỗi quy đổi.

Việc xử lý NULL hoặc báo lỗi cụ thể phụ thuộc hàm và công cụ triển khai. Quy định nghiệp vụ phải xác định một trạng thái đầy đủ/không đầy đủ độc lập với việc hàm kỹ thuật trả về gì.

### 5.4. Khi không thể công bố tổng mới

Với chính sách chặn công bố của bài:

- Lưu kết quả kiểm tra gồm số dòng nguồn, số dòng thành công, lỗi theo khóa và chính sách.
- Không thay tổng chính thức mới bằng tổng của các dòng thành công.
- Nếu vẫn hiển thị snapshot đã công bố trước, ghi rõ mốc dữ liệu cũ và trạng thái cập nhật lỗi.
- Có thể cung cấp màn hình chẩn đoán tổng tạm của phần đã xử lý cho người có quyền, nhưng phải gắn nhãn không đầy đủ và không dùng làm KPI được nghiệm thu.
- Chỉ chạy lại sau khi nguyên nhân đã được sửa đúng thẩm quyền; giữ bằng chứng trước/sau.

Không gửi danh sách chứng từ hoặc số tiền vượt phạm vi quyền cho người chỉ được xem trạng thái tổng hợp. Thông báo cho người dùng có thể nói “không thể tính đầy đủ”; chi tiết lỗi nằm ở nơi người xử lý có quyền truy cập.

## 6. Đặt kiểm soát ở đâu trong chuỗi SAP?

### 6.1. ABAP CDS và phân tích nhúng

Trong ABAP CDS, amount cần tham chiếu currency đúng. SAP mô tả `@Semantics.amount.currencyCode` và các quy tắc kiểu/biểu diễn riêng cho amount; đây không phải một phép đổi ngoại tệ. Chú thích sau là **mảnh minh họa ý nghĩa**, không phải một view đầy đủ để kích hoạt:

```text
@Semantics.amount.currencyCode: 'DocumentCurrency'
SignedDocumentAmount
```

Đối với measure đã quy đổi, tham chiếu phải đi tới currency đích tương ứng. Không gắn `TargetCurrency=USD` cho `SignedDocumentAmount` còn nguyên tiền nguồn. Không dùng hàm bỏ ngữ nghĩa tiền hay cast thành số thuần để né kiểm tra mà không khôi phục contract ở kết quả.

Kiểm tra đúng analytical engine và kênh tiêu thụ. Một truy vấn SQL đọc số thuần không tự trở thành một analytical query có đầy đủ xử lý tiền. SAP cũng có quy tắc tổng hợp theo tiền trong các ví dụ RAP; không suy một ví dụ framework thành bảo đảm cho mọi CDS view và mọi client.

Khi có tiền song song đã được SAP lưu sẵn, quyết định dùng số đã lưu hay quy đổi lại phải minh bạch. Không thay measure tiền công ty/nhóm đã lưu bằng quy đổi động rồi nhận là cùng con số kế toán.

### 6.2. SAP Datasphere

Khi mô hình hóa fact, định nghĩa measure tiền với semantic type phù hợp và gắn thuộc tính mã tiền ở Unit Column. SAP phân biệt measure tiền với attribute mã tiền; một cột DECIMAL đơn lẻ không truyền đủ ngữ nghĩa cho tầng trên. [Tài liệu semantic types](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html).

Cần thử ít nhất ba điểm:

1. Fact/view sau mapping vẫn giữ cặp amount–currency đúng, không ghép nhầm tiền chứng từ với tiền công ty.
2. Analytic model/measure được cấu hình đúng aggregation và đường quy đổi mong muốn.
3. Client cuối cùng đọc đúng metadata và trả về đúng fixture khi thêm/bỏ chiều Currency.

Nếu tạo cột USD đã quy đổi ở tầng dữ liệu, gắn nó với mã USD ở **kết quả mới**, đồng thời giữ nguồn và chính sách để đối chiếu. Nếu dùng measure quy đổi tại tầng phân tích, phải giữ đủ các đầu vào mà công cụ yêu cầu. Không làm cả hai rồi cộng hai biểu diễn thành một measure doanh thu.

### 6.3. SAP Analytics Cloud

Với mô hình có currency conversion phù hợp, SAC có thể dùng bảng tỷ giá để chuyển tiền nguồn sang tiền đích cho tổng hợp. Cấu hình còn phụ thuộc ngày, loại tỷ giá, category/rate version và loại mô hình. Đây là lý do ô tiền đích cần đi kèm ngữ cảnh đo lường, không chỉ một nhãn USD. [Tài liệu bảng quy đổi](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html).

Nếu dữ liệu đã quy đổi ở hệ nguồn, SAC có tài liệu về mô hình dùng dữ liệu preconverted. Phải chọn đúng cách biểu diễn; không nhận amount đã là USD là EUR rồi quy đổi thêm một lần. Kết nối live có thể dùng khả năng tiền của nguồn; không áp nguyên quy trình import model cho mọi live connection.

Ở story, thử thay bộ lọc công ty, gỡ chiều Currency, đổi tiền đích nếu được phép, mở chi tiết và export. Một phép tính tạo trong story hoặc file xuất không được làm mất cặp tiền mà bài đang kiểm soát.

### 6.4. BW/4HANA và các lớp tiêu thụ khác

BW/4HANA có quy tắc xử lý currency/unit trong aggregation. Khi dùng key figure có tham chiếu tiền, cần kiểm tra quan hệ tham chiếu, currency translation và kết quả hỗn hợp theo đúng query. Không mô tả một ký hiệu hiển thị hay một hành vi tổng là mặc định cho mọi aggregation type.

Bài này không hướng dẫn cấu hình toàn bộ currency translation trong BW/4HANA. Cổng nghiệm thu vẫn là: bộ chứng từ nào, measure nào, ở tiền nào, tỷ giá/chính sách nào và các dòng nào tạo nên tổng. Một báo cáo Excel đọc kết quả BW cũng phải giữ rõ các thông tin đó.

## 7. Những tình huống tổng nhìn đúng nhưng dữ liệu vẫn sai

Mỗi ca dưới đây bắt đầu độc lập từ fixture sáu dòng R01–R06. Không cộng dồn các biến thể, trừ khi bài yêu cầu rõ. Dòng bổ sung R07/R08 có khóa mới không trùng, công ty 1000, PostingDate 20/01/2027 và các thuộc tính chung giống fixture; chỉ amount/currency thay như đề nêu.

| Ca | Thay đổi độc lập | Kết quả phải nhận biết |
| --- | --- | --- |
| E1 | Thêm R07 amount 100, currency NULL | Đầu vào không hợp lệ; không đoán USD, không xuất bản tổng mới |
| E2 | Thêm R07 amount 0, currency rỗng | Vẫn vi phạm contract nguồn của bài; số 0 không miễn kiểm tra currency |
| E3 | Bỏ tỷ giá JPY→USD của V1 | Hai dòng JPY không quy đổi được; 2080 USD chỉ là phần đã tính, không phải tổng đầy đủ |
| E4 | Thêm hai dòng GBP +100 và -100, không có tỷ giá GBP→USD | Tổng GBP bằng 0 không xóa lỗi thiếu tỷ giá; 8 dòng nguồn nhưng chỉ 6 dòng thành công |
| E5 | Chỉ lọc tiền chứng từ USD | Tổng nguồn 1200 USD trên R03/R04; không phải tổng báo cáo 2665 USD của sáu dòng |
| E6 | Người dùng chỉ có quyền công ty 1000 | Nguồn 800 EUR và 500 USD; báo cáo 1380 USD; không lấy số 2665 rồi giấu chi tiết công ty 2000 |
| E7 | Chính sách V2 thay hệ số JPY→USD thành 0.0067, còn lại giữ nguyên | JPY đóng góp 603 USD, tổng 2683 USD; chênh 18 USD do chính sách, không gọi là khớp V1 |
| E8 | Cùng sáu giao dịch được nạp thành hai bản biểu diễn USD rồi cộng cả hai | Tổng 5330 USD là đếm đôi, dù mọi dòng đều ghi USD |
| E9 | Join tỷ giá làm mỗi dòng EUR xuất hiện hai lần, cùng hệ số 1.10 | Tổng sai 3545 USD; 8 dòng đích thay vì 6; hai dòng EUR bị nhân bản |

### 7.1. Vì sao ca triệt tiêu cần được giữ?

E4 có hai dòng GBP tổng bằng 0, nhưng từng dòng chưa có kết quả quy đổi dưới chính sách. Bài chọn quy đổi theo dòng và đòi đủ trạng thái; vì vậy không thể bỏ hai dòng ấy để làm tỷ lệ thành công thành 100%. Đó cũng có thể là hai chứng từ cần truy vết hoặc có ngữ cảnh quy đổi khác trong thực tế.

Một engine cụ thể có thể có quy tắc riêng về tiền của giá trị 0 trong tổng hợp. Không dùng quan sát hiển thị của engine để thay thế kiểm tra chất lượng và phạm vi đã ghi trong hợp đồng. Cần phân biệt “giao diện không báo mixed currency” với “tất cả các dòng nguồn đã được xử lý hợp lệ”.

### 7.2. Vì sao một mã tiền duy nhất vẫn có thể sai?

E8 và E9 đều có thể chỉ còn USD ở đầu ra. Một `COUNT(DISTINCT TargetCurrency)=1` không phát hiện việc đếm đôi. Phải đối chiếu các bất biến:

```text
Số khóa nguồn đủ điều kiện = 6
Số kết quả đích = 6
Số khóa nguồn có đúng một kết quả đích = 6
Số dòng lỗi quy đổi = 0
Số currency đích hợp lệ = 1, bằng USD
Tổng đích = 2665.00 USD dưới chính sách V1
```

Nếu nạp dữ liệu về dạng dài với currency role là một chiều, cần kiểm soát role như một phần của measure/filter. Không tổng qua cả document amount và report amount của cùng giao dịch chỉ vì chúng nằm trong một cột Amount vật lý.

### 7.3. Đổi bộ lọc không được đổi ý nghĩa measure

Khi chỉ xem USD ở tiền chứng từ, kết quả 1200 USD của E5 là đúng cho **phạm vi nguồn USD**. Khi xem mọi tiền nguồn đã chuyển về USD, 2665 USD cũng đúng cho **phạm vi sáu dòng**. So hai số này như thể cùng measure/phạm vi rồi cố chữa chênh lệch là một lỗi phân tích.

Nhãn cần nói rõ “Doanh thu tiền chứng từ, lọc USD” hoặc “Doanh thu quy đổi USD, V1”. Khi người dùng bỏ lọc Currency ở đường tiền nguồn, ứng dụng phải chuyển sang nhiều tổng theo tiền hoặc trạng thái không có tổng đơn tiền; không giữ nhãn USD của lần chọn trước.

## 8. Bộ kiểm thử nghiệm thu có kết quả mong đợi

Các ca là thiết kế kiểm thử; chúng không khẳng định đã được chạy trên hệ thống SAP. Dùng tài khoản và dữ liệu thử được phép, giữ bằng chứng đúng phạm vi người nhận.

| Mã | Given / When | Then — kết quả bắt buộc |
| --- | --- | --- |
| T01 | Fixture chuẩn, cả hai công ty, chọn đường tiền nguồn | 6 dòng; EUR 800, USD 1200, JPY 90000; không có tổng gộp tiền nguồn |
| T02 | Fixture chuẩn, bỏ Currency khỏi trục bảng | Không xuất hiện 92000 như một amount tiền hợp lệ; hành vi nhiều tiền rõ ràng |
| T03 | Fixture chuẩn, đường USD/V1 | Sáu kết quả đúng từng dòng, tổng 2665.00 USD |
| T04 | Chọn công ty 1000 rồi 2000 | Lần lượt 1380.00 và 1285.00 USD; tổng hai phạm vi bằng 2665.00 |
| T05 | Lọc `DocumentCurrency=USD` | Chỉ R03/R04, 1200.00 USD; nhãn thể hiện đúng phạm vi |
| T06 | E1: thêm currency NULL | Chặn công bố mới; lỗi chỉ rõ khóa cho người có quyền; không suy currency |
| T07 | E2: amount 0/currency rỗng | Đầu vào FAIL theo contract, không coi 0 là miễn kiểm tra |
| T08 | E3: thiếu tỷ giá JPY | 2 lỗi, không công bố 2080 USD như kết quả đầy đủ |
| T09 | E4: cặp GBP triệt tiêu nhưng thiếu tỷ giá | 8 dòng nguồn, 2 lỗi quy đổi; không PASS dựa vào tổng GBP bằng 0 |
| T10 | E9: hai rate khớp mỗi dòng EUR | Cổng duy nhất tỷ giá hoặc đối chiếu khóa FAIL; không công bố 3545 USD |
| T11 | Người dùng chỉ có quyền công ty 1000, kể cả khi export | Chỉ 3 dòng R01–R03 và 1380 USD ở đường đích; không lộ công ty 2000 |
| T12 | Đổi từ V1 sang V2 của E7 | Tổng 2683 USD, chính sách hiển thị V2; không ghi đè lịch sử V1 không dấu vết |
| T13 | Export kết quả tiền nguồn | Có amount và mã tiền tương ứng; không có dòng 92000 mang USD giả |
| T14 | R02/R06 âm trong fixture | Dấu giữ nguyên, không mất dòng; đóng góp đích lần lượt -220 và -65 USD |
| T15 | Bộ lọc cho tập không có dòng | Trạng thái không có dữ liệu theo contract; không giả làm một quan sát doanh thu 0 đã xác minh |
| T16 | Cột đã quy đổi được nạp vào SAC | Không quy đổi hai lần; measure nguồn/đích và currency role được nhận diện rõ |

Đừng chỉ chụp ảnh ô tổng. Bằng chứng tối thiểu là thông số đo lường, tập khóa hoặc dấu vết truy xuất được phép, số dòng, các tổng theo tiền nguồn, trạng thái quy đổi và kết quả từng khóa của mẫu kiểm chứng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa và kiểm tra lại |
| --- | --- | --- |
| SUM amount rồi mới gắn USD | Biến 92000 không đơn vị thành KPI sai nghĩa | Khôi phục cặp nguồn; tách nhóm hoặc tạo measure quy đổi; chạy lại T01–T03 |
| Ghép amount chứng từ với tiền công ty | Các dòng mang nhãn tiền không đúng nguồn | Kiểm tra lineage từng field bằng chứng từ mẫu; ghép đúng cặp measure |
| Bỏ currency khỏi mô hình để hết cảnh báo | Tầng tiêu thụ không còn đủ ngữ nghĩa | Khôi phục metadata và chính sách hiển thị tổng đa tiền; thử cả export |
| `INNER JOIN` tỷ giá làm mất dòng lỗi | 2080 USD được hiểu là đủ sáu dòng | Bảo toàn dòng và trạng thái; kiểm tra số khóa trước/sau, chạy T08 |
| Mọi rate NULL được thay bằng 1 | Dòng ngoại tệ được coi như đã là USD | Chỉ dùng identity cho nguồn=đích; thiếu rate phải có trạng thái lỗi |
| Kiểm tra duy nhất COUNT DISTINCT | NULL có thể bị bỏ qua, amount sai vẫn qua | Kiểm tra thiếu/invalid trước và số dòng; thử tập USD+NULL |
| Join không đủ điều kiện chọn rate | Nhân dòng hoặc chọn nhầm ngày/version | Chốt đầy đủ khóa lựa chọn rate và yêu cầu đúng một kết quả; chạy T10 |
| Quy đổi lại số đã là USD | Kết quả bị chuyển đổi hai lần | Phân biệt source/preconverted measure; kiểm tra provenance và T16 |
| Loại dòng âm hoặc cặp triệt tiêu | Sai doanh thu và mất dấu vết chứng từ | Giữ quy tắc dấu đã chốt; kiểm tra R02/R06 và ca E4 |
| Cộng nhiều currency role của cùng giao dịch | Đếm đôi dù cùng USD | Lọc đúng role hoặc tách measure; đối chiếu khóa và số lượng biểu diễn |
| Chỉ sửa story hiện tại | Report khác hoặc export vẫn tổng sai | Đặt contract ở lớp mô hình phù hợp, nghiệm thu các kênh được hỗ trợ |
| Dùng tổng toàn công ty rồi chỉ ẩn dòng trái quyền | Có thể lộ tổng hoặc phần đóng góp ngoài quyền | Thực thi quyền tại nguồn/dịch vụ; thử danh tính thực và đường export |

## Bài thực hành

Dùng fixture chuẩn và V1, trừ khi đề nêu rõ biến thể. Các bài độc lập, không cộng dồn biến thể. Có thể tính trên giấy hoặc bảng tính tự tạo từ dữ kiện đã cho; không cần truy cập SAP để xác nhận số học.

### Bài 1 — Sửa một KPI không có đơn vị

Một báo cáo hiển thị “Doanh thu: 92.000 USD” từ phép SUM thẳng `SignedDocumentAmount` của R01–R06. Hãy:

1. Viết ba kết quả đúng nếu giữ tiền nguồn.
2. Viết kết quả đúng nếu cần một KPI USD theo V1.
3. Nêu vì sao đổi nhãn, đổi định dạng hoặc chia 1000 không chữa được lỗi.
4. Đề xuất tên hai measure để người dùng không cộng nhầm chúng.

### Bài 2 — Tổng thiếu mà vẫn có vẻ hợp lý

Bảng tỷ giá thiếu JPY→USD; truy vấn INNER JOIN cho phần ngoại tệ làm mất R05/R06, còn các dòng USD được giữ theo nhánh identity, nên kết quả chỉ còn R01–R04 và trả `2080 USD`. Hãy tính phần đóng góp bị mất, xác định số dòng nguồn/đích, và viết tiêu chí nghiệm thu cho tình huống này. Có được dùng 2080 làm tổng chính thức của cả sáu dòng không?

### Bài 3 — Biên triệt tiêu và dữ liệu thiếu

Thêm hai dòng độc lập R07 `+100 GBP` và R08 `-100 GBP` vào fixture; không có rate GBP→USD. Một người cho rằng tổng GBP bằng 0 nên có thể xóa hai dòng để tổng USD vẫn 2665. Hãy phản biện theo contract, nêu số dòng và tỷ lệ xử lý thành công thực tế. Nếu chỉ xem các tổng tiền nguồn, cần trình bày thêm nhóm nào?

### Bài 4 — Một mã USD nhưng vẫn đếm sai

Join tỷ giá làm R01 và R02 mỗi dòng xuất hiện hai lần, tất cả dùng cùng rate 1.10; bốn dòng còn lại không đổi. Hãy tính tổng đích sai và số dòng đích. Đưa ra hai kiểm tra ngoài `COUNT(DISTINCT TargetCurrency)` để bắt lỗi. Giải thích vì sao kiểm tra target currency=USD vẫn đạt.

### Bài 5 — Cùng đơn vị nhưng khác phạm vi

Người dùng U1000 chỉ có quyền công ty 1000. Người dùng UALL có quyền cả hai công ty. Cả hai dùng V1. Hãy nêu kết quả tiền nguồn và tiền đích của mỗi người, rồi viết một điều kiện nghiệm thu export cho U1000. U1000 có nên thấy tổng 2665 với các dòng công ty 2000 bị ẩn không?

### Bài 6 — Thay chính sách mà không thay nguồn

Giữ sáu dòng chuẩn nhưng thay rate JPY→USD bằng 0.0067 trong V2; các rate khác không đổi. Tính tổng V2 và chênh lệch với V1. Nêu ít nhất ba thông tin cần lưu để người khác hiểu đây là thay đổi định giá, không phải tăng doanh thu nguồn.

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Mở đáp án bài thực hành</summary>

**Bài 1.** Tiền nguồn: `800 EUR`, `1200 USD`, `90000 JPY`. Tiền báo cáo V1: `2665.00 USD`. Định dạng không tạo tỷ giá và chia 1000 chỉ đổi scale; không làm ba đơn vị thành một. Có thể đặt tên `Doanh thu tiền chứng từ — theo mã tiền` và `Doanh thu quy đổi USD — EDU_FIXED_20270131_V1`. Giữ mã tiền đi kèm giá trị và không cộng hai measure này với nhau.

**Bài 2.** Hai dòng JPY đóng góp `650 - 65 = 585 USD`. Nguồn có 6 dòng, kết quả join chỉ 4; `2080 + 585 = 2665`. Tiêu chí mẫu: Given sáu dòng và rate JPY thiếu, When tính USD/V1, Then ghi 2 dòng lỗi và không công bố tổng mới đầy đủ. 2080 chỉ có thể là số chẩn đoán cho phần đã xử lý, không phải tổng chính thức sáu dòng.

**Bài 3.** Có 8 dòng nguồn, 6 dòng identity/converted thành công, 2 dòng thiếu rate; tỷ lệ theo số dòng là `6/8 = 75%`, không phải 100%. Contract đòi một kết quả hợp lệ cho từng khóa, nên tổng triệt tiêu không miễn lỗi. Đường tiền nguồn có thêm nhóm `GBP 0` với 2 dòng; không được làm người xem tin rằng hai dòng không tồn tại. Khi chính sách không cho công bố kết quả thiếu, tổng USD mới bị chặn dù con số phần đã xử lý tình cờ bằng baseline.

**Bài 4.** Đóng góp EUR bị tính hai lần là `2 × (1100 - 220) = 1760 USD`; cộng `1200 + 585` được `3545 USD`. Có 8 dòng đích thay vì 6. Kiểm tra mỗi khóa có đúng một kết quả; đối chiếu số dòng/khóa và tổng theo tiền nguồn trước/sau join. Tất cả dòng có thể vẫn mang USD nên kiểm tra mã tiền đích không phát hiện được duplicate.

**Bài 5.** U1000 có R01–R03: `800 EUR`, `500 USD`, đích `1380 USD`. UALL có R01–R06: `800 EUR`, `1200 USD`, `90000 JPY`, đích `2665 USD`. Khi U1000 export, chỉ có ba khóa đúng quyền, mã tiền và measure rõ ràng; tổng đích 1380 USD. Không mặc định cho xem tổng 2665 rồi giấu chi tiết: đó là tổng ngoài phạm vi quyền của contract. Nếu tổ chức có chính sách công bố tổng riêng, phải thiết kế/duyệt mô hình công bố đó, không tự thêm ngoại lệ để chữa khác tổng.

**Bài 6.** JPY: `100000 × 0.0067 = 670`, `-10000 × 0.0067 = -67`, đóng góp `603 USD`. Tổng `880 + 1200 + 603 = 2683 USD`, tăng `18 USD` so với V1. Lưu snapshot và các khóa nguồn không đổi; chính sách/rate version V2 và V1; ngày quy đổi, chiều/hệ số rate và quy tắc làm tròn; kết quả từng dòng. Ba tổng tiền nguồn giữ nguyên, nên đây không phải thêm doanh thu nguồn trong fixture.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một cột DECIMAL có tên Amount chưa đủ để tính tổng tiền an toàn?
2. Gắn `@Semantics.amount.currencyCode` hoặc semantic type tiền có tự chuyển EUR sang USD không?
3. Khi nào có thể cộng tổng riêng từng mã tiền rồi quy đổi thay vì quy đổi từng dòng? Cần kiểm tra điều kiện nào?
4. Tại sao tập dữ liệu USD và NULL có thể lọt qua một kiểm tra COUNT DISTINCT đơn lẻ?
5. Phân biệt tập không có dòng với tập có các giao dịch tổng bằng 0.
6. Tại sao tiền nguồn USD 1200 không mâu thuẫn với tiền báo cáo USD 2665 trong fixture?
7. Tổng USD đúng có đủ chứng minh nguồn đầy đủ, không duplicate và đúng quyền không?
8. Nếu conversion fail, vì sao không nên mặc định amount đích bằng 0?

<details>
<summary>Mở gợi ý trả lời tự kiểm tra</summary>

1. Cần mã tiền, vai trò measure, đơn vị/biểu diễn, phạm vi, cấp hạt và quy tắc dấu. Số học đúng trên cột không có nghĩa là phép đo đúng.
2. Không. Metadata liên kết amount với mã tiền để diễn giải/xử lý; chuyển đổi cần phép tính và đầu vào chính sách phù hợp.
3. Chỉ khi chứng minh các điều kiện cho kết quả tương đương: cùng chính sách, rate/hệ số và các chiều chọn rate trong nhóm, cấp tính được chấp nhận, không khác làm tròn hay xử lý lỗi. Không suy từ fixture rate cố định thành quy tắc chung.
4. COUNT DISTINCT thường không tính NULL. Phải kiểm tra thiếu/invalid độc lập trước khi xác nhận một currency duy nhất.
5. Tập rỗng không có chứng từ quan sát trong phạm vi; tổng 0 có thể có nhiều dòng âm/dương cần truy vết. Không đổi cả hai thành một trạng thái không phân biệt.
6. 1200 là tiền chứng từ chỉ của R03/R04; 2665 là sáu dòng sau quy đổi V1. Cùng nhãn USD không làm chúng có cùng phạm vi.
7. Không. Dòng triệt tiêu, nhân bản, sai currency role hoặc quyền ngoài phạm vi có thể bị tổng che khuất. Cần tập khóa, số dòng, trạng thái và phạm vi quyền.
8. 0 là một giá trị nghiệp vụ hợp lệ; dùng nó thay lỗi khiến tổng thiếu trông đầy đủ. Giữ trạng thái lỗi và áp chính sách công bố thay vì bịa số.

</details>

## Checklist nghiệm thu

- [ ] Tên và định nghĩa measure phân biệt tiền nguồn, tiền công ty và tiền báo cáo khi cùng hiện diện.
- [ ] Mỗi amount được ghép đúng currency; không chỉ có nhãn tiền cố định ở giao diện.
- [ ] Giá trị nguồn đã được hiểu đúng về dấu, độ chính xác và biểu diễn tiền.
- [ ] Đường tiền nguồn không tạo grand total qua nhiều mã tiền chưa quy đổi.
- [ ] Đường tiền đích chốt chính sách, ngày, rate version và quy tắc làm tròn.
- [ ] Dòng thiếu currency, amount hoặc rate có trạng thái và cách xử lý rõ ràng.
- [ ] Không có mặc định rate=1/amount=0 để che lỗi; identity được nhận diện riêng.
- [ ] Một khóa nguồn chỉ có đúng một kết quả cho mỗi measure/chính sách được chọn.
- [ ] Giữ được các dòng âm, dòng 0 và cặp triệt tiêu phục vụ kiểm chứng.
- [ ] Tổng và chi tiết cùng quyền, snapshot và ngữ cảnh đo lường.
- [ ] Thêm/bỏ chiều Currency hoặc đổi filter không để nhãn tiền cũ gắn lên số mới sai nghĩa.
- [ ] Export giữ amount, currency và đủ thông tin để không cộng nhầm.
- [ ] Bằng chứng nêu rõ phần tính toán mẫu và phần đã chạy runtime trên SAP.
- [ ] Khi cập nhật lỗi, người dùng biết mốc số liệu đang xem và không nhầm tổng thiếu với tổng mới đầy đủ.

## Tài liệu tham khảo

Các tài liệu SAP dưới đây hỗ trợ nguyên lý và điểm cấu hình sản phẩm. Luôn chọn đúng edition, release, loại mô hình và kênh kết nối của hệ thống đang triển khai. Fixture và chính sách V1/V2 là thiết kế độc lập của bài.

1. [SAP Help — ABAP CDS: Amount Fields](https://help.sap.com/docs/abap-cloud/abap-keyword/ABENCDS_AMOUNT_FIELD.html): quan hệ amount–currency, kiểu dữ liệu và các lưu ý biểu diễn; không đồng nhất cast/metadata với quy đổi ngoại tệ.
2. [SAP Help — Annotating Aggregate Functions in CDS, ABAP RAP](https://help.sap.com/docs/abap-cloud/abap-rap/annotating-aggregate-functions-in-cds?locale=en-US): ví dụ annotation và nhóm theo tiền trong phạm vi phân tích RAP được mô tả; không suy thành hành vi của mọi SQL client.
3. [SAP Help — Specify Semantic Types for Measures and Attributes, SAP Datasphere](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/f7272c0e8be34ce782d04304580c0243.html): thiết lập measure tiền và thuộc tính mã tiền liên quan.
4. [SAP Help — Learn About Currency Conversion Tables, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html): tiền nguồn/đích, ngày hiệu lực và các chiều chọn tỷ giá.
5. [SAP Help — Work with Currencies in a Standard Model, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/92cab98504dc479fb19740a2715241bd.html): tiền của base measure, bảng tỷ giá, date dimension và measure quy đổi trong loại mô hình tương ứng.
6. [SAP Help — Learn About Preconverted Currency Data, SAP Analytics Cloud](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/fe39568a750e4ef38bf43065ff403ce8.html): trường hợp dùng dữ liệu đã quy đổi từ nguồn thay vì tự quy đổi lại.
7. [SAP Help — Currency Aggregation, SAP BW/4HANA](https://help.sap.com/docs/SAP_BW4HANA/107a6e8a38b74ede94c833ca3b7b6f51/2ac84bfd71904bdb899d59322f13b18e.html): quy tắc xử lý currency/unit trong aggregation và sự khác biệt theo loại tổng hợp.
