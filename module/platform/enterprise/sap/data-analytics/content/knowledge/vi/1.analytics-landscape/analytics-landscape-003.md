# Vẽ đường đi từ chứng từ SAP đến số liệu báo cáo

> Một ô số trên báo cáo chỉ đáng tin khi có thể giải thích nó lấy từ chứng từ nào, qua quy tắc nào, ở thời điểm nào và trong phạm vi quyền nào. Đường đi dữ liệu không chỉ là danh sách tên hệ thống: phải chỉ rõ khóa truy vết, mức chi tiết, phép biến đổi và bằng chứng đối chiếu tại từng chặng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Vẽ đường đi xuôi từ chứng từ SAP tới một chỉ tiêu và đường truy ngược từ chỉ tiêu về tập dòng nguồn.
- Phân biệt chứng từ nghiệp vụ, dòng hạch toán, tập dữ liệu trích xuất, mô hình phân tích và ô báo cáo.
- Ghi rõ mức chi tiết, khóa nguồn, tiền tệ, dấu, bộ lọc và thời điểm dữ liệu ở mỗi chặng.
- Phát hiện nơi làm mất hoặc nhân đôi giá trị bằng đối chiếu số dòng, khóa và tổng kiểm soát.
- Giải thích vì sao chứng từ đảo, dữ liệu đến muộn và phân quyền khiến hai màn hình có số khác nhau mà chưa đủ cơ sở kết luận lỗi.

## 1. Hồ sơ truy vết cần bàn giao

Sản phẩm của bài là **một hồ sơ truy vết cho một chỉ tiêu**, gồm sơ đồ đường đi, bảng ánh xạ và một ví dụ đối chiếu có chứng từ gốc. Hồ sơ phải trả lời được câu hỏi thực tế: “Báo cáo doanh thu này đang hiện 135 triệu VND; những dòng nào tạo ra số đó, vì sao không phải 150 triệu?”

Các tên đối tượng bắt đầu bằng `EX_` hoặc kết thúc bằng `_EXAMPLE` trong bài là tên minh họa, không phải CDS view, bảng hay nội dung chuẩn do SAP cung cấp. Dữ liệu, mã công ty, số chứng từ và thời điểm trong tình huống đều giả định.

## 2. Đi từ câu hỏi nghiệp vụ, không đi từ danh sách công nghệ

### 2.1. Chốt ý nghĩa của ô số trước khi vẽ

Giả sử yêu cầu là “doanh thu tháng 11 theo công ty”. Cụm từ này còn thiếu nhiều quyết định:

| Cần xác định | Ví dụ quyết định của bài | Nếu bỏ qua |
|---|---|---|
| Sự kiện được đo | Doanh thu đã hạch toán vào nhóm tài khoản doanh thu được phê duyệt | Dễ trộn đơn hàng, giao hàng, hóa đơn và doanh thu kế toán |
| Đơn vị tổ chức | Company code VN10 | Hai người có thể đang xem hai phạm vi công ty khác nhau |
| Cơ sở thời gian | Posting date thuộc tháng 11/2026 | Dùng ngày hóa đơn hoặc ngày nạp dữ liệu sẽ ra tập khác |
| Sổ | Ledger 0L trong tình huống này | Cộng nhiều ledger có thể cộng nhiều cơ sở định giá |
| Tiền tệ | Amount in company code currency; VND | Cộng giá trị khác loại tiền tạo tổng vô nghĩa |
| Cách biểu diễn dấu | Doanh thu thuần hiển thị dương; dòng đảo làm giảm doanh thu | Đảo dấu ở hai tầng làm báo cáo sai hướng |
| Thời điểm đầy đủ | Dữ liệu nguồn được xác nhận tới mốc kiểm soát của lần nạp | Giờ mở story không nói lên độ mới của bản sao |
| Quyền đọc | Nhóm người dùng được phép xem toàn VN10 | Tổng cá nhân có thể nhỏ hơn tổng đối chiếu của chủ dữ liệu |

“Doanh thu” không đồng nghĩa “tiền đã thu”. Chứng từ thanh toán có thể thay đổi công nợ nhưng không tạo thêm doanh thu của hóa đơn đã ghi nhận. Tương tự, doanh số đặt hàng và doanh thu đã ghi sổ phục vụ hai câu hỏi khác nhau. Trên sơ đồ, hãy đặt tên sự kiện được đo thay vì ghi chung “dữ liệu bán hàng”.

### 2.2. Viết một hợp đồng chỉ tiêu ngắn

Ví dụ hợp đồng dùng trong toàn bài:

```text
Chỉ tiêu: Doanh thu thuần đã hạch toán
Phạm vi: company code VN10, ledger 0L
Thời gian nghiệp vụ: posting date 01/11/2026 đến hết 30/11/2026
Nguồn giá trị: các dòng hạch toán thuộc nhóm tài khoản doanh thu đã thống nhất
Tiền tệ: VND, theo số tiền ở company code currency
Dấu nguồn minh họa: Có âm, Nợ dương
Công thức hiển thị: -SUM(signed_revenue_amount)
Chứng từ đảo: được tính theo tác động của dòng đảo trong kỳ đã chọn
Đối chiếu: cùng bộ lọc, cùng tiền tệ, cùng mốc dữ liệu và cùng phạm vi quyền
```

Quy ước dấu trên là giả định của **tập nguồn đã chuẩn hóa trong bài**, không phải lời khẳng định mọi giao diện SAP đều xuất dấu như vậy. Khi làm thật, kiểm tra mô tả trường, dữ liệu mẫu và cờ Nợ/Có của chính đối tượng được sử dụng.

## 3. Bản đồ có hai lớp: nghiệp vụ và dữ liệu

### 3.1. Lớp nghiệp vụ: sự kiện nào sinh ra bằng chứng nào?

