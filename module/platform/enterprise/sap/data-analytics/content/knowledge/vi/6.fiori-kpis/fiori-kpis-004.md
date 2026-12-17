# Đặt ngưỡng cảnh báo theo đơn vị và chiều so sánh

> **Trọng tâm:** thiết kế ngưỡng cho KPI Fiori bằng cách chốt đơn vị gốc, nguồn ngưỡng và chiều tốt trước khi cấu hình màu. **Nguyên tắc cốt lõi:** chỉ so sánh khi **cùng định nghĩa, cùng phạm vi, cùng kỳ và cùng đơn vị**; số thu gọn trên tile không thay thế giá trị dùng so sánh. Màu là kết quả của phép so sánh, không phải bằng chứng rằng dữ liệu đã đúng.

## Mục tiêu học tập

1. Viết hợp đồng đo lường gồm measure, phạm vi, kỳ, đơn vị, phép tổng hợp và nguồn ngưỡng.
2. Phân biệt giá trị gốc, hệ số thu gọn hiển thị và phần trăm tương đối với mục tiêu.
3. Chọn chiều tăng tốt, giảm tốt hoặc khoảng tối ưu, rồi biểu diễn thành bảng quyết định có biên rõ ràng.
4. Ánh xạ hợp đồng đó sang cấu hình KPI/evaluation phù hợp với phiên bản SAP đang sử dụng.
5. Kiểm chứng màu, số và ngưỡng bằng chứng từ, ca sát biên, tình huống thiếu dữ liệu và quyền truy cập khác nhau.

## 1. Bối cảnh và phạm vi

Một tile hiển thị `1,2 tỷ VND` có thể đúng số nhưng sai ý nghĩa nếu ngưỡng được nhập là `1,35` trong khi measure thực tế vẫn mang đơn vị VND. Một tỷ lệ nợ quá hạn `31,25%` còn nguy hiểm hơn nếu được đặt chiều “càng cao càng tốt”. Cấu hình không báo lỗi chưa chứng minh được cảnh báo đúng.

Bài thuộc chương **KPI và Fiori** của module **SAP Data Analytics**. Trọng tâm là cảnh báo trên số liệu phân tích SAP đã có định nghĩa, không phải chọn ngưỡng kinh doanh thay cho người chịu trách nhiệm nghiệp vụ. Các con số trong tình huống bên dưới là dữ liệu giả lập để học, không phải mức khuyến nghị của SAP.

Bạn cần biết đọc một báo cáo phân tích, nhận diện measure/dimension và hiểu bộ lọc công ty, thời gian, tiền tệ. Không cần hệ thống SAP để làm phần tính tay. Để cấu hình thực tế, cần môi trường thử nghiệm và quyền thiết kế KPI thích hợp; tài khoản chỉ xem báo cáo không nhất thiết có quyền sửa ngưỡng.

## 2. Ngưỡng nằm ở đâu trong chuỗi KPI?

### 2.1. Tách số liệu khỏi cách đánh giá và cách hiển thị

Có ba việc thường bị trộn lẫn:

- **Tính số:** chẳng hạn cộng doanh thu thuần đã ghi nhận từ các chứng từ thuộc kỳ.
- **Đánh giá số:** so sánh doanh thu đó với mục tiêu và các ngưỡng đúng phạm vi.
- **Trình bày số:** làm tròn, thu gọn thành triệu/tỷ, tô màu, mở drill-down và hiển thị nhãn.

Trong tài liệu đào tạo SAP, KPI gắn một value measure của CDS view với ngữ cảnh như tham số và bộ lọc. Ngưỡng có thể là hằng số hoặc lấy từ measure; có cả cách biểu diễn tương đối với một measure tham chiếu. Đây là các lựa chọn khác nhau, không phải ba cách nhập tùy ý cho cùng một ô. Xem [SAP Learning: Creating KPIs and Reports](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/creating-kpis-and-reports_e34092fc-ea11-48ac-b3e3-4813e159832f).