Một luồng Order-to-Cash có thể có đơn hàng, giao hàng, hóa đơn bán hàng, chứng từ kế toán và thanh toán. Không phải cứ có đơn hàng là có doanh thu đã hạch toán. Không phải số hóa đơn bán hàng cũng chính là số chứng từ kế toán.

Trong phạm vi báo cáo kế toán, cần tìm quan hệ từ chứng từ nghiệp vụ sang chứng từ hạch toán và các dòng được dùng để tính chỉ tiêu. Quan hệ thực tế phụ thuộc quy trình, cấu hình và đối tượng dữ liệu được chọn; không giả định mọi quan hệ là một-một.

SAP S/4HANA sử dụng Universal Journal, có tên bảng kỹ thuật ACDOCA, làm nền tảng lưu trữ dòng cho các nội dung kế toán được tích hợp. Khi tìm bằng chứng nghiệp vụ, có thể bắt đầu từ ứng dụng xem chứng từ hoặc dòng sổ cái phù hợp quyền đã cấp. Điều đó **không** có nghĩa người xây báo cáo phải đọc trực tiếp ACDOCA hay dùng nó như một giao diện trích xuất ổn định. Xem [Recording Transactions in the General Ledger của SAP Learning](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/recording-transactions-in-the-general-ledger_cb39e0fb-32b2-4950-83d4-f26ee2631535).

### 3.2. Lớp dữ liệu: số đi qua đâu và thay đổi thế nào?

Sơ đồ dưới đây chọn **một nhánh minh họa** có nạp dữ liệu vào Datasphere và dùng SAC để trình bày. Đây không phải kiến trúc bắt buộc cho mọi khách hàng SAP.

```mermaid
flowchart LR
    A[Chứng từ nghiệp vụ] -->|Tham chiếu nghiệp vụ| B[Chứng từ và dòng hạch toán]
    B -->|Đối tượng nguồn phù hợp| C[CDS hoặc giao diện trích xuất]
    C -->|Lần nạp có mốc kiểm soát| D[Dữ liệu nhận tại Datasphere]
    D -->|Chuẩn hóa và ánh xạ| E[Fact doanh thu và dimension]
    E -->|Measure và quy tắc tổng hợp| F[Analytic Model]
    F -->|Truy vấn theo quyền và bộ lọc| G[Story SAC]
    G --> H[Ô doanh thu theo công ty và kỳ]
    H -. Truy ngược tập đóng góp .-> E
    E -. Giữ khóa và bằng chứng nạp .-> B
```

Các lựa chọn khác cần được vẽ thành nhánh riêng nếu thực sự tồn tại:

- Phân tích nhúng trong S/4HANA có thể tiêu thụ nội dung phân tích tại nguồn mà không qua kho sao chép ở Datasphere.
- Khi doanh nghiệp đã có BW/4HANA, có thể có đường trích xuất, biến đổi, lưu trữ và query BW trước khi SAC tiêu thụ.
- Với sản phẩm dữ liệu được cung cấp qua SAP Business Data Cloud, phải ghi rõ sản phẩm, nhà cung cấp, phiên bản, phạm vi và đích tiêu thụ thực tế. Không tự thêm BDC vào giữa mọi mũi tên chỉ vì đó là một sản phẩm trong landscape.
- Một story có thể dùng nhiều nguồn. Khi đó mỗi chỉ tiêu cần bản đồ nguồn riêng; không suy nguồn của toàn story từ một biểu đồ mẫu.

Một CDS view được dùng cho phân tích không mặc nhiên phù hợp cho mọi cách trích xuất. SAP cung cấp tài liệu về CDS phục vụ extraction và các khả năng được hỗ trợ; cơ chế delta cũng phải được kiểm tra cho đúng view, phiên bản và đường kết nối. Tham khảo [Data Extraction for Analytics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/30c3635b37484e7486b851a67effc874.html) và [CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html). Chưa xác minh được thì ghi “chưa xác minh”, không vẽ mũi tên delta như một sự thật đã có.

## 4. Giữ mức chi tiết và khóa để truy ngược được

### 4.1. Mức chi tiết là “một dòng đại diện cho điều gì?”

Trả lời bằng một câu rõ ràng, không chỉ liệt kê cột:

- Ở nguồn: một dòng hạch toán doanh thu của một chứng từ, trong một ledger và company code xác định.
- Ở fact: một dòng nguồn sau chuẩn hóa dấu và bổ sung thuộc tính, không bị nhân bản do join.
- Ở mô hình phân tích: một giá trị doanh thu tổng hợp theo các chiều truy vấn đang chọn.
- Ở ô báo cáo: tổng doanh thu của VN10 trong kỳ 11/2026, trong phạm vi người xem.

Số dòng giảm khi tổng hợp là bình thường. Nhưng từ 6 dòng nguồn xuống 1 dòng báo cáo, phải còn cách xác định lại **tập 6 dòng đóng góp** qua dữ liệu chi tiết hoặc bằng chứng đối chiếu được quản lý. Không cần nhét mọi số chứng từ vào dimension hiển thị của mọi báo cáo, nhưng cũng không được loại bỏ hết khóa khỏi mọi tầng lưu trữ rồi hứa sẽ truy vết sau.

### 4.2. Số chứng từ đứng một mình thường không đủ

Trong hồ sơ, xác định khóa theo metadata của đối tượng thật. Một khóa truy vết kế toán minh họa có thể gồm:

```text
source_system + source_tenant_or_client
+ ledger + company_code + fiscal_year
+ journal_entry + line_item
```

Đây là khóa logic minh họa, không phải khai báo khóa vật lý dùng chung cho mọi bảng hoặc CDS. Có đối tượng đã lọc cố định ledger, có đối tượng có thêm khóa, có đầu ra đã tổng hợp và không còn line item. Nếu nhận dữ liệu từ nhiều hệ thống hoặc nhiều tenant, bỏ phần định danh nguồn có thể làm hai chứng từ khác nhau trông như bản ghi trùng.

Giữ riêng:

1. **Khóa nhận diện bản ghi nghiệp vụ**: để biết đây là dòng nào.
2. **Khóa quan hệ chứng từ**: để biết dòng này liên quan hóa đơn, chứng từ đảo hoặc đối tượng khác nào.
3. **Thông tin lần nhận dữ liệu**: mã batch/request, thời điểm nhận và mốc hoàn tất được công cụ cung cấp.

Mã batch không thay thế khóa nghiệp vụ. Nếu cùng dòng được nhận lại trong hai lần nạp, cộng tất cả bản nhận mà không áp dụng quy tắc cập nhật của luồng sẽ làm tăng giả số liệu.

### 4.3. Bảng ánh xạ phải mô tả cả phép biến đổi

| Trường/khái niệm báo cáo | Đầu vào cần truy | Quy tắc minh họa | Bằng chứng cần lưu |
|---|---|---|---|
| Company | Company code nguồn | Không đổi VN10 thành tên công ty rồi bỏ mã | Mã, tên, mapping đang hiệu lực |
| Kỳ báo cáo | Posting date và lịch kỳ áp dụng | Chọn tháng theo hợp đồng; không dùng load date | Bộ lọc và phiên bản lịch nếu có |
| Doanh thu | Signed amount và tài khoản nguồn | Lọc nhóm doanh thu, sau đó nhân -1 đúng một lần | Nhóm tài khoản, công thức, mẫu Nợ/Có |
| Currency | Mã tiền gắn với trường amount được chọn | Giữ VND; không gán nhãn VND cho trường tiền khác | Loại amount và mã tiền tương ứng |
| Profit center | Mã profit center và dimension được duyệt | Join theo khóa đủ, ngôn ngữ/thời hạn nếu cần | Điều kiện join và số dòng trước/sau |
| Chứng từ đóng góp | Khóa dòng nguồn | Giữ ở tầng chi tiết hoặc bảng truy vết | Khóa đầy đủ, đường truy cập theo quyền |
| Độ mới | Mốc nguồn và trạng thái nạp | Phân biệt thời điểm truy vấn với thời điểm đủ dữ liệu | Request/batch và trạng thái hoàn tất |

Nếu quy tắc chuyển đổi tiền tệ được thêm vào, hồ sơ phải bổ sung tiền nguồn, tiền đích, loại tỷ giá, ngày tỷ giá, nguồn tỷ giá và quy tắc làm tròn. “Đã quy đổi” không đủ để giải thích chênh lệch.

## 5. Sản phẩm mẫu: hồ sơ truy vết từ 150 triệu xuống 135 triệu

### 5.1. Bối cảnh và các dòng được đưa vào báo cáo

Công ty giả định VN10 bán hai hạng mục. Hóa đơn ban đầu ghi nhận doanh thu 150 triệu VND. Sau đó phát hiện giá sai; nghiệp vụ đảo chứng từ ban đầu và phát hành chứng từ thay thế có doanh thu 135 triệu VND. Cả ba chứng từ đều có posting date thuộc tháng 11/2026 và nằm trong ledger 0L.

Bảng dưới **chỉ liệt kê các dòng doanh thu** trong đầu vào chỉ tiêu. Không phải toàn bộ bút toán của từng chứng từ. Đơn vị số tiền là **triệu VND** để dễ đọc.

| Khóa rút gọn | Loại tác động | Signed amount nguồn | Đóng góp vào doanh thu hiển thị |
|---|---|---:|---:|
| JE100 / dòng 010 | Doanh thu ban đầu, hạng mục A | -100 | +100 |
| JE100 / dòng 020 | Doanh thu ban đầu, hạng mục B | -50 | +50 |
| JE101 / dòng 010 | Đảo doanh thu hạng mục A | +100 | -100 |
| JE101 / dòng 020 | Đảo doanh thu hạng mục B | +50 | -50 |
| JE102 / dòng 010 | Doanh thu thay thế, hạng mục A | -90 | +90 |
| JE102 / dòng 020 | Doanh thu thay thế, hạng mục B | -45 | +45 |
| **Tổng** | **6 dòng, 3 chứng từ** | **-135** | **+135** |

Mỗi khóa rút gọn còn gắn với source system, tenant/client nếu có, ledger 0L, company code VN10 và năm tài chính 2026. Không dùng JE100 đơn lẻ làm khóa trong thiết kế thật.

Phép đối chiếu:

```text
Doanh thu ban đầu       = 100 + 50 = 150 triệu VND
Tác động đảo            = -100 - 50 = -150 triệu VND
Doanh thu thay thế      = 90 + 45 = 135 triệu VND
Doanh thu thuần trong kỳ = 150 - 150 + 135 = 135 triệu VND
```

Nếu cộng toàn bộ dòng của một chứng từ cân bằng, tổng Nợ/Có có thể bằng 0. Số 0 đó không phải doanh thu. Ngược lại, lấy tổng phải thu có thuế cũng không phải doanh thu thuần. Đối chiếu phải sử dụng đúng nhóm dòng tạo measure, không dùng tổng bất kỳ có sẵn trên màn hình.

### 5.2. Truy vết xuôi từng chặng

| Chặng | Mức chi tiết | Kết quả mong đợi cho tập kiểm soát | Điểm kiểm tra |
|---|---|---|---|
| Ứng dụng nguồn được phép | Dòng hạch toán | 6 dòng doanh thu; tổng signed = -135 | Bộ lọc company, ledger, posting date, currency |
| Đầu ra extraction | Dòng mà view/giao diện thực sự cung cấp | Đủ tác động của JE100, JE101, JE102 | Khóa, phạm vi view, cơ chế thay đổi |
| Tập hiện hành sau nạp | Mỗi khóa nguồn có trạng thái hiện hành đúng | 6 khóa duy nhất; -135 | Không cộng chồng lần nhận lại |
| Fact đã bổ sung dimension | Vẫn là dòng fact tương ứng | Không nhân 6 thành 12 vì bảng tên | Điều kiện join, khóa dimension, ngôn ngữ |
| Measure mô hình | Doanh thu theo chiều truy vấn | +135 sau chuẩn hóa dấu | Công thức không đảo dấu lần hai |
| Ô SAC | VN10, tháng 11/2026, VND | 135 triệu VND | Bộ lọc story/page/widget và đơn vị hiển thị |

Hai điểm quan trọng:

- Không bắt buộc raw delta chứa đúng 6 dòng thông điệp. Một luồng có thể mang ảnh trước/sau hoặc những bản cập nhật theo cơ chế riêng. Con số 6 ở đây là số **dòng nghiệp vụ hiện hành** sau áp dụng đúng cơ chế nạp, không phải giả định về số message vận chuyển.
- Một object lineage graph cho biết các đối tượng phụ thuộc nhau; nó không tự chứng minh tài khoản đã lọc đúng hay doanh thu đã đảo dấu đúng. Trong Datasphere có công cụ [Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html). Dùng công cụ để xác định đường phụ thuộc, sau đó gắn thêm mapping nghiệp vụ và kết quả đối chiếu vào các cạnh của sơ đồ.

### 5.3. Chênh lệch do thời điểm, không phải do công thức

Giả định nguồn đã có JE100 lúc 08:00. Lần nạp đã hoàn tất tới mốc đó đưa hai dòng doanh thu ban đầu sang kho. Lúc 08:10, JE101 và JE102 được hạch toán; lần nạp tiếp theo chưa hoàn tất.

| Lúc kiểm tra | Trạng thái nguồn | Tập dữ liệu trong kho đang phục vụ báo cáo | Số nguồn hiện tại | Số báo cáo |
|---|---|---|---:|---:|
| 08:05 | Mới có JE100 | Đủ JE100 | 150 | 150 |
| 08:12 | Đã có cả ba chứng từ | Vẫn mới có JE100 | 135 | 150 |
| 08:20 | Đã có cả ba chứng từ | Lần nạp mới hoàn tất, đủ ba chứng từ | 135 | 135 |

Đơn vị vẫn là triệu VND. Chênh lệch 15 tại 08:12 chưa chứng minh tính sai doanh thu. Trước tiên đối chiếu nguồn theo cùng mốc dữ liệu hoặc xác nhận phần giao dịch nằm sau mốc hoàn tất của kho.

Không khắc phục bằng cách sửa tay 150 thành 135 trên story. Cần xác nhận luồng đã nhận đủ hai chứng từ mới, trạng thái nạp thành công và tập dữ liệu hiện hành đã được cập nhật đúng. Nếu nguồn không hỗ trợ tái dựng snapshot lịch sử theo mốc này, dùng tập kiểm soát đã chụp có quản lý hoặc cửa sổ đối chiếu thống nhất; không tuyên bố đã “so cùng thời điểm” chỉ vì hai màn hình được mở cùng phút.

### 5.4. Một phép join làm số tăng gấp đôi

Giả sử dimension tên profit center chứa hai bản ghi cho cùng mã, một tiếng Việt và một tiếng Anh. Fact chỉ join bằng mã profit center; mỗi dòng fact ghép được với hai dòng tên.

```text
Trước join: 6 dòng fact, 6 khóa nguồn duy nhất, doanh thu 135
Sau join sai: 12 dòng, vẫn chỉ 6 khóa nguồn duy nhất, doanh thu 270
```

Cách xử lý không phải thêm `DISTINCT` một cách máy móc. Hai dòng doanh thu hợp lệ có thể cùng số tiền nhưng khác khóa. Phải sửa điều kiện join hoặc thiết kế dimension: chọn đúng ngôn ngữ, khóa tổ chức liên quan và điều kiện hiệu lực nếu đối tượng có thời hạn. Sau sửa, kiểm tra lại cả bản ghi không tìm thấy dimension và số dòng bị nhân bản.

### 5.5. Ngoại lệ: chứng từ đảo sang kỳ sau

Nếu JE100 nằm tháng 11 nhưng JE101 và JE102 có posting date tháng 12, hợp đồng chỉ tiêu theo posting date cho kết quả khác:

- Tháng 11: 150 triệu VND.
- Tháng 12: -150 + 135 = -15 triệu VND cho riêng nhóm giao dịch này.
- Gộp hai tháng: 135 triệu VND.

Không được âm thầm xóa JE100 khỏi tháng 11 để buộc số tháng 11 thành 135. Một báo cáo “giá trị cuối cùng của hóa đơn sau điều chỉnh” có thể có quy tắc khác, nhưng đó là chỉ tiêu khác và phải được đặt tên, phê duyệt, truy vết riêng. Cũng cần phân biệt cơ chế đảo thông thường với các cơ chế biểu diễn đảo khác của hệ thống; dựa vào tác động được đầu vào cung cấp, không tự suy từ mô tả có chữ “cancel”.

### 5.6. Hồ sơ truy vết đã điền và quyết định thiết kế

Bảng sau là phần kết luận bàn giao **đã điền cho tình huống giả định**, đi cùng sơ đồ ở mục 3, bảng ánh xạ ở mục 4 và bằng chứng sáu dòng ở mục 5.1. Các tên `EX_` vẫn chỉ là tên logic minh họa; khi triển khai phải thay bằng tên đối tượng thực tế đã xác minh, không coi bảng này là hồ sơ cấu hình của một tenant thật.