Ở các bộ ứng dụng Smart Business cũ, bạn sẽ gặp những đối tượng riêng như KPI, evaluation, tile và drill-down. Trong **Manage KPIs and Reports**, một số bước được tổ chức trong giao diện tích hợp. Không suy từ tên màn hình cũ rằng hệ thống hiện tại cũng có cùng nút, cùng vị trí hoặc cùng khả năng cảnh báo. [Tutorial chính thức Custom Reporting KPI Creation](https://developers.sap.com/tutorials/abap-custom-reporting-kpi-creation/) minh họa mô hình tách các đối tượng; hãy dùng nó để hiểu quan hệ, không sao chép nguyên xi vào mọi edition.

### 2.2. Hợp đồng đo lường tối thiểu

Trước khi mở phần cấu hình màu, hoàn thành bảng sau cho **từng KPI**:

| Thuộc tính | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| Định nghĩa | Số này đo sự kiện hoặc trạng thái gì? | Doanh thu thuần ghi nhận trong tháng |
| Nguồn | Query/CDS hoặc dịch vụ nào được phê duyệt? | Nguồn phân tích doanh thu đã đối chiếu sổ |
| Value measure | Giá trị nào thực sự được so sánh? | Số tiền doanh thu bằng tiền tệ báo cáo |
| Phép tổng hợp | SUM, đếm phân biệt hay tỷ số sau tổng hợp? | Cộng số tiền có dấu |
| Phạm vi | Công ty, đơn vị bán hàng, ledger hay khách hàng nào? | Công ty A và B, không phải toàn tập đoàn |
| Kỳ và thời điểm | Posting date, billing date hay ngày chốt? | Tháng 11, dữ liệu chốt cuối tháng |
| Đơn vị gốc | VND, EUR, ngày, chiếc hay tỷ lệ? | VND, chưa chia cho một tỷ |
| Hiển thị | Có scale và làm tròn không? | Tỷ VND, hai chữ số thập phân |
| Chiều tốt | Tăng, giảm hay nằm trong khoảng? | Tăng tốt |
| Nguồn ngưỡng | Cố định hay lấy từ measure kế hoạch? | Mục tiêu theo công ty và tháng |
| Biên | Bằng ngưỡng thuộc trạng thái nào? | Bằng ngưỡng critical chưa vào đỏ |
| Chất lượng | Khi thiếu/lỗi/cũ thì xử lý thế nào? | Không công bố trạng thái đạt |
| Chủ sở hữu | Ai duyệt thay đổi? | Người phụ trách quản trị doanh thu |

Tên nguồn và measure ở bảng này là mô tả nghiệp vụ. Không xem chúng là tên CDS tiêu chuẩn để nhập trực tiếp.

### 2.3. Luồng quyết định

```mermaid
flowchart TD
    A["Chứng từ và dữ liệu nguồn"] --> B["Chốt định nghĩa measure"]
    B --> C["Áp phạm vi và kỳ"]
    C --> D["Quy đổi đơn vị hợp lệ"]
    D --> E["Tổng hợp hoặc tính tỷ số"]
    E --> F{"Dữ liệu đủ và hợp lệ?"}
    F -->|Không| G["Thông báo thiếu hoặc lỗi dữ liệu"]
    F -->|Có| H["Đọc ngưỡng cùng phạm vi"]
    H --> I{"Ngưỡng hợp lệ?"}
    I -->|Không| J["Chặn kết luận trạng thái"]
    I -->|Có| K["Áp chiều so sánh và biên"]
    K --> L["Trạng thái cùng giải thích"]
    L --> M["Định dạng số và đơn vị"]
    M --> N["Tile và drill-down"]
    N --> O["Đối chiếu số và quyết định xử lý"]
```

Luồng thể hiện thiết kế kiểm soát nên có, không khẳng định SAP tự thực thi mọi kiểm tra chất lượng trong sơ đồ. Nếu sản phẩm không hỗ trợ một trạng thái riêng, cần cơ chế vận hành hoặc thông tin bổ sung để người dùng không hiểu nhầm lỗi thành kết quả tốt.

## 3. Chuẩn hóa đơn vị trước khi nhập ngưỡng

### 3.1. Scale hiển thị không tự đổi hợp đồng đo

Giả sử measure trả về `1200000000 VND`. Formatter trình bày `1,20 tỷ VND` chỉ giúp đọc nhanh. Nếu ô ngưỡng cố định nhận giá trị theo measure gốc, ngưỡng `1,35 tỷ VND` phải được nhập là `1350000000`, không phải `1.35`.

Ngược lại, nếu query được thiết kế thực sự trả về một measure đã chia cho một tỷ, giá trị gốc là `1.2` và hợp đồng đo phải ghi rõ **tỷ VND**. Không được vừa chia ở query vừa áp thêm một phép quy đổi giá trị ở tầng khác mà không kiểm tra lại.

| Hợp đồng query | Actual gốc | Ngưỡng gốc cần so sánh | Giá trị con người muốn đọc |
|---|---:|---:|---|
| Measure bằng VND | 1200000000 | 1350000000 | Actual 1,20 tỷ; ngưỡng 1,35 tỷ |
| Measure bằng triệu VND | 1200 | 1350 | Actual 1.200 triệu; ngưỡng 1.350 triệu |
| Measure bằng tỷ VND | 1.2 | 1.35 | Actual 1,20 tỷ; ngưỡng 1,35 tỷ |

Ba dòng là **ba hợp đồng khác nhau** cho cùng đại lượng. Chọn đúng dòng theo metadata và kết quả query thực tế, không theo kích thước chữ trên tile.

Trong các ví dụ máy đọc ở bài, dấu chấm là dấu thập phân và số không có dấu phân cách hàng nghìn. Trong văn bản tiếng Việt, `1,35 tỷ` và `1.350 triệu` là cách viết để người đọc hiểu. Khi nhập SAP, tuân theo locale và xác minh giá trị được lưu; không dán chuỗi có dấu phân cách mà chưa kiểm tra.

### 3.2. Tiền tệ: mã và quy tắc quy đổi là một phần của ngưỡng

`100000 EUR` không thể so trực tiếp với `100000 VND`, dù cả hai đều là số tiền. Với KPI nhiều công ty:

1. Chọn tiền tệ báo cáo chung, hoặc tách evaluation theo từng tiền tệ.
2. Chốt loại tỷ giá, ngày quy đổi và nguyên tắc làm tròn tại tầng nguồn thích hợp.
3. Đảm bảo actual và kế hoạch sử dụng quy tắc tương thích.
4. Kiểm chứng kết quả quy đổi trước khi tô màu.

Ví dụ giả lập: `10000 EUR × 27000 VND/EUR = 270000000 VND`. Chỉ sau quy đổi có thể cộng với số tiền VND trong cùng hợp đồng đo. Không dùng tỷ giá giả lập này cho giao dịch thật.

Một số lỗi tile thực tế có liên quan đến chuyển đổi tiền tệ/đơn vị. Phần công khai của [SAP KBA 3573022](https://userapps.support.sap.com/sap/support/knowledge/en/3573022) ghi nhận nhóm triệu chứng đó. KBA này không chứng minh mọi lỗi tile đều do tỷ giá; lỗi quyền, dịch vụ và truy vấn vẫn cần chẩn đoán riêng.

### 3.3. Phần trăm có ít nhất ba ý nghĩa khác nhau

| Trường hợp | Giá trị đo | Ngưỡng minh họa | Cách hiểu |
|---|---|---|---|
| Measure là tỷ lệ 0–1 | `0.3125` | `0.30` | Tỷ lệ 31,25%, biên 30% |
| Measure là phần trăm 0–100 | `31.25` | `30` | Cùng tỷ lệ nhưng hợp đồng số khác |
| Ngưỡng là % của measure mục tiêu | Actual bằng VND | `90% × TargetVND` | Ngưỡng kết quả vẫn là VND |

Không suy từ ký hiệu `%` rằng ngưỡng luôn phải nằm trong 0–1 hoặc luôn trong 0–100. Phải kiểm tra cả **công thức measure** và **Value Type**. Chẳng hạn, một cấu hình SAP cho Collection Progress yêu cầu các giá trị ngưỡng trong khoảng 0–1; đó là bằng chứng cho cấu hình cụ thể, không phải quy tắc chung cho mọi KPI phần trăm. Xem [SAP Help: Configuration Settings — Collection Progress](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/5554485835159144e10000000a4450e5.html).

Cũng phân biệt **điểm phần trăm** và **phần trăm tương đối**. Tỷ lệ tăng từ 20% lên 25% là tăng 5 điểm phần trăm, tương đương tăng tương đối 25%. Ngưỡng “vượt kế hoạch 5%” chưa đủ rõ nếu chưa chốt đang nói loại nào.

### 3.4. Các đại lượng không nên cộng tùy tiện

- **Ngày:** xác định là ngày lịch hay ngày làm việc, tính từ mốc nào. `48 giờ` không bằng `48 ngày`.
- **Số lượng:** chiếc, thùng và kg cần quy đổi theo nghiệp vụ; không thể quy đổi bằng hệ số tùy ý.
- **Tỷ lệ:** tổng tỷ lệ thường là tỷ số của các tổng phù hợp, không phải cộng hoặc trung bình đơn giản các tỷ lệ con.
- **Số dư:** tổng hợp theo ngày cần ngữ nghĩa chốt kỳ; cộng số dư của nhiều ngày có thể tạo số không có ý nghĩa.
- **Giá trị âm:** phải giữ nghĩa của hoàn trả, credit hoặc điều chỉnh; không tự lấy trị tuyệt đối để dễ so sánh.

## 4. Chọn chiều tốt và xác định các biên

SAP mô tả Goal Type để thể hiện chiều cải thiện: tăng tốt, giảm tốt hoặc khoảng giá trị tốt. Tài liệu cũng phân biệt các trạng thái Alert, Warning và On Track. Việc đặt target không đồng nghĩa một giá trị chưa chạm target phải luôn đỏ. Xem [SAP Help: Creating a KPI](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&version=2608.500).

Các bảng quyết định dưới đây là **hợp đồng nghiệm thu của tình huống học tập**. Khi triển khai, phải đối chiếu toán tử của trường cấu hình, preview và runtime đúng release. Không xem một bảng ví dụ là lời khẳng định rằng mọi tile hoặc mọi annotation SAP đều xử lý dấu bằng giống nhau.

### 4.1. Tăng tốt — Maximizing

Dùng khi tăng actual thể hiện cải thiện trong miền giá trị có ý nghĩa, ví dụ doanh thu thuần của cùng kỳ và cùng phạm vi.

Giả sử `C < W ≤ T`, với C là biên critical, W là biên warning và T là target:

| Khoảng actual x | Trạng thái nghiệp vụ | Giải thích |
|---|---|---|
| `x < C` | Alert, đỏ | Thiếu hụt nghiêm trọng |
| `C ≤ x < W` | Warning, vàng/cam | Cần chú ý |
| `x ≥ W` | On Track, xanh | Trong vùng được chấp nhận của cảnh báo |

Với `C = 70`, `W = 90`, `T = 100`, số 95 có thể xanh nhưng vẫn còn thiếu 5 so với target. Vì vậy nên hiển thị cả actual, target và chênh lệch. “Xanh” trong hợp đồng này nghĩa là chưa cần cảnh báo, không phải “đã hoàn thành 100% mục tiêu”.

### 4.2. Giảm tốt — Minimizing

Dùng khi giảm actual thể hiện cải thiện, ví dụ tỷ lệ nợ quá hạn theo số dư mở được định nghĩa rõ.

Giả sử `T ≤ W < C`:

| Khoảng actual x | Trạng thái nghiệp vụ | Giải thích |
|---|---|---|
| `x > C` | Alert, đỏ | Vượt mức xấu nghiêm trọng |
| `W < x ≤ C` | Warning, vàng/cam | Vượt mức cần chú ý |
| `x ≤ W` | On Track, xanh | Chưa vượt ngưỡng cảnh báo |

Với `T = 0.15`, `W = 0.20`, `C = 0.30`, giá trị `0.30` thuộc vàng theo hợp đồng này; `0.3001` thuộc đỏ. Quyết định dấu bằng phải được kiểm thử, không giao cho người dùng suy từ màu.

“Giảm tốt” chỉ đúng trong miền hợp lệ. Số âm bất thường không được tự kết luận tốt hơn số 0 nếu định nghĩa tỷ lệ yêu cầu giá trị không âm.

### 4.3. Khoảng tối ưu — Range

Một tỷ số tồn kho/doanh số quá thấp có thể gây thiếu hàng, quá cao lại giữ vốn. Khi đó “càng cao càng tốt” và “càng thấp càng tốt” đều sai.

Ví dụ nghiệp vụ giả lập với chỉ số theo đơn vị đã chuẩn hóa:

| Khoảng x | Kết quả |
|---|---|
| `x < 30` hoặc `x > 70` | Đỏ |
| `30 ≤ x < 40` hoặc `60 < x ≤ 70` | Vàng |
| `40 ≤ x ≤ 60` | Xanh |

Giá trị tham chiếu trung tâm có thể là 50, nhưng 40–60 mới là khoảng được chấp nhận của bài toán. Tên các trường biên thấp/cao và khả năng cấu hình phải kiểm tra trong ứng dụng đúng phiên bản. Không ghép các trường của Smart Business với trường criticality của Fiori elements rồi giả định chúng tương đương.

### 4.4. Kiểm tra thứ tự trước khi kiểm tra màu

Các biên phải có trật tự đúng theo chiều so sánh. Tăng tốt mà nhập C lớn hơn W có thể tạo miền chồng lấn hoặc cấu hình bị từ chối. [SAP KBA 2944890](https://userapps.support.sap.com/sap/support/knowledge/en/2944890) ghi nhận lỗi thứ tự ngưỡng trong SAP Smart Business; phần xem trước chỉ xác nhận triệu chứng, không cung cấp toàn bộ cách xử lý.

Khi đổi Goal Type, phải kiểm lại thứ tự **toàn bộ** ngưỡng và ca biên. Không giữ nguyên các số cũ rồi đổi chiều với hy vọng màu tự đúng.

## 5. Ngưỡng cố định và ngưỡng theo kế hoạch

### 5.1. Khi nào dùng giá trị cố định?

Dùng khi ngưỡng có nghĩa ổn định trong phạm vi evaluation: chẳng hạn cùng một giới hạn tỷ lệ cho một nhóm đơn vị đã được phê duyệt. Ưu điểm là dễ xem và dễ kiểm thử. Nhược điểm là dễ lỗi thời hoặc sai khi dùng lại cho kỳ, quy mô hay công ty khác.

Ngưỡng doanh thu `1350000000 VND` cho tổng hai công ty không nên tự áp cho một công ty sau khi người dùng lọc hẹp. Nếu giao diện cho thay đổi filter, cần chứng minh ngưỡng cũng thay đổi đúng hoặc có evaluation riêng với phạm vi khóa rõ ràng.

### 5.2. Khi nào lấy từ measure?

Dùng khi kế hoạch thay đổi theo kỳ, công ty hoặc chiều tổ chức. Measure kế hoạch phải cùng đơn vị, cùng kỳ và cùng mức tổng hợp với actual.

Tài liệu Smart Business về evaluation nêu ba cách: các giá trị cố định; target/ngưỡng lấy từ measure trong cùng entity set; hoặc target lấy từ measure và ngưỡng tương đối với target. Đây là khả năng của mô hình được tài liệu đó mô tả; vẫn cần kiểm tra ứng dụng đang triển khai có hỗ trợ và cung cấp lựa chọn nào. Xem [SAP Help: Create Evaluation](https://help.sap.com/saphelp_ssb/helpdata/en/fa/1d805554edb75de10000000a423f68/content.htm?no_cache=true).

Hai lỗi cần ngăn:

- Kế hoạch một dòng theo công ty-tháng bị join vào nhiều dòng chứng từ rồi bị SUM lặp lại.
- Actual theo quyền công ty A nhưng target vẫn là tổng A+B, khiến mức hoàn thành bị hạ sai.

Không sửa những lỗi đó bằng cách “điều chỉnh màu”. Phải sửa ngữ nghĩa nguồn hoặc phạm vi evaluation.

### 5.3. Ngưỡng tương đối và thứ tự thực tế

Với target dương `T = 1500000000 VND`, hợp đồng tăng tốt chọn:

```text
Critical = 70% × T = 1050000000 VND
Warning  = 90% × T = 1350000000 VND
Target   = T       = 1500000000 VND
```

Đây là công thức nghiệp vụ. Nếu ứng dụng dùng chế độ phần trăm tương đối, nhập tỷ lệ theo định dạng mà chế độ đó yêu cầu; nếu dùng fixed value, nhập số tiền quy đổi. Không nhập `0.90` hoặc `90` vào trường VND rồi coi đó là 90%.

Với KPI giảm tốt, ngưỡng tương đối thường nằm phía lớn hơn target, nhưng phải suy từ nghiệp vụ, không dùng lại tỷ lệ của KPI tăng tốt. Ví dụ target 10 ngày, warning 120% target và critical 150% target cho các biên 12 và 15 ngày.

Nếu target bằng 0, tỷ lệ actual/target không xác định. Nếu target âm, nhân 70% và 90% có thể làm đảo thứ tự biên so với trực giác. Với các miền này, dùng ngưỡng tuyệt đối hoặc quy tắc chênh lệch đã được phê duyệt, không áp mẫu phần trăm của target dương một cách máy móc.

## 6. Ví dụ hoàn chỉnh: hai KPI, hai chiều trái ngược

### 6.1. Dữ kiện và giả định chung

Doanh nghiệp giả lập muốn theo dõi công ty A và B trong tháng 11. Hai KPI cùng xuất hiện trên trang phân tích nhưng có nghĩa khác nhau:

- **Doanh thu thuần tháng:** luồng phát sinh trong kỳ, tăng tốt.
- **Tỷ lệ nợ quá hạn cuối kỳ:** trạng thái tại ngày chốt, giảm tốt.

Các bảng đã được quy về VND. Không còn tiền tệ cần quy đổi. Các dòng dưới đây là tập dữ liệu học tập hoàn chỉnh cho phép tính; không phải schema hay trích xuất từ hệ thống thật. Dữ liệu được giả định đã chốt cùng thời điểm; không có khoản trùng hoặc khoản ngoài phạm vi.

### 6.2. Đối chiếu doanh thu từ các chứng từ

| Công ty | Chứng từ giả lập | Nội dung | Số tiền có dấu, VND |
|---|---|---|---:|
| A | DT-A01 | Ghi nhận doanh thu | 700000000 |
| A | DT-A02 | Điều chỉnh giảm doanh thu | -50000000 |
| B | DT-B01 | Ghi nhận doanh thu | 550000000 |

```text
Actual A = 700000000 - 50000000 = 650000000 VND
Actual B = 550000000 VND
Actual tổng = 650000000 + 550000000 = 1200000000 VND
```

Target tháng của A là `800000000 VND`, của B là `700000000 VND`. Target tổng bằng `1500000000 VND`. Không cộng số tiền ở bảng công nợ bên dưới vào doanh thu; đây là hai tập đo độc lập.

Áp hợp đồng tăng tốt, critical 70% và warning 90% target:

| Phạm vi | Actual VND | Target VND | C = 70% target | W = 90% target | Hoàn thành | Kết quả |
|---|---:|---:|---:|---:|---:|---|
| A | 650000000 | 800000000 | 560000000 | 720000000 | 81,25% | Vàng |
| B | 550000000 | 700000000 | 490000000 | 630000000 | 78,57% | Vàng |
| A+B | 1200000000 | 1500000000 | 1050000000 | 1350000000 | 80% | Vàng |

Kết luận tổng: actual nằm giữa C và W nên cần chú ý. Chênh lệch actual trừ target là `-300000000 VND`. Màu vàng không nói nguyên nhân thiếu doanh thu; cần drill-down vào công ty, khách hàng hoặc các chiều phù hợp mà quyền truy cập cho phép.

Tỷ lệ hoàn thành tổng là `1200000000 / 1500000000 = 0.8`, không phải trung bình đơn giản hai tỷ lệ phần trăm đã làm tròn.

### 6.3. Đối chiếu tỷ lệ nợ quá hạn

Ở ngày chốt cuối tháng, công nợ mở giả lập gồm:

| Công ty | Khoản mục giả lập | Số dư mở VND | Tình trạng đến hạn tại ngày chốt |
|---|---|---:|---|
| A | CN-A01 | 120000000 | Quá hạn |
| A | CN-A02 | 80000000 | Chưa quá hạn |
| B | CN-B01 | 30000000 | Quá hạn |
| B | CN-B02 | 250000000 | Chưa quá hạn |

Hợp đồng của tình huống chỉ có khoản phải thu dương, phân loại quá hạn theo ngày đến hạn đã thống nhất. Nếu thực tế có credit, thanh toán một phần, khoản tranh chấp hoặc chứng từ đảo, phải bổ sung quy tắc trước khi tái sử dụng công thức; không tự coi mọi số âm là một khoản phải thu bình thường.

```text
Nợ quá hạn tổng = 120000000 + 30000000 = 150000000 VND
Công nợ mở tổng = 120000000 + 80000000 + 30000000 + 250000000
               = 480000000 VND
Tỷ lệ gốc = 150000000 / 480000000 = 0.3125
Hiển thị = 31,25%
```

KPI dùng measure 0–1, target `0.15`, warning `0.20`, critical `0.30`. Theo hợp đồng giảm tốt ở mục 4.2, `0.3125 > 0.30`, kết quả **đỏ**.

| Phạm vi | Nợ quá hạn VND | Nợ mở VND | Tỷ lệ | Kết quả theo cùng chính sách tỷ lệ |
|---|---:|---:|---:|---|
| A | 120000000 | 200000000 | 60% | Đỏ |
| B | 30000000 | 280000000 | Khoảng 10,71% | Xanh |
| A+B | 150000000 | 480000000 | 31,25% | Đỏ |

Trung bình đơn giản `(60% + 10,714285…%) / 2 ≈ 35,36%` là sai cho định nghĩa tổng này. Trọng số đúng là số dư nợ mở của từng công ty. Ngưỡng dù đúng đơn vị vẫn cho kết luận sai nếu measure tổng được tính sai.

### 6.4. Hồ sơ cấu hình cần bàn giao

| Mục | Doanh thu thuần | Tỷ lệ nợ quá hạn |
|---|---|---|
| Loại số | Phát sinh trong tháng | Trạng thái tại ngày chốt |
| Actual gốc tổng | 1200000000 | 0.3125 |
| Đơn vị gốc | VND | Tỷ lệ 0–1 |
| Hiển thị | 1,20 tỷ VND | 31,25% |
| Chiều tốt | Maximizing | Minimizing |
| Target | 1500000000 VND | 0.15 |
| Warning | 1350000000 VND | 0.20 |
| Critical | 1050000000 VND | 0.30 |
| Nguồn ngưỡng của bài tập | Kế hoạch cùng phạm vi; 90% và 70% | Chính sách tỷ lệ cố định đã giả định |
| Kết quả mong đợi | Vàng, thiếu 300 triệu so target | Đỏ, vượt biên critical 1,25 điểm phần trăm |
| Bằng critical | Vàng theo hợp đồng | Vàng theo hợp đồng |
| Thiếu dữ liệu | Không kết luận đạt | Không kết luận đạt |

Đây là artifact nghiệm thu: người duyệt có thể lần từ kết luận về phép tính, từ phép tính về chứng từ. Một ảnh chụp màu tile không thay thế bảng này.

### 6.5. Vì sao chọn thiết kế này?

| Quyết định thiết kế | Lý do và sai lệch cần ngăn |
|---|---|
| Giữ doanh thu theo phát sinh tháng, công nợ theo ngày chốt | Hai đại lượng có ngữ nghĩa thời gian khác nhau; cộng số dư nhiều ngày hoặc trộn công nợ vào doanh thu sẽ làm mất khả năng đối chiếu chứng từ. |
| Doanh thu dùng kế hoạch cùng công ty-tháng, tỷ lệ dùng chính sách cố định của tình huống | Quy mô công ty làm ngưỡng doanh thu thay đổi; giới hạn tỷ lệ chỉ giữ nguyên khi chính sách thực sự áp cho từng phạm vi. Nhờ đó lọc A không còn bị so với target A+B. |
| Tính tỷ lệ sau khi cộng tử số và mẫu số, không trung bình các tỷ lệ công ty | Số dư nợ mở A và B khác nhau; tính trên tổng giữ đúng trọng số và cho phép đối chiếu 150 triệu/480 triệu về từng khoản mục. |
| So sánh số gốc rồi mới định dạng và công bố chênh lệch target riêng | Một số làm tròn có thể che phần vượt biên; màu xanh cũng không bảo đảm đã đạt target. Bảng bàn giao giữ riêng các thông tin này để người duyệt giải thích được quyết định. |

### 6.6. Nhánh ngoại lệ và tiêu chí nghiệm thu đầu-cuối

Các đầu ra “chặn kết luận” dưới đây là yêu cầu kiểm soát của tình huống, không phải tên trạng thái có sẵn trong mọi ứng dụng SAP. Nếu màn hình không hỗ trợ trực tiếp, hồ sơ vận hành hoặc thông tin bổ sung phải giúp người xem nhận ra kết quả chưa đủ điều kiện đánh giá.

| Given — Dữ kiện đầu vào | When — Kiểm tra/thao tác | Then — Đầu ra cần bàn giao |
|---|---|---|
| Đủ các chứng từ doanh thu, khoản mục công nợ và kế hoạch A+B ở trên | Tổng hợp đúng kỳ, áp hai bảng quyết định rồi định dạng | Doanh thu 1,20 tỷ VND, vàng, thiếu 300 triệu so target; nợ quá hạn 31,25%, đỏ, vượt C 1,25 điểm phần trăm. Tile và drill-down đối chiếu được các số gốc và phạm vi. |
| Giữ actual doanh thu A+B 1,2 tỷ nhưng thiếu kế hoạch B; chỉ còn target A 800 triệu | Kiểm độ đầy đủ của kế hoạch trước khi cộng target | Chặn kết luận cho tổng A+B; ghi thiếu kế hoạch B đúng kỳ, không dùng 800 triệu làm target tổng hoặc tự gán kế hoạch B bằng 0. Sau khi bổ sung 700 triệu và kiểm quyền, chạy lại để khôi phục target 1,5 tỷ và kết quả vàng. |
| Một phạm vi thử nghiệm có nợ quá hạn 0 và nợ mở 0 | Tính tỷ lệ theo công thức đã chốt | Actual tỷ lệ chưa xác định, không tô xanh bằng cách thay 0/0 thành 0. Ghi nhận ngoại lệ; chỉ đánh giá lại khi có mẫu số hợp lệ hoặc quy tắc đặc biệt đã được phê duyệt và công bố. |
| Nguồn doanh thu trả 0 VND, đầy đủ và hợp lệ, với C/W/target tổng không đổi | So actual gốc với các biên | Đỏ vì 0 nhỏ hơn C; vẫn hiển thị số 0 và bằng chứng nguồn hợp lệ. Phân biệt rõ với query lỗi hoặc không có dữ liệu, vốn chưa đủ điều kiện kết luận. |

## 7. Thực hiện trên SAP mà không đánh mất ngữ nghĩa

### Bước 1 — Xác nhận ứng dụng và phiên bản

Ghi rõ S/4HANA Public Edition, Private Edition hay hệ thống khác, release và ứng dụng thiết kế đang dùng. Mở hướng dẫn đúng sản phẩm; không mượn tài liệu SAP Business ByDesign, SAP Analytics Cloud hoặc Datasphere Catalog để suy toán tử cho Smart Business.

### Bước 2 — Kiểm tra nguồn và value measure

Chọn CDS/query/dịch vụ theo danh mục được phê duyệt. Đọc metadata về đơn vị và tham số bắt buộc. Chạy thử một phạm vi nhỏ có số đối chứng; ghi lại actual trước khi định dạng. Nếu query trả kết quả khác bảng đối chứng, dừng xử lý màu để tìm sai lệch số trước.

### Bước 3 — Khóa hoặc mô tả phạm vi evaluation

Điền tham số, kỳ, tiền tệ báo cáo và filter. Xác nhận quyền công ty của tài khoản chạy. Với ngưỡng theo kế hoạch, kiểm tra actual và target được lọc cùng cách. Nếu filter runtime có thể thay đổi, bổ sung ca kiểm thử cho từng mức tổng hợp cần hỗ trợ.

### Bước 4 — Chọn Goal Type và Value Type

Chọn chiều tốt từ định nghĩa nghiệp vụ. Sau đó chọn fixed hoặc measure/relative theo khả năng thực tế. Không dùng Additional Measures như một lời bảo đảm rằng measure đó đã trở thành target; phải chọn đúng vai trò trong cấu hình ngưỡng.

### Bước 5 — Nhập biên theo đơn vị của chế độ đã chọn

Với doanh thu fixed VND của tình huống, nhập C `1050000000`, W `1350000000`, T `1500000000`. Với tỷ lệ gốc 0–1 và fixed value, nhập C `0.30`, W `0.20`, T `0.15`, theo locale hệ thống.

Nếu chọn relative-to-target, không nhập các số tiền fixed vào trường phần trăm. Dùng preview và kết quả lưu để chứng minh các biên quy đổi ra đúng số tiền mong đợi.

### Bước 6 — Đặt formatter, nhãn và thông tin thời điểm

Ghi đơn vị, phạm vi và kỳ trong thông tin mà người dùng có thể đọc. Kiểm tra số âm, số lớn và các giá trị sát biên. Precision hiển thị có thể khác số dùng tính toán; tài liệu [Create Evaluation](https://help.sap.com/saphelp_ssb/helpdata/en/fa/1d805554edb75de10000000a423f68/content.htm?no_cache=true) cũng lưu ý định dạng tiền tệ có quy tắc precision riêng. Không giải thích màu bằng một con số đã làm tròn mà không cho người dùng xem giá trị chi tiết.

### Bước 7 — Kiểm preview, lưu/kích hoạt theo quy trình thử nghiệm

Đọc thứ tự màu và biên ở preview. Sau khi lưu/kích hoạt trong môi trường được phép, kiểm bằng tài khoản runtime phù hợp. Trạng thái nháp đúng không đảm bảo tile đang chạy đã dùng phiên bản mới. Không sửa trực tiếp KPI sản xuất chỉ để thử giá trị biên.

### Bước 8 — Kiểm tile và drill-down cùng điều kiện

So actual, target, filter, kỳ và đơn vị ở cả hai nơi. Đọc giá trị chưa làm tròn hoặc chi tiết đủ chính xác để giải thích trạng thái. Xác nhận không còn cache cũ. Lưu bằng chứng gồm định nghĩa, cấu hình biên và kết quả, không chỉ một ảnh màn hình.

**Màu cảnh báo không đồng nghĩa đã gửi thông báo.** Email, notification hoặc cơ chế đăng ký cảnh báo là khả năng riêng, phụ thuộc cấu hình và phiên bản. Không tuyên bố người phụ trách đã được thông báo chỉ vì tile chuyển đỏ. Bài này không cấu hình hoặc gửi thông báo bên ngoài.

## 8. Bộ kiểm thử trọng yếu

### 8.1. Ca biên cho doanh thu tăng tốt

Giữ C `1050000000`, W `1350000000`, T `1500000000 VND`. Bảng sau tuân theo hợp đồng ở mục 4.1, với bước kiểm thử 1 VND:

| Actual VND | Mong đợi | Ý nghĩa ca |
|---:|---|---|
| 1049999999 | Đỏ | Ngay dưới C |
| 1050000000 | Vàng | Bằng C |
| 1050000001 | Vàng | Ngay trên C |
| 1349999999 | Vàng | Ngay dưới W |
| 1350000000 | Xanh | Bằng W |
| 1350000001 | Xanh | Ngay trên W |
| 1500000000 | Xanh, đạt target | Target không phải biên đỏ/vàng trong hợp đồng |
| 0 | Đỏ nếu dữ liệu hợp lệ | Không có doanh thu khác với không đọc được dữ liệu |
| -50000000 | Đỏ nếu điều chỉnh âm hợp lệ | Không bỏ dấu để đổi màu |

Nếu nguồn chỉ có độ chính xác khác 1 VND, thay bước kiểm thử bằng độ phân giải hợp lệ của measure. Không tạo số không thể xuất hiện trong hệ thống để rồi suy sai hành vi thực tế.

### 8.2. Ca biên cho tỷ lệ giảm tốt

Giữ W `0.20`, C `0.30`. Các số là tỷ lệ gốc, chưa nhân 100:

| Actual | Mong đợi | Điều phải kiểm |
|---:|---|---|
| 0.1999 | Xanh | Dưới W |
| 0.2000 | Xanh | Bằng W |
| 0.2001 | Vàng | Vừa vượt W |
| 0.2999 | Vàng | Chưa vượt C |
| 0.3000 | Vàng | Bằng C |
| 0.3001 | Đỏ | Vừa vượt C |
| 0.3125 | Đỏ | Kết quả tình huống |

Nếu runtime dùng toán tử khác hợp đồng, ghi rõ sai lệch và quyết định sửa cấu hình/định nghĩa được duyệt. Không đổi đáp án kiểm thử sau khi nhìn thấy màu để hợp thức hóa kết quả.

### 8.3. Ca đơn vị, phạm vi và chất lượng

| Ca kiểm | Kết quả cần chứng minh |
|---|---|
| Đổi hiển thị VND sang triệu/tỷ bằng formatter | Trạng thái nghiệp vụ không đổi khi đại lượng không đổi |
| Tỷ lệ 0.3125 hiển thị 31,25% | Ngưỡng đúng thang 0–1, không bị nhân 100 thêm |
| Lọc riêng công ty A | Actual 650 triệu và target 800 triệu cho doanh thu |
| Người chỉ có quyền công ty B | Không bị so actual B với target A+B; không lộ dữ liệu A |
| Mất target của một công ty | Có dấu hiệu cấu hình/dữ liệu thiếu, không tự dùng target 0 |
| Nợ quá hạn 0, nợ mở 0 | Tỷ lệ không xác định theo công thức; không tự coi bằng 0% |
| Query lỗi, không có dòng hoặc kết quả null | Phân biệt với actual hợp lệ bằng 0 |
| Thiếu tỷ giá | Không so số tiền chưa quy đổi với ngưỡng VND |
| Dữ liệu đã cũ | Có thông tin thời điểm và xử lý theo chính sách độ tươi |
| Actual sát biên nhưng hiển thị làm tròn | Drill-down giải thích được màu bằng số đủ chính xác |

Với một KPI tỷ lệ 0–1, `0.30004` có thể hiển thị `30,00%` nhưng vẫn vượt biên `0.30`. Đó không nhất thiết là lỗi màu. Chính sách phải nói so sánh trên số chính xác hay trên số đã làm tròn tại tầng nghiệp vụ. Formatter đơn thuần không nên trở thành quy tắc làm tròn nghiệp vụ ngầm định.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Dấu hiệu / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Nhập ngưỡng theo số rút gọn trên tile | Hầu hết giá trị đều xanh hoặc đỏ bất thường | So actual gốc và threshold gốc, rồi sửa đơn vị cấu hình |
| Chọn sai chiều tốt | Nợ quá hạn tăng lại chuyển xanh | Xác nhận ý nghĩa measure, đổi chiều và chạy lại toàn bộ ca biên |
| Nhầm phần trăm 0–1 với 0–100 | Biên chênh 100 lần | Đọc công thức và Value Type, kiểm thử 0.20/20 có kiểm soát |
| Dùng ngưỡng toàn công ty cho một chi nhánh | Lọc hẹp làm KPI luôn xấu | Dùng kế hoạch theo phạm vi hoặc evaluation riêng |
| Cộng tiền tệ hỗn hợp | Số tổng không có nghĩa nhưng vẫn có màu | Quy đổi hoặc tách tiền tệ trước tổng hợp |
| Trung bình các tỷ lệ công ty | Tổng không khớp tử số/mẫu số nguồn | Tính tỷ số của tổng đúng định nghĩa |
| Bỏ chứng từ âm | Doanh thu cao giả | Đối chiếu sổ và giữ quy tắc dấu được phê duyệt |
| SUM lặp kế hoạch sau join | Target tăng theo số chứng từ | Sửa grain hoặc phép tổng hợp tại mô hình nguồn |
| Dùng target làm biên xanh ngầm định | Màu xanh bị hiểu là đạt kế hoạch | Công bố bảng trạng thái và chênh lệch target riêng |
| Xử lý null như 0 | KPI giảm tốt xanh khi dịch vụ lỗi | Tách điều kiện dữ liệu hợp lệ khỏi phép so sánh |
| Chỉ thử giá trị giữa khoảng | Bất đồng khi actual đúng bằng ngưỡng | Thử dưới, bằng, trên từng biên |
| Tin preview mà không thử runtime | Tile vẫn màu cũ hoặc phạm vi khác | Kiểm phiên bản active, cache, quyền và filter thực thi |

Không xử lý một KPI đỏ bằng cách nới ngưỡng cho đến khi nó xanh. Nếu chính sách cần thay đổi, người có trách nhiệm phê duyệt phải xác nhận lý do, ngày hiệu lực và các phạm vi chịu ảnh hưởng. Lưu lại phiên bản cũ để giải thích vì sao cùng số liệu có thể đổi trạng thái giữa hai lần xem.

## Bài thực hành

### Bài 1 — Tìm lỗi thang đo

Query trả doanh thu `1200000000 VND`; tile hiển thị `1,20 tỷ VND`. Một cấu hình tăng tốt dùng fixed value C `1.05`, W `1.35`, T `1.5`.

Yêu cầu:

1. Chỉ ra chính xác lỗi, không chỉ nói “sai đơn vị”.
2. Viết lại ba số cần nhập nếu measure vẫn bằng VND.
3. Tính trạng thái sau khi sửa với quy tắc tăng tốt: đỏ khi actual < C, vàng khi C ≤ actual < W, xanh khi actual ≥ W.
4. Nêu một bằng chứng để phân biệt formatter với query thực sự chia một tỷ.

### Bài 2 — Tỷ lệ và quyền công ty

Dữ liệu kiểm thử độc lập cho người thiết kế: A có nợ quá hạn `120000000 VND`, nợ mở `200000000 VND`; B có nợ quá hạn `30000000 VND`, nợ mở `280000000 VND`. Tỷ lệ bằng nợ quá hạn chia nợ mở của cùng phạm vi. Người dùng runtime chỉ được xem công ty B. Chính sách áp cho B: W `0.20`, C `0.30`; xanh khi x ≤ W, vàng khi W < x ≤ C, đỏ khi x > C. Không hiển thị dữ liệu A cho người dùng B; tập A chỉ phục vụ kiểm thử mô hình bởi người có quyền phù hợp.

Yêu cầu:

1. Tính actual gốc và trạng thái của B.
2. Một báo cáo hiển thị actual B nhưng mẫu số vẫn là nợ mở A+B. Tính tỷ lệ sai đó.
3. Giải thích vì sao dù cả hai kết quả đều xanh, lỗi vẫn phải sửa.
4. Nêu dữ liệu kiểm chứng cần giữ mà không cấp thêm quyền công ty A cho người dùng B.

### Bài 3 — Ca sát biên và làm tròn

Một KPI giảm tốt có W `0.20`, C `0.30`; hợp đồng so sánh trên tỷ lệ gốc, không làm tròn trước khi so: xanh khi x ≤ W, vàng khi W < x ≤ C, đỏ khi x > C. Hai actual là `0.29996` và `0.30004`; giao diện hiển thị phần trăm với hai chữ số thập phân.

Yêu cầu: xác định giá trị hiển thị, trạng thái của mỗi actual và cách giải thích cho người dùng. Bổ sung kết quả khi actual đúng bằng `0.30`.

### Bài 4 — Chọn ngưỡng theo kế hoạch mới

Tháng kế tiếp, target doanh thu A là `900000000 VND`, B là `600000000 VND`. Actual A `850000000 VND`, B `420000000 VND`. Chính sách giữ critical 70%, warning 90% target; đỏ khi actual < C, vàng khi C ≤ actual < W, xanh khi actual ≥ W. Tháng trước, target riêng A là `800000000 VND`, C `560000000 VND`, W `720000000 VND`; đây là ngưỡng cũ cần đánh giá ở yêu cầu 2.

Yêu cầu:

1. Tính C, W và trạng thái cho A, B, tổng A+B.
2. Đánh giá cấu hình dùng lại ngưỡng tháng trước cho riêng A.
3. Xác định kết quả cho B khi actual đúng bằng biên critical mới.
4. Viết một điều kiện nghiệm thu cho ngưỡng theo measure kế hoạch, có cả phạm vi và kỳ.

<details>
<summary>Tự đối chiếu bài tập sau khi đã tính</summary>

**Bài 1.** Các ngưỡng đang mang độ lớn tỷ VND nhưng ô fixed được giả định nhận VND gốc, nên nhỏ hơn mức cần so một tỷ lần. Sửa C `1050000000`, W `1350000000`, T `1500000000`. Actual 1,2 tỷ nằm trong `[C, W)`, kết quả vàng. Bằng chứng thích hợp là giá trị query/metadata trước formatter cùng đơn vị và công thức measure; ảnh tile chỉ cho thấy cách trình bày.

**Bài 2.** B có `30000000 / 280000000 = 0.107142857…`, khoảng 10,71%, xanh. Nếu dùng mẫu số tổng, tỷ lệ sai là `30000000 / 480000000 = 0.0625`, tức 6,25%. Hai giá trị cùng xanh không làm phép tính sai trở thành đúng; khoảng cách tới ngưỡng và các quyết định sau đó đều bị bóp méo. Kiểm chứng bằng khoản mục của B, điều kiện lọc, tham số và phép tổng hợp được kiểm tra bởi người có quyền phù hợp. Không cần hiển thị dòng A cho người dùng B; kiểm tra truy cập và kiểm tra mô hình có thể tách vai trò.

**Bài 3.** Cả hai đều có thể hiển thị 30,00%. `0.29996 ≤ 0.30` và lớn hơn W nên vàng; `0.30004 > 0.30` nên đỏ. Actual đúng `0.30` là vàng theo hợp đồng. Cho người dùng xem tỷ lệ đủ chữ số và biên thực tế; không hạ precision của phép tính chỉ để màu khớp con số rút gọn.

**Bài 4.** A: C 630 triệu, W 810 triệu; actual 850 triệu nên xanh, dù chưa đạt target 900 triệu. B: C 420 triệu, W 540 triệu; actual 420 triệu bằng C nên vàng. Tổng: target 1,5 tỷ, C 1,05 tỷ, W 1,35 tỷ; actual 1,27 tỷ nên vàng. Giữ ngưỡng cũ của A là C 560 triệu và W 720 triệu vẫn cho A xanh ở actual hiện tại, nhưng không còn đúng hợp đồng kế hoạch mới. Với actual khác, cấu hình lỗi có thể đổi trạng thái. Điều kiện nghiệm thu mẫu: khi lọc A và tháng kế tiếp, target trả về 900 triệu VND, C 630 triệu và W 810 triệu; khi chuyển B hoặc A+B, cả actual và ngưỡng phải được tính lại cho đúng cùng phạm vi và kỳ, không lặp kế hoạch theo số chứng từ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một doanh thu thấp hơn target vẫn có thể xanh mà không phải lỗi?
2. Nhìn thấy ký hiệu `%` có đủ để quyết định nhập ngưỡng 0.30 hay 30 không?
3. KPI giảm tốt trả 0 từ một phép chia 0/0 đã được thay thế bằng 0. Có thể kết luận tốt không?
4. Tại sao một lần thay Goal Type phải chạy lại cả bộ ca biên?
5. Tile đỏ có chứng minh người phụ trách đã nhận notification không?

<details>
<summary>Đáp án và giải thích</summary>

1. Không phải mọi hợp đồng dùng target làm biên xanh. Trong hợp đồng tăng tốt của bài, xanh bắt đầu tại W, còn target là mức mong muốn riêng. Cần hiển thị chênh lệch để không đánh đồng “chưa cần cảnh báo” với “đã đạt kế hoạch”.
2. Không. Phải biết công thức measure trả tỷ lệ 0–1 hay phần trăm 0–100, và trường ngưỡng là fixed value hay tỷ lệ tương đối với measure tham chiếu. Nhãn hiển thị không xác định các điều đó.
3. Không. 0/0 không xác định theo công thức đang dùng. Nếu doanh nghiệp muốn một quy tắc đặc biệt cho trường hợp không có nợ mở, phải định nghĩa, phê duyệt và trình bày rõ; không ngầm coi lỗi hoặc không có mẫu số là thành tích tốt.
4. Chiều so sánh quyết định thứ tự C/W, miền tốt/xấu và vị trí dấu bằng. Một bộ số hợp lệ cho tăng tốt có thể không hợp lệ cho giảm tốt. Cần kiểm cả biên và miền giá trị, không chỉ actual hiện tại.
5. Không. Màu và việc gửi thông báo là các kết quả khác nhau. Cần kiểm khả năng sản phẩm, cấu hình gửi, người nhận và bằng chứng vận hành riêng; không suy gửi thành công từ một màu đỏ.

</details>

## Checklist nghiệm thu cấu hình

- [ ] Định nghĩa measure và cách tổng hợp có thể lần về chứng từ hoặc số dư nguồn.
- [ ] Actual và target/ngưỡng cùng phạm vi, kỳ và quyền truy cập phù hợp.
- [ ] Tiền tệ, đơn vị, loại tỷ giá và ngày quy đổi đã rõ nếu có quy đổi.
- [ ] Phân biệt giá trị gốc với scale và precision hiển thị.
- [ ] Measure tỷ lệ đã chốt thang 0–1 hay 0–100; Value Type không bị hiểu nhầm.
- [ ] Goal Type phản ánh chiều tốt thực sự trong miền hợp lệ.
- [ ] Bảng quyết định có toán tử và dấu bằng ở từng biên, không có khoảng trống hoặc chồng lấn.
- [ ] C/W/target có thứ tự hợp lý; ngưỡng lấy từ measure không bị nhân lặp sau join.
- [ ] Các ca dưới, bằng và trên biên đã được so với preview và runtime.
- [ ] Null, không có dòng, mẫu số 0, dữ liệu cũ và query lỗi không bị coi là đạt.
- [ ] Tile và drill-down đối chiếu được số, đơn vị, kỳ và filter, kể cả tài khoản bị giới hạn phạm vi.
- [ ] Hồ sơ có nguồn phê duyệt ngưỡng, phiên bản, ngày hiệu lực và bằng chứng kết quả; không khẳng định thông báo đã gửi nếu chưa kiểm riêng.

**Điểm cần nhớ:** một ngưỡng chỉ có ý nghĩa khi gắn với đúng đại lượng và đúng chiều so sánh. Kiểm chứng từ chứng từ đến actual, từ actual đến biên, rồi mới tin màu trên Fiori.

## Tài liệu tham khảo

Các nguồn dưới đây giải thích những phần khác nhau của sản phẩm. Chọn đúng edition/release trước khi áp dụng. Tài liệu Smart Business đời cũ có giá trị giải thích mô hình, không thay thế hướng dẫn hiện hành của hệ thống triển khai.

1. [SAP Learning — Creating KPIs and Reports](https://learning.sap.com/courses/discovering-sap-s-4hana-embedded-analytics/creating-kpis-and-reports_e34092fc-ea11-48ac-b3e3-4813e159832f): quan hệ measure, ngữ cảnh KPI và các kiểu nguồn ngưỡng.
2. [SAP Help — Creating a KPI, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a630d57fc5004c6383e7a81efee7a8bb/fd638ce2b59c4a1bba87750183e658cf.html?locale=en-US&version=2608.500): Goal Type, threshold, preview và trạng thái của KPI trong phạm vi tài liệu này.
3. [SAP Help — Create Evaluation, Smart Business](https://help.sap.com/saphelp_ssb/helpdata/en/fa/1d805554edb75de10000000a423f68/content.htm?no_cache=true): ngưỡng cố định, measure, phần trăm tương đối và định dạng số trong mô hình evaluation được mô tả.
4. [SAP Developer Center — Custom Reporting KPI Creation](https://developers.sap.com/tutorials/abap-custom-reporting-kpi-creation/): ví dụ phân tách KPI, evaluation, tile và drill-down; không mặc định catalog hay màn hình của tutorial có trên mọi hệ thống.
5. [SAP Help — Configuration Settings: Collection Progress](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/5554485835159144e10000000a4450e5.html): một ví dụ cần hiểu đúng tỷ lệ gốc 0–1.
6. [SAP KBA 2944890 — KPI tiles return “Enter the threshold values in the correct order”](https://userapps.support.sap.com/sap/support/knowledge/en/2944890): phần xem trước ghi nhận triệu chứng lỗi thứ tự ngưỡng; nội dung đầy đủ có thể yêu cầu đăng nhập.
7. [SAP KBA 3573022 — KPI tiles with errors in Fiori Launchpad](https://userapps.support.sap.com/sap/support/knowledge/en/3573022): phần xem trước ghi nhận lỗi tile, trong đó có chuyển đổi tiền tệ/đơn vị; không dùng phần công khai để suy một cách sửa duy nhất.