| Trường của hồ sơ `EX_TRACE_REV_2026_11` | Nội dung đã chốt trong ví dụ |
|---|---|
| Người chịu trách nhiệm nghiệp vụ | Vai trò kế toán tổng hợp VN10 xác nhận tập tài khoản doanh thu và posting date; vai trò phụ trách dữ liệu xác nhận lần nạp |
| Chỉ tiêu và phạm vi | Doanh thu thuần đã hạch toán; VN10, ledger 0L, posting date tháng 11/2026, VND |
| Bằng chứng nguồn | JE100/010, JE100/020, JE101/010, JE101/020, JE102/010, JE102/020; mỗi khóa bổ sung đầy đủ định danh nguồn, ledger, công ty và năm như mục 4.2 |
| Đường biến đổi | Đầu vào extraction phù hợp → tập hiện hành sáu khóa → fact có dimension không nhân dòng → `-SUM(signed_revenue_amount)` → ô SAC |
| Mốc đối chiếu được chọn | Sau lần nạp hoàn tất tại 08:20 trong bảng giả định, không dùng bản sao tại 08:12 để kết luận công thức sai |
| Kết quả định lượng | Nguồn và fact có sáu khóa, signed total -135; measure và ô SAC đều +135 triệu VND |
| Kiểm tra quan hệ | Dimension không làm tăng số dòng fact; nếu thành 12 dòng/270 triệu thì không đạt, dù luồng nạp báo thành công |
| Kiểm tra nhận lại dữ liệu | Áp dụng lại cùng phạm vi nguồn theo đúng cơ chế đã chọn phải giữ sáu khóa hiện hành và 135 triệu; không nối thêm một bản sao để thành 270 |
| Kiểm tra quyền | Người được phép xem toàn VN10 truy được sáu dòng; người không có quyền VN10 không được nhận chi tiết hay tổng VN10; bằng chứng kiểm thử do người có thẩm quyền xác nhận |
| Ngoại lệ đã chốt | Nếu đảo/thay thế ở tháng 12, báo cáo theo posting date phải giữ tháng 11=150, tháng 12=-15; thay đổi yêu cầu gán kỳ cần một định nghĩa chỉ tiêu riêng |
| Điều kiện chấp nhận | Chỉ chấp nhận khi các điểm kiểm soát cùng đúng về khóa, số dòng, tổng, mốc dữ liệu và quyền; không chỉ nhìn ô tổng 135 |

Ba quyết định thiết kế cần được giải thích trong buổi bàn giao:

1. **Giữ fact theo dòng hạch toán, không theo header hóa đơn.** Sáu dòng vừa cho phép đối chiếu tác động đảo vừa tránh nhân giá trị header khi hóa đơn có nhiều item; chỉ tổng hợp sau khi đã xác nhận grain.
2. **Chuẩn hóa dấu tại một chặng xác định và giữ signed amount để kiểm chứng.** Người xem nhận doanh thu dương nhưng vẫn truy lại được tổng nguồn -135; không phải đoán widget đã đổi dấu lần nữa hay chưa.
3. **Gắn kết quả với mốc hoàn tất và phạm vi quyền.** Số 150 tại 08:12 có thể là bản sao chưa cập nhật, còn một tài khoản không được xem VN10 không có nghĩa vụ thấy tổng 135; hồ sơ phải giải thích được cả hai thay vì chỉnh số hoặc mở rộng quyền.

## 6. Đọc ngược một ô số mà không đoán mò

Khi nhận phản ánh “story lệch 15 triệu”, đi từ đích về nguồn theo thứ tự:

1. **Chụp ngữ cảnh truy vấn**: model nào, measure nào, biến và bộ lọc nào, kỳ nào, đơn vị hiển thị nào, người dùng/nhóm quyền nào, thời điểm nào. Không cần đưa dữ liệu nhạy cảm vào ảnh chụp hay ticket.
2. **Xác nhận 135 hay 150 là số đúng theo hợp đồng**: đang so doanh thu thuần, giá trị hóa đơn có thuế, số dư phải thu hay tiền thu?
3. **Kiểm tra kết quả tại mô hình** với cùng ngữ cảnh được phép. Nếu mô hình đúng nhưng widget sai, xem công thức cục bộ, bộ lọc và scale hiển thị của widget.
4. **Lấy tập dòng fact đóng góp**, chưa join thêm những dimension không cần thiết. Kiểm tra khóa, số dòng và tổng theo company/currency/ledger.
5. **So với tầng nhận dữ liệu** để tìm quy tắc đầu tiên làm chênh: lọc, join, đổi dấu, chuyển tiền, ánh xạ tài khoản hoặc nạp lặp.
6. **Đối chiếu nguồn theo cùng phạm vi và mốc dữ liệu**. Dùng ứng dụng hoặc query nguồn được phép, không mở rộng quyền truy cập chỉ để làm hai tổng giống nhau.
7. **Ghi kết luận có bằng chứng**: chặng đầu tiên xuất hiện chênh lệch, khóa hoặc nhóm giao dịch liên quan, quy tắc gây chênh, người chịu trách nhiệm và kiểm thử sau sửa.

Một kết luận tốt:

> Tập nguồn có 6 dòng doanh thu, 6 khóa duy nhất, tổng 135 triệu VND. Sau join dimension tên, đầu ra có 12 dòng nhưng vẫn 6 khóa; tổng thành 270 triệu. Join chưa ràng buộc ngôn ngữ. Sau sửa, đầu ra còn 6 dòng và 135 triệu; các dimension không tìm thấy được giữ để xử lý ngoại lệ thay vì bị loại khỏi doanh thu.

Một kết luận chưa đủ:

> Datasphere bị sai; dữ liệu SAP đúng.

### Truy vấn kiểm soát minh họa

Đoạn SQL dưới mô tả cách suy nghĩ trên **view logic giả định đã chuẩn hóa**. Không thực thi trực tiếp trên hệ thống SAP; phải ánh xạ trường, khóa, phạm vi và cú pháp theo nền tảng thật.

```sql
-- EX_REV_LINE_EXAMPLE là tên giả định, không phải SAP-delivered view.
-- signed_revenue_amount có quy ước Nợ dương / Có âm của tình huống.
SELECT
    company_code,
    currency_code,
    COUNT(*) AS fact_row_count,
    SUM(signed_revenue_amount) AS source_signed_total,
    -SUM(signed_revenue_amount) AS displayed_revenue
FROM EX_REV_LINE_EXAMPLE
WHERE ledger = '0L'
  AND company_code = 'VN10'
  AND posting_date >= DATE '2026-11-01'
  AND posting_date < DATE '2026-12-01'
GROUP BY company_code, currency_code;
```

Tập đầu vào của ví dụ đã chỉ chứa dòng doanh thu, ở một source system/tenant và trong một snapshot kiểm soát xác định. Nếu đầu vào rộng hơn, phải thêm các điều kiện tương ứng. Cột `fact_row_count` giúp phát hiện thay đổi cấu trúc; nó không tự chứng minh dữ liệu đầy đủ. Kiểm tra trùng phải group theo **toàn bộ khóa nguồn** của đối tượng thực tế, không group theo amount và tên công ty.

## 7. Thời gian, tổng hợp và quyền đều thuộc đường đi dữ liệu

### 7.1. Có ba loại “giờ” cần tách

- **Thời gian nghiệp vụ**: posting date, ngày hóa đơn hoặc kỳ tài chính được hợp đồng chỉ tiêu chọn.
- **Thời gian dữ liệu được nhận và sẵn sàng**: mốc mà luồng nạp đã hoàn tất nhất quán theo cơ chế của nó.
- **Thời gian người xem truy vấn/làm mới**: lúc story gửi yêu cầu hoặc vẽ lại kết quả.

SAC có các loại kết nối live và import. Với import model, dữ liệu được nhận vào model; với live model, model truy cập dữ liệu tại nguồn kết nối thay vì chứa bản dữ liệu nhập đó. Nguồn kết nối live có thể chính là một tầng đã sao chép trước đó. Vì vậy “SAC live” không bảo đảm chứng từ vừa hạch toán ở S/4HANA đã xuất hiện trong kho mà SAC đang hỏi. Xem [Exploring Model Data Sources](https://learning.sap.com/courses/exploring-sap-analytics-cloud/exploring-model-data-sources_bd89bffa-392d-4c6b-bad5-57506258f41b).

### 7.2. Tổng hợp không chỉ là cộng tất cả số

Doanh thu theo dòng, trong một tiền tệ và phạm vi định giá thống nhất, có thể được cộng theo các chiều phù hợp. Nhưng số dư cuối tháng không được cộng qua 12 tháng để thành số dư cuối năm. Tỷ lệ không nên tổng hợp bằng cách cộng các tỷ lệ của từng dòng. Trong bản đồ, ghi rõ measure nào là tổng, số dư tại thời điểm hay tỷ lệ từ tử/mẫu.

SAP Datasphere có cấu hình measure, aggregation và exception aggregation; amount cần gắn ngữ nghĩa tiền tệ hoặc đơn vị phù hợp. Cách tổng hợp thực tế phải được kiểm tra ở ngữ cảnh tiêu thụ, không suy từ định dạng cột. Tham khảo [Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html).

Ví dụ sai rõ ràng: 135 triệu VND cộng 2.000 USD rồi gắn nhãn “137 triệu VND”. Đó không phải lỗi định dạng; tập measure đã thiếu quy tắc tiền tệ. Phải tách theo mã tiền hoặc chuyển đổi theo quy tắc đã thống nhất trước khi có một tổng tiền đích.

### 7.3. Tập được nhìn thấy là một phần của công thức

Một tài khoản trích xuất có thể đọc phạm vi rộng để phục vụ nạp, trong khi người dùng báo cáo chỉ được xem một company code hoặc nhóm profit center. Khi đối chiếu, ghi rõ nơi áp dụng giới hạn: nguồn, tầng lưu trữ/mô hình, hoặc công cụ tiêu thụ theo kiểu kết nối và cấu hình thực tế.

Không xem thông báo “query thành công” là chứng minh người đó thấy đủ mọi dòng. Cũng không mặc định quyền nguồn tự động đi theo dữ liệu sao chép sang mọi tầng. Kiểm thử bằng các vai trò đại diện đã được phê duyệt; bảo đảm tổng và drill-down đều không lộ dữ liệu ngoài phạm vi. Nếu cần chủ dữ liệu đối chiếu tổng rộng hơn, họ xác nhận trong kênh được phép; không cấp thêm quyền hoặc xuất chi tiết nhạy cảm chỉ để tiện so sánh.

## 8. Lỗi thường gặp và cách sửa

| Lỗi | Hệ quả trên báo cáo | Cách sửa cụ thể |
|---|---|---|
| Chỉ vẽ S/4HANA → Datasphere → SAC | Không biết view, model hay quy tắc nào gây lệch | Thêm object thực tế, mức chi tiết, khóa, bộ lọc và bằng chứng của từng cạnh |
| Dùng số hóa đơn làm khóa cho mọi dòng | Mất item, nhầm chứng từ giữa công ty/năm/hệ thống | Kiểm tra metadata và giữ đủ khóa của từng đối tượng |
| Cộng tổng header sau khi join nhiều item | Tổng hóa đơn bị nhân theo số dòng | Giữ fact ở grain đúng hoặc phân bổ theo quy tắc được duyệt, không cộng lặp header |
| Loại cả chứng từ gốc lẫn chứng từ đảo bằng cờ tùy ý | Sai số theo kỳ, nhất là đảo ở kỳ sau | Tính đúng tác động dòng và hợp đồng thời gian; giữ tham chiếu đảo để giải thích |
| Đổi dấu ở view rồi lại đổi ở widget | Doanh thu âm hoặc tăng giảm ngược | Chỉ định một nơi chuẩn hóa; kiểm tra mẫu ghi nhận, giảm trừ và đảo |
| Join bảng tên không chọn ngôn ngữ/hiệu lực | Một fact thành nhiều dòng, tổng tăng giả | Sửa khóa và điều kiện join, kiểm tra số dòng trước/sau |
| So nguồn hiện tại với bản sao cũ | Kết luận sai rằng transformation có lỗi | Cố định mốc đối chiếu hoặc khoanh phần chứng từ đến sau mốc hoàn tất |
| Dùng `DISTINCT` để che mọi nhân bản | Có thể xóa hai dòng nghiệp vụ hợp lệ cùng giá trị | Tìm nguyên nhân theo khóa nguồn và cardinality, không theo số tiền |
| Bỏ mất mã tiền hoặc trộn loại amount | Tổng có nhãn đẹp nhưng không có nghĩa kinh tế | Giữ cặp amount/currency và mô tả loại amount; quy đổi có kiểm soát nếu cần |
| Dùng tài khoản quyền rộng để chứng minh mọi người xem đúng | Không phát hiện thiếu dữ liệu hoặc lộ dữ liệu theo vai trò | Chạy ca kiểm thử theo các vai trò được phép, ghi rõ phạm vi nhìn thấy |

## 9. Bài thực hành

### Bài 1. Hoàn thiện một cạnh trên sơ đồ

Một sơ đồ hiện ghi: “CDS → Fact doanh thu”. Hãy viết nội dung cần bổ sung để người khác kiểm tra cạnh này mà không hỏi lại tác giả. Ít nhất phải có: đối tượng thực tế và phiên bản, mức chi tiết, khóa, cơ chế nhận thay đổi, quy tắc dấu, tiền tệ, bộ lọc, mốc kiểm soát và người chịu trách nhiệm. Phân biệt những gì đã xác minh với những gì còn giả định.

### Bài 2. Giải thích chênh lệch 15 triệu

Dùng dữ liệu JE100, JE101, JE102 và bảng thời gian của bài. Tại 08:12, kế toán thấy 135 triệu nhưng SAC thấy 150 triệu. Hãy xác định bằng chứng cần lấy trước khi kết luận lỗi, rồi nêu kết quả mong đợi sau lần nạp hoàn tất. Không đề xuất sửa trực tiếp ô số.

### Bài 3. Khoanh vùng một tổng 270 triệu

Nguồn và fact trước join đều có 6 dòng, tổng doanh thu 135 triệu. Sau join tên profit center có 12 dòng, 6 khóa nguồn duy nhất, tổng 270 triệu. Viết giả thuyết nguyên nhân, cách kiểm tra và tiêu chí nghiệm thu bản sửa; giải thích vì sao `DISTINCT amount` không phải giải pháp an toàn.

### Bài 4. Thiết kế hồ sơ khi chứng từ đảo ở kỳ sau

Giữ JE100 ở tháng 11, chuyển posting date của JE101 và JE102 sang tháng 12. Tính kết quả của từng tháng và cả hai tháng cho nhóm giao dịch này. Nêu một câu hỏi nghiệp vụ phải làm rõ nếu bên sử dụng vẫn yêu cầu tháng 11 hiện 135 triệu. Đầu ra gồm bảng kết quả hai tháng và một phiếu quyết định ngắn: chỉ tiêu nào giữ nguyên, đề xuất chỉ tiêu mới nào cần phê duyệt, khóa/tham chiếu nào phải giữ, và ca kiểm thử nào ngăn người triển khai âm thầm đổi kỳ.

## 10. Câu hỏi tự kiểm tra

1. Tại sao “đã thấy cùng số chứng từ” chưa đủ chứng minh đúng nguồn dòng?
2. Một ô báo cáo đã tổng hợp có phải luôn giữ trực tiếp mọi khóa nguồn trong dimension hiển thị không? Điều gì bắt buộc phải có để truy vết?
3. Sơ đồ lineage đối tượng trong Datasphere chứng minh được điều gì và chưa chứng minh được điều gì?
4. Vì sao live connection từ SAC tới một kho dữ liệu không đồng nghĩa dữ liệu của chứng từ SAP vừa tạo đã sẵn sàng?
5. Trước khi so hai tổng, phải thống nhất những yếu tố nào ngoài company code và kỳ?

## 11. Gợi ý đối chiếu

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1.** Cạnh phải chỉ rõ tên/phiên bản object nguồn và đích, grain hai bên, khóa đầy đủ có định danh nguồn, phạm vi tài khoản và tổ chức, loại amount/currency, quy ước dấu và nơi đổi dấu. Thêm full/delta theo khả năng đã xác minh, cách áp dụng thay đổi/nạp lại, mã lần nạp và điều kiện xác nhận hoàn tất. Có owner, kết quả đối chiếu mẫu và danh sách điều chưa xác minh. Không ghi “delta hằng phút” nếu chưa có cấu hình/bằng chứng đó.

**Bài 2.** Lấy mốc hoàn tất của dữ liệu đang phục vụ SAC, trạng thái nạp tiếp theo, thời điểm các chứng từ điều chỉnh xuất hiện và tập khóa nguồn. Đối chiếu cùng bộ lọc, tiền tệ, dấu và phạm vi quyền. Với giả định bài cho, bản sao mới có JE100 nên 150; nguồn đã có cả ba chứng từ nên 135. Sau khi nhận đủ JE101 và JE102 và áp dụng đúng thay đổi, báo cáo phải là 135 triệu. Nếu vẫn 150, tiếp tục tìm chặng đầu tiên thiếu tác động đảo/thay thế.

**Bài 3.** Dimension có nhiều dòng khớp một fact, thường do thiếu điều kiện ngôn ngữ, thời hạn hoặc thành phần khóa. Kiểm tra số dòng dimension khớp cho từng khóa fact, không chỉ kiểm tổng. Sửa quan hệ/điều kiện đúng nghiệp vụ, bảo toàn dòng chưa có tên theo chính sách đã thống nhất, rồi kiểm lại: 6 dòng fact hiện hành, 6 khóa duy nhất, tổng 135 triệu và không mất dòng nguồn. `DISTINCT amount` có thể hợp nhất hai giao dịch hợp lệ cùng số tiền, nên không giải quyết nguyên nhân.

**Bài 4.** Tháng 11 là 150; tháng 12 là -150 + 135 = -15; cả hai tháng là 135 triệu VND. Cần hỏi báo cáo muốn đo doanh thu hạch toán theo posting date hay giá trị cuối cùng sau điều chỉnh của nhóm hóa đơn. Phiếu quyết định giữ nguyên chỉ tiêu theo posting date; nếu cần chỉ tiêu “giá trị cuối cùng sau điều chỉnh”, ghi đó là đề xuất riêng với quy tắc gán kỳ, người phê duyệt và phiên bản rõ ràng. Giữ khóa dòng và tham chiếu JE100–JE101–JE102 để tái dựng quan hệ. Ca kiểm thử phải xác nhận chỉ tiêu cũ vẫn có 150/-15 theo hai tháng và không bị ghi lại thành 135/0. Như vậy yêu cầu mới không làm mất dấu lịch sử của chỉ tiêu cũ.

</details>

<details>
<summary>Đáp án gợi ý cho năm câu tự kiểm tra</summary>

1. Số chứng từ có thể lặp giữa công ty, năm, hệ thống hoặc đối tượng nghiệp vụ. Cần khóa và quan hệ chính xác của nguồn, cùng line item và các thành phần cần thiết theo metadata.
2. Không. Báo cáo có thể chỉ trình bày dữ liệu tổng hợp. Nhưng phải còn tập chi tiết hoặc bằng chứng được quản lý giúp tái xác định những dòng đóng góp, cùng mapping, phiên bản và mốc dữ liệu; truy cập phải tuân thủ quyền.
3. Lineage giúp hiểu quan hệ nguồn–đích và phạm vi bị ảnh hưởng của các object được công cụ bao phủ. Nó chưa tự xác nhận định nghĩa doanh thu, khóa join, tiền tệ, dấu, đủ dữ liệu hoặc đúng quyền cho một người xem cụ thể.
4. SAC đang hỏi nguồn kết nối của nó; nguồn đó có thể là bản sao nạp định kỳ. Làm mới truy vấn không tự làm cho lần nạp từ S/4HANA hoàn tất. Phải đọc cả đường đi và mốc sẵn sàng dữ liệu.
5. Phải thống nhất sự kiện/chỉ tiêu, ledger, tập tài khoản/dòng, loại amount và currency, dấu, cách tổng hợp, ngày/kỳ sử dụng, tác động đảo/điều chỉnh, snapshot hoặc mốc hoàn tất, bộ lọc tại các tầng và phạm vi quyền.

</details>

## 12. Checklist nghiệm thu hồ sơ truy vết

- [ ] Có hợp đồng chỉ tiêu, sự kiện nghiệp vụ và phạm vi loại trừ rõ ràng.
- [ ] Từng node ghi object thực tế và vai trò của nó, không chỉ tên sản phẩm SAP.
- [ ] Từng cạnh mô tả lọc, join, ánh xạ, dấu, tiền tệ hoặc tổng hợp nếu có.
- [ ] Mỗi tầng có một câu định nghĩa mức chi tiết và khóa phù hợp metadata.
- [ ] Có bằng chứng truy được từ một ô số về tập dòng nguồn trong quyền được phép.
- [ ] Số dòng, khóa duy nhất và tổng kiểm soát được đối chiếu tại các điểm dễ gây chênh.
- [ ] Phân biệt thời gian nghiệp vụ, mốc hoàn tất dữ liệu và thời gian truy vấn.
- [ ] Có ca thử chứng từ đảo, điều chỉnh khác kỳ và dữ liệu đến sau mốc nạp.
- [ ] Không trộn tiền tệ, ledger hoặc loại amount mà thiếu quy tắc rõ ràng.
- [ ] Có ca kiểm thử vai trò người xem và không dùng quyền rộng để che lỗi.
- [ ] Ghi rõ giả định/chưa xác minh, phiên bản áp dụng và owner cho từng chặng.

## 13. Tài liệu tham khảo

Các liên kết dưới là tài liệu chính thức của SAP, dùng để kiểm tra khái niệm và khả năng sản phẩm. Khi triển khai, chọn đúng edition/release của hệ thống; tên trường, khả năng extraction và cách tiêu thụ có thể khác theo phiên bản. Tình huống số liệu và thiết kế hồ sơ trong bài là ví dụ học tập, không phải cấu hình chuẩn bắt buộc của SAP.

1. [SAP Learning — Recording Transactions in the General Ledger](https://learning.sap.com/courses/applying-business-processes-in-accounting-and-financial-close/recording-transactions-in-the-general-ledger_cb39e0fb-32b2-4950-83d4-f26ee2631535): nền tảng chứng từ, dòng kế toán và Universal Journal.
2. [SAP Help — Data Extraction for Analytics](https://help.sap.com/docs/SAP_S4HANA_CLOUD/c0c54048d35849128be8e872df5bea6d/30c3635b37484e7486b851a67effc874.html): CDS phục vụ trích xuất dữ liệu phân tích.
3. [SAP Help — CDS Views Enabled for Data Extraction](https://help.sap.com/docs/r/8308e6d301d54584a33cd04a9861bc52/latest/en-US/b7a5b8b72d3643b7a8ecf4cd695e0791.html): kiểm tra thông tin view có khả năng extraction và delta.
4. [SAP Help — Impact and Lineage Analysis](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/9da4892cb0e4427ab80ad8d89e6676b8.html): quan hệ nguồn–đích và ảnh hưởng giữa object Datasphere.
5. [SAP Learning — Exploring Model Data Sources](https://learning.sap.com/courses/exploring-sap-analytics-cloud/exploring-model-data-sources_bd89bffa-392d-4c6b-bad5-57506258f41b): phân biệt live model và import model trong SAC.
6. [SAP Help — Define Measures](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/d430469a36ba4d5fa2fc90ee8cf7b944.html): measure, tổng hợp và ngữ nghĩa tiền tệ/đơn vị.
