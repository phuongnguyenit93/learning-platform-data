# Chọn truy cập từ xa hoặc lưu cục bộ theo tải và độ mới

> **Trọng tâm bài học:** Chọn đường đọc từ xa hoặc lưu cục bộ bằng bằng chứng về đúng dữ liệu, độ mới, tải nguồn và phạm vi người xem. **Nguyên tắc cốt lõi:** Kiểm riêng từng cửa bắt buộc trên đúng bản đang được tiêu thụ; một median tốt, một nhãn real-time hay một tổng khớp không bù được dữ liệu cũ, sai khóa hoặc sai quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt federation, remote-table replication, replication flow và persisted view để xác định đúng nơi dữ liệu được đọc hoặc lưu.
2. Lập hợp đồng cho dashboard và tra cứu ít dùng, ghi rõ grain, currency, persona, ngưỡng độ mới và ranh giới đo.
3. Tính lại bộ số S0/S1 và kiểm thêm, sửa, xóa theo khóa để bác bỏ bản local sai hoặc chưa đầy đủ.
4. So tải tương tác, CPU giờ, peak theo phút, median và dung lượng mà không đánh đồng các đơn vị.
5. Tính tuổi nguồn của output và cận thiết kế theo giả định lịch; phân biệt một ảnh chụp đạt với bằng chứng vận hành.
6. Viết quyết định PoC có điều kiện, giữ ngoại lệ, trách nhiệm bản sao và phạm vi quyền khi đổi đường đọc.

Một báo cáo có thể mất sáu giây khi đọc từ xa và chỉ mất một giây khi đọc bản lưu trong Datasphere. Nhưng nếu bản lưu đã cũ mười tám phút trong khi nghiệp vụ chỉ chấp nhận mười phút, phương án nhanh hơn vẫn chưa đạt. Ngược lại, một truy vấn đọc trực tiếp nguồn không tự chứng minh mọi bảng tham gia cùng một mốc dữ liệu hoặc mọi người xem đang dùng đúng danh tính.

Trong **SAP Data Analytics**, quyết định ở bài này là chọn đường cung cấp dữ liệu cho một sản phẩm phân tích có thể đối chiếu về chứng từ SAP. Công việc không dừng ở lựa chọn `Remote` hay `Replicated`: cần xác định nguồn chịu bao nhiêu tải, số đang xem mới tới đâu, quyền được thực thi ở đâu và khi có lỗi thì người dùng được phép tiếp tục xem điều gì.

> **Phạm vi thực hành:** Tất cả tên đối tượng, persona, chứng từ, thời gian, tải, dung lượng và kết quả đo dưới đây là dữ liệu tổng hợp. Bài không yêu cầu tạo connection, bật replication, chạy thử tải, đổi quyền hoặc truy cập SAP thật. Oracle chỉ xử lý hằng số trong bộ nhớ; kết quả của nó không phải biên bản nghiệm thu tenant.

Sau khi học, người học cần lập được một hồ sơ chọn đường đọc có điều kiện, với bốn phần đi cùng nhau: **đúng dữ liệu, đủ mới, chịu được tải và đúng phạm vi truy cập**. Không dùng điểm trung bình để bù một điều kiện bắt buộc đã thất bại.

### Luồng chọn đường đọc có cổng dừng

```mermaid
flowchart TD
    A["Chốt sản phẩm, persona và hợp đồng số liệu"] --> B["Tra nguồn, feature và quyền lưu được hỗ trợ"]
    B --> C["Xác định federation, replica, flow hoặc persisted view"]
    C --> D["Đối chiếu khóa, thuộc tính và tiền theo currency"]
    D --> E{"Đúng dữ liệu và đúng phạm vi?"}
    E -->|"Chưa"| F["Giữ ngoại lệ, chưa chấp nhận ứng viên"]
    E -->|"Có"| G["Xác nhận mốc nguồn của chính output đang xem"]
    G --> H["So độ mới, median, tải giờ, peak và tài nguyên"]
    H --> I{"Mọi cửa bắt buộc đủ bằng chứng?"}
    I -->|"Chưa"| F
    I -->|"Có"| J["Lập quyết định cho đúng dashboard hoặc tra cứu"]
    J --> K["Ghi owner, fallback, retention và phần runtime chưa kiểm"]
    F --> L["Chỉ thử lại sau xử lý hoặc thay đổi được duyệt"]
```

Sơ đồ là trình tự kiểm chứng của ACCESS-04, không phải luồng tự động của SAP. Nhánh chưa đạt không tự đổi chế độ hay nới quyền; nhóm giữ bằng chứng ở đúng cửa và chỉ tiếp tục trong kế hoạch đã được phê duyệt.

## 1. Tên đối tượng không nói đủ nơi dữ liệu được đọc

### 1.1. Remote table đang federate

Remote table là đối tượng đại diện cho dữ liệu nguồn trong Datasphere. Ở chế độ truy cập từ xa, việc sử dụng dữ liệu có thể dẫn tới yêu cầu đọc ở nguồn; metadata có trong Datasphere không có nghĩa các dòng đã được sao chép vào đây. SAP Learning phân biệt đường federation này với replication trong [Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f).

Trong hồ sơ kiểm chứng, ghi **trạng thái truy cập thực tế**, không suy từ tiền tố `RT_`. Với cùng tên `RT_DOC`, một lần đọc có thể đi qua nguồn, một lần khác đọc replica sau một thay đổi được duyệt. Nếu chỉ lưu SQL mà không lưu trạng thái này, người rà soát có thể không tái lập được kết quả hiệu năng hoặc độ mới.

Cũng không lấy chữ “trực tiếp” làm cam kết “không có độ trễ”. Đường đọc còn có thời gian chờ nguồn, mạng, xử lý ở Datasphere và lớp tiêu thụ. Một visual đã có cache hoặc không phát sinh truy vấn mới không trở thành bản đọc nguồn mới chỉ vì remote table bên dưới vẫn ở chế độ Remote.

### 1.2. Remote table đã replicate

Khi remote table có dữ liệu được replicate, đường đọc dùng replica trong Datasphere. Một snapshot không tự nhận mọi thay đổi sau đó; cần phân biệt snapshot theo yêu cầu, theo lịch và cơ chế cập nhật thay đổi được hỗ trợ. `Data Access`, lịch và trạng thái lượt chạy là ba loại bằng chứng khác nhau, như được mô tả tại [Monitoring Remote Tables](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/4dd95d7bff1f48b399c8b55dbdd34b9e.html).

Ý nghĩa kiểm soát của ba nhận định sau không giống nhau:

- “Có một lịch mỗi mười lăm phút”: mô tả ý định chạy.
- “Lượt mới nhất kết thúc thành công”: mô tả một lần thực thi theo công cụ.
- “Bản báo cáo đang dùng chứa đủ thay đổi đến mốc 09:15”: mô tả dữ liệu đã được kiểm và được chấp nhận.

Một nhãn lịch không thay thế hai bằng chứng còn lại. Ngay cả khi tên trạng thái có chữ real-time, hồ sơ vẫn cần mốc đã áp dụng, trạng thái cập nhật và phép đối chiếu số liệu.

### 1.3. Replication flow không phải nút khác tên của remote table replication

Replication flow là một đối tượng luồng nạp riêng, có nguồn, đích và loại nạp theo khả năng kết nối. SAP Learning mô tả các loại Initial Only, Initial and Delta, Delta Only và khuyến nghị công cụ này cho nạp dữ liệu khối lượng lớn trong [Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2). Không mặc định mọi tổ hợp nguồn–đích hỗ trợ cả ba loại.

Đối với quyết định của bài, cần phân biệt rõ:

| Đường cung cấp | Đơn vị cần theo dõi | Bằng chứng dữ liệu cần có |
|---|---|---|
| Remote table, federation | Remote table, connection và yêu cầu đọc nguồn | Mốc dữ liệu thật sự được trả cho truy vấn |
| Remote table, snapshot | Replica và từng lượt full load | Snapshot hoàn chỉnh đã được chấp nhận |
| Remote table, real-time khi được hỗ trợ | Khởi tạo và dòng thay đổi | Mốc đã áp dụng, độ trễ, trạng thái lỗi và kiểm thay đổi |
| Replication flow tới local table | Flow, từng đối tượng nguồn–đích và loại nạp | Baseline, thay đổi thêm/sửa/xóa và checkpoint của đích |
| Persisted view | Kết quả một view và từng lần làm mới | Mốc của mọi đầu vào cùng phiên bản logic tạo kết quả |

`Initial Only` là bản nạp một lần, không nên được giới thiệu như một đường cập nhật liên tục. `Delta Only` cũng không được xem là cách tạo đầy đủ baseline từ một đích rỗng. Khả năng có trong tài liệu sản phẩm là một cửa; sự phù hợp của baseline cụ thể là cửa khác.

### 1.4. Persisted view là lưu kết quả ở một điểm trong mô hình

Persist view lưu kết quả của một view, có thể nằm trên remote table hoặc các đối tượng đã tích hợp. Nó không đồng nghĩa bật CDC ở nguồn và không tự duy trì một lịch sử khóa sổ. SAP phân biệt các thành phần này trong [Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md).

Ví dụ, một replica được cập nhật đến S1 nhưng view tổng hợp cuối vẫn được tạo từ S0 thì người xem cuối vẫn có số S0. Việc tăng tần suất nạp vào replica chưa chứng minh độ mới của persisted view đã thay đổi.

Điểm lựa chọn vì vậy có thể là:

1. Giữ nguồn từ xa và đọc tính toán khi cần.
2. Nạp đầu vào vào local table rồi tính toán khi đọc.
3. Lưu kết quả ở một lớp biến đổi phù hợp.
4. Kết hợp các điểm trên, nhưng mỗi bản lưu phải có lý do và trách nhiệm.

Không thêm cả replica, local table và persisted view chứa cùng dữ liệu chỉ vì mỗi công cụ đều có một nút “lưu”. Cần ghi số bản sao, mục đích và điều kiện bỏ từng bản.

## 2. Bắt đầu bằng hợp đồng báo cáo, không bằng tốc độ một truy vấn

### 2.1. Sáu câu hỏi bắt buộc

Trước khi so phương án, viết một hợp đồng đủ trả lời:

| Câu hỏi | Ví dụ yêu cầu có thể kiểm chứng | Cách phát biểu chưa đủ |
|---|---|---|
| Cần số gì? | NET/COST có dấu từ chứng từ POSTED, theo công ty và currency | “Doanh thu mới nhất” |
| Grain nào phải giữ? | Một dòng theo khóa nguồn–client–công ty–năm–chứng từ–item | “Có đủ dòng” |
| Mới tới đâu? | Tuổi nguồn không quá 10 phút ở thời điểm người xem quan sát | “Real-time” |
| Chấp nhận tải nào? | Số request nguồn/phút và ngân sách CPU nguồn tách riêng | “Không làm chậm ERP” |
| Ai được xem? | U_A chỉ A100; U_AB chỉ A100/B200 qua đường đã duyệt | “Có đăng nhập” |
| Khi lỗi thì sao? | Hiện mốc bản cũ; quá ngưỡng thì ngừng công bố như số hiện hành | “Tự fallback” |

Đây là ví dụ hợp đồng của tình huống, không phải thông số mặc định hoặc SLA của SAP. Thực tế cần chủ nghiệp vụ và chủ nguồn xác nhận từng điều kiện trước khi thu số.

### 2.2. Chốt đúng khả năng sản phẩm

Tài liệu [Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) là điểm tra theo loại connection và feature. Cần đối chiếu thêm release nguồn, loại object và các điều kiện riêng; không suy rằng hỗ trợ remote table đồng nghĩa hỗ trợ CDC hoặc replication flow cho cùng object.

Phiếu lựa chọn nên có các cột `CONNECTION_TYPE`, `SOURCE_RELEASE`, `OBJECT_TYPE`, `FEATURE`, `LOAD_TYPE`, `LIMITATION`, `EVIDENCE`, `OWNER`. Không ghi mật khẩu, token, host thật hoặc chuỗi kết nối có bí mật trong phiếu học tập.

Một ứng viên có thể bị dừng trước khi đo hiệu năng vì:

- Nguồn không cho phép lưu bản dữ liệu đó tại đích.
- Đường dự kiến không hỗ trợ loại nạp cần thiết.
- Chưa xác nhận xử lý delete hoặc thay đổi cấu trúc.
- Chưa có chủ chịu trách nhiệm baseline, checkpoint và thử lại.
- Chưa có bằng chứng phạm vi người xem sau khi dữ liệu được lưu.

Đây không phải lỗi cần “vượt qua” bằng quyền rộng hơn hay một giao diện nội bộ khác. Hồ sơ phải ghi phần chưa được chứng minh và phương án thay thế phù hợp đã được duyệt.

### 2.3. Remote Only không phải chính sách cấm mọi hình thức lưu

Với loại connection có tùy chọn này, `Remote Only` ngăn cơ chế replication trực tiếp của remote table; các đường flow được hỗ trợ là vấn đề riêng. Tài liệu [Remote Only vs Remote and Replication](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/remote-tables-in-data-access-remote-only-vs-data-access-remote-and-replication-9b9db14.md) phân biệt hai tùy chọn và phạm vi hành động.

Do đó, không dùng một nhãn kỹ thuật này làm toàn bộ chính sách bảo vệ dữ liệu. Nếu nghiệp vụ cấm giữ bản sao, hợp đồng phải kiểm mọi đường tạo bản sao được phép trong kiến trúc, kể cả local table, persisted view và hiện vật xuất. Bài không yêu cầu thử những đường ngoài kế hoạch để dò khả năng lưu.

## 3. Đo tải nguồn bằng đúng đại lượng

### 3.1. Số người dùng, số visual và số request không bằng nhau

Một lượt mở báo cáo có thể phát sinh nhiều truy vấn; một truy vấn có thể không cần đọc lại nguồn nếu đường đọc dùng bản lưu phù hợp. Cũng có thể hai visual được gộp, hoặc một bộ lọc tạo thêm lượt đọc. Không lấy số visual nhân thẳng số người dùng để tuyên bố tải đã được đo.

[SAP Remote Queries Monitor](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md) giúp xem yêu cầu federation, thời gian và kết quả liên quan. Phạm vi này không bao trùm mọi cơ chế tích hợp; chẳng hạn Data Flow không nằm trong cùng đường federation đó. Khi thiếu quyền xem, yêu cầu đầu mối được ủy quyền cung cấp bằng chứng đã giảm thiểu thay vì cấp quyền quản trị cho viewer.

Các đơn vị nên được lưu riêng:

- Lượt mở báo cáo/giờ: hành vi tiêu thụ.
- Request tới nguồn/phút: tần suất giao tiếp nguồn trong cửa sổ xác định.
- CPU-second nguồn/giờ: tổng công việc CPU, không phải thời gian đồng hồ.
- Dòng đọc, dòng trả về và byte truyền: ba phạm vi không đồng nhất.
- Thời gian đầu-cuối/giây: người dùng chờ tới điểm nào đã được định nghĩa.
- Peak processing memory: đỉnh ở nơi nào và tại thời điểm nào.
- Disk và memory storage của bản lưu: không thay cho processing memory.

Một câu “bản local không gọi nguồn” chỉ được dùng cho đúng đường truy vấn tương tác đã được kiểm. Quá trình nạp, tái khởi tạo, theo dõi thay đổi hoặc cập nhật view vẫn có thể tạo tải ở nguồn.

### 3.2. Pushdown là bằng chứng cần quan sát

Nếu bộ lọc công ty và kỳ được xử lý ở nguồn, lượng dữ liệu đi qua đường kết nối có thể giảm. Nhưng tên view hoặc việc có `WHERE` trong mô hình không đủ chứng minh điều kiện đã được đẩy đến đúng phía. Chủ vận hành cần đối chiếu hình dạng truy vấn và số liệu được phép quan sát trên đúng adapter/đường đọc.

Không mặc định bộ lọc nào cũng có thể chuyển vị trí mà không đổi nghĩa. Một bộ lọc sau aggregation, một phép lấy top, một điều kiện trên nhánh phải của left join có thể trả lời câu hỏi khác khi đưa xuống sớm. Phương án “nhanh hơn” phải giữ tập khóa, công thức, currency và ngoại lệ của hợp đồng.

### 3.3. Năm lần đo không tạo ra p95 sản xuất

Một bộ năm lần có thể dùng để tính median và khoảng quan sát. Nó không đủ chứng minh p95/p99 dưới cao tải, không thể hiện mọi tình huống cache, phục hồi hoặc biến động nguồn. Trong hồ sơ, ghi trạng thái cache, cùng câu hỏi, cùng scope, cùng mốc dữ liệu, mức đồng thời và ranh giới đo.

Không cộng CPU-time các luồng rồi gọi đó là thời gian chờ người dùng. Không lấy mức giảm số dòng truyền làm mức giảm thời gian truy vấn. Các con số có thể liên quan nhưng cần được giải thích bằng phép đo riêng.

## 4. Độ mới thuộc bản người dùng đang xem

### 4.1. Bốn mốc cần lưu

Hợp đồng học tập dùng các mốc sau, với múi giờ `UTC+07:00`:

| Trường của hồ sơ | Ý nghĩa trong bài | Không được thay bằng |
|---|---|---|
| `SOURCE_AS_OF` | Nguồn xác nhận nội dung của snapshot tới mốc nào | Ngày lớn nhất của chứng từ |
| `LOAD_COMPLETED_AT` | Lượt nạp kết thúc theo công cụ | Mốc nguồn |
| `ACCEPTED_AT` | Người/quy trình có trách nhiệm chấp nhận nội dung sau kiểm | Giờ bấm nút chạy |
| `OBSERVED_AT` | Lúc đọc phiên bản đang được hiển thị | Giờ mở một tệp cũ |

Tuổi nguồn được tính từ **mốc nguồn của chính bản đang xem**:

```text
SOURCE_AGE = OBSERVED_AT - SOURCE_AS_OF của snapshot đang được dùng
LOAD_AGE   = OBSERVED_AT - LOAD_COMPLETED_AT của bản đó
```

Hai số trả lời hai câu hỏi khác nhau. Một lượt vừa hoàn thành có thể đọc mốc nguồn cũ; một kết quả vừa vẽ lại có thể vẫn dựa trên bản nạp trước. Nếu không biết `SOURCE_AS_OF`, trạng thái là **chưa xác minh độ mới**, không phải tuổi bằng 0.

### 4.2. Tần suất lịch không bằng cận tuổi nguồn

Trong mô hình đơn giản của bài, nguồn tạo checkpoint ở đầu lượt, lịch chạy mỗi `I` phút, thời gian hoàn thành và chấp nhận tối đa `D` phút. Khi không có lỗi, không backlog và không chồng lượt, cận thiết kế trước lượt chấp nhận kế tiếp có thể tiến gần `I + D` phút. Đây là suy luận từ giả định case, không phải công thức SLA của SAP.

Nếu `I = 15` và `D = 7`, không thể bảo đảm tuổi nguồn không quá 10 phút chỉ bằng lịch đó. Trường hợp một ảnh chụp lúc 09:23 đạt ngưỡng không bác bỏ cận xấu hơn trong khoảng giữa hai lần nạp. Khi có lỗi hoặc thời gian chờ, tuổi có thể lớn hơn nữa.

### 4.3. Ghi nhận thay đổi đã áp dụng, không chỉ tiến trình Active

Một đường nạp thay đổi có thể còn hoạt động nhưng đang chậm, hoặc chưa áp dụng đủ một nhóm thay đổi cần thiết để chấp nhận snapshot. Cần biết checkpoint ở đích biểu diễn điều gì, thành phần nào cùng mốc và khi nào dữ liệu được xem là hoàn chỉnh.

Trong tình huống này, S1 là bản thay thế nguyên vẹn với manifest độc lập. Việc oracle có S1 không có nghĩa mọi nguồn SAP hỗ trợ chọn một snapshot tương tự. Khả năng tái lập cùng checkpoint ở hệ thống thật là điều cần xác minh riêng.

## 5. Sản phẩm mẫu: ACCESS-04 cho dashboard và tra cứu

### 5.1. Hợp đồng trước khi chọn phương án

Nhóm phân tích cần một dashboard kiểm soát NET/COST của chứng từ kỳ 011 và một báo cáo tra cứu ít dùng. Mọi tên sau là tên thiết kế, không phải object SAP chuẩn hoặc tài nguyên đã tạo.

| Thành phần | Hợp đồng ACCESS-04 |
|---|---|
| Nguồn mô phỏng | `ERP_SYN`, client `100`, năm tài chính `2026` |
| Đối tượng logic | `SRC_DOC_ACCESS_V1`; chưa gán cho bảng/CDS/adapter thật |
| Grain | Một dòng theo source/client/company/year/document/item |
| Phạm vi nghiệp vụ | Kỳ `011`, trạng thái `POSTED`; giữ âm, 0 và mọi currency |
| Measure | `NET`, `COST` có dấu; `MARGIN = NET - COST`; tỷ lệ tính từ tổng cùng currency |
| Persona | `U_A`: A100; `U_AB`: A100/B200; không người nào được C300 |
| Dashboard | Tuổi nguồn tối đa 10 phút; median trong bộ thử mục tiêu không quá 2 giây |
| Tra cứu ít dùng | Có thể chấp nhận median tới 10 giây; vẫn phải ghi mốc và phạm vi |
| Budget nguồn | Cửa thiết kế 100 request/phút; cửa CPU và lịch nạp xét riêng |
| Khi quá ngưỡng | Không trình bày bản cũ như số hiện hành; ghi rõ mốc/trạng thái và chuyển đầu mối |
| Mức bằng chứng | Fixture kiểm tính toán; benchmark và lịch sử bên dưới đều giả lập, chưa runtime |

Nguồn không cho phép trộn USD với EUR thành một chỉ tiêu tiền chung trong hợp đồng này. Không có chuyển đổi tiền. Phạm vi persona được chốt độc lập trước khi nhận đầu ra của ứng viên.

### 5.2. Snapshot S0 có mười bốn dòng

Tất cả dòng thuộc `ERP_SYN/100`. `ITEM` là chuỗi, không phải số thứ tự dùng thay khóa. Amount trong bảng có đơn vị theo cột CUR; các số nguyên chỉ để phép kiểm dễ tái lập.

| LINE | COMPANY | YEAR | PERIOD | STATE | DOCUMENT | ITEM | CUR | NET | COST |
|---|---|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | POSTED | D100 | 10 | USD | 1000 | 600 |
| L02 | A100 | 2026 | 011 | POSTED | D100 | 20 | USD | 250 | 150 |
| L03 | A100 | 2026 | 011 | POSTED | D101 | 10 | USD | -150 | -90 |
| L04 | A100 | 2026 | 011 | POSTED | D102 | 10 | USD | 0 | 0 |
| L05 | A100 | 2026 | 011 | POSTED | D103 | 10 | EUR | 300 | 180 |
| L06 | A100 | 2026 | 011 | POSTED | D104 | 10 | USD | 100 | 70 |
| L07 | B200 | 2026 | 011 | POSTED | D200 | 10 | USD | 600 | 390 |
| L08 | B200 | 2026 | 011 | POSTED | D201 | 10 | USD | -100 | -60 |
| L09 | B200 | 2026 | 011 | POSTED | D202 | 10 | EUR | 200 | 120 |
| L10 | B200 | 2026 | 011 | POSTED | D203 | 10 | USD | 0 | 0 |
| L11 | C300 | 2026 | 011 | POSTED | D300 | 10 | USD | 400 | 240 |
| L12 | A100 | 2025 | 011 | POSTED | D400 | 10 | USD | 900 | 540 |
| L13 | A100 | 2026 | 012 | POSTED | D500 | 10 | USD | 500 | 300 |
| L14 | A100 | 2026 | 011 | DRAFT | D600 | 10 | USD | 700 | 420 |

L11 thỏa điều kiện nghiệp vụ nhưng nằm ngoài quyền cả hai persona. L12, L13, L14 giúp phát hiện sai năm, sai kỳ và sai trạng thái. Chúng không tự chứng minh chính sách quyền có hạn chế năm, kỳ hay trạng thái: đó là bộ lọc nghiệp vụ của phép thử này.

### 5.3. S1 là bản thay thế, có cả thêm, sửa và xóa

S0 có `SOURCE_AS_OF = 2026-11-30T09:00:00+07:00`. S1 có mốc `09:15:00+07:00`, được tạo từ S0 với đúng bốn thay đổi sau:

| Loại thay đổi | Dữ kiện S1 | Điều phép kiểm phải phát hiện |
|---|---|---|
| Sửa L02 | NET 270, COST 162; khóa và các thuộc tính khác giữ nguyên | Không giữ 250/150 và không thêm một khóa thứ hai |
| Xóa L06 | L06 không còn trong S1 | Không để chứng từ D104 treo trong bản local hiện hành |
| Thêm L15 | A100/2026/011/POSTED/D105/10/USD, NET 180, COST 108 | Có đúng một lần trong A100 |
| Thêm L16 | B200/2026/011/POSTED/D204/10/USD, NET 50, COST 30 | Chỉ U_AB được thấy |

S1 có 15 dòng lưu trữ: `14 - 1 + 2`. Không append toàn bộ S1 vào S0. S0 vẫn có thể được giữ như một phiên bản lịch sử riêng theo hợp đồng đã duyệt, nhưng không được lẫn vào bản hiện hành S1.

Bốn thay đổi trên tạo phép kiểm quan trọng cho đường delta: chỉ kiểm insert là chưa đủ; giữ lại L06 hoặc bỏ cập nhật L02 đều làm số sai dù tiến trình nhận được L15/L16.

### 5.4. Bộ số chuẩn theo persona và currency

| Snapshot | Persona | Tổng số dòng | Chứng từ phân biệt | CUR | NET | COST | MARGIN |
|---|---|---:|---:|---|---:|---:|---:|
| S0 | U_A | 6 | 5 | USD | 1200 | 730 | 470 |
| S0 | U_A | 6 | 5 | EUR | 300 | 180 | 120 |
| S0 | U_AB | 10 | 9 | USD | 1700 | 1060 | 640 |
| S0 | U_AB | 10 | 9 | EUR | 500 | 300 | 200 |
| S1 | U_A | 6 | 5 | USD | 1300 | 780 | 520 |
| S1 | U_A | 6 | 5 | EUR | 300 | 180 | 120 |
| S1 | U_AB | 11 | 10 | USD | 1850 | 1140 | 710 |
| S1 | U_AB | 11 | 10 | EUR | 500 | 300 | 200 |

Hai cột số dòng/chứng từ là **toàn phạm vi persona**, được lặp để đọc thuận tiện; không cộng chúng giữa các currency. Oracle bên dưới trả cả tổng phạm vi và bộ đếm riêng từng currency.

Tập khóa của U_A/S0 là L01–L06. U_A/S1 là L01–L05 và L15. Cùng sáu dòng, cùng năm chứng từ nhưng không cùng tập khóa. Đây là lý do phép kiểm số dòng và tổng không được dùng thay đối chiếu hai chiều theo khóa.

Tại S1/U_AB, USD margin rate là `710/1850 ≈ 38.378378%`; EUR là `200/500 = 40%`. Không cộng hai tỷ lệ, không lấy trung bình của chúng để tạo tỷ lệ chung khi chưa có một tiền tệ báo cáo đã được quy đổi.

### 5.5. Một dòng dấu vết tối thiểu cho mỗi kết quả

```text
RUN_ID: ACCESS04-L-S1-UA-0923
CONTRACT: DOC_ACCESS_V1
DATA_PATH: LOCAL_CANDIDATE
SOURCE_VERSION: S1
SOURCE_AS_OF: 2026-11-30T09:15:00+07:00
LOAD_COMPLETED_AT: 2026-11-30T09:20:00+07:00
ACCEPTED_AT: 2026-11-30T09:22:00+07:00
OBSERVED_AT: 2026-11-30T09:23:00+07:00
PERSONA: U_A
SOURCE_IDENTITY_EVIDENCE: synthetic manifest, not a real login
EXPECTED_KEYS: L01,L02,L03,L04,L05,L15
EXPECTED: 6 lines; 5 documents; USD 1300/780; EUR 300/180
RUNTIME: NOT_EXECUTED
```

Phiếu không chứa thông tin đăng nhập. Khi dùng hệ thống được phép, tham chiếu bằng chứng danh tính do người quản trị cung cấp thay cho việc chép credential vào kết quả.

## 6. So ba đường đọc bằng số đo giả lập

### 6.1. Tách fixture nghiệp vụ khỏi bộ đo kỹ thuật quy mô lớn

Bảng mười bốn dòng giúp kiểm số và semantics; nó không chứng minh hiệu năng của một bảng mười hai triệu dòng. Phần này là **bộ đo kỹ thuật giả lập riêng** cho một tập dữ liệu quy mô lớn có cùng loại hợp đồng nghiệp vụ. Không suy tốc độ bằng cách nhân thời gian oracle với số dòng sản xuất.

Ba ứng viên cùng được yêu cầu trả S1, cùng U_A, cùng công thức, không có sai khóa/currency trong ca chuẩn. Ranh giới thời gian là từ khi hệ thống nhận yêu cầu báo cáo đến khi bộ kết quả kiểm soát sẵn sàng, chưa bao gồm người đọc kết luận.

| Lần | R: đọc nguồn từ xa, giây | L: đọc local table, giây | V: đọc kết quả view đã lưu, giây |
|---|---:|---:|---:|
| 1 | 5.8 | 0.7 | 0.4 |
| 2 | 6.1 | 0.8 | 0.5 |
| 3 | 6.0 | 0.8 | 0.5 |
| 4 | 6.4 | 1.0 | 0.6 |
| 5 | 5.9 | 0.9 | 0.5 |
| Median | 6.0 | 0.8 | 0.5 |
| Khoảng quan sát | 5.8–6.4 | 0.7–1.0 | 0.4–0.6 |

L nhanh hơn R theo tỉ lệ median `6.0/0.8 = 7.5`, tương đương giảm khoảng `86.67%` thời gian trong bộ số. Đây không phải giảm 7,5 lần CPU nguồn, không phải p95 và không chứng minh mọi người dùng đã có cùng quyền.

V đọc nhanh nhất, nhưng còn phải trả lời: kết quả của view được tạo từ snapshot nào, có đủ chiều/khóa cho sản phẩm không và cơ chế persistence có phù hợp ranh giới bảo vệ không? Một view đã gộp theo currency không thể làm bằng chứng rằng từng chứng từ vẫn truy vết được ở cùng đầu ra.

### 6.2. Phép tính tải nguồn cho giờ bình thường

Nhật ký tổng hợp giả lập ghi nhận **8 request nguồn cho một lượt mở báo cáo R**, không suy từ số visual. Mỗi request trung bình 0,25 CPU-second nguồn và 2 MB dữ liệu truyền theo chính phạm vi đo của case.

- 30 người, mỗi người bốn lượt mở/giờ: 120 lượt mở/giờ.
- Tải R: `120 × 8 = 960 request/giờ`.
- Công việc CPU R: `960 × 0.25 = 240 CPU-second/giờ`.
- Dữ liệu truyền R: `960 × 2 = 1920 MB/giờ`.

Ứng viên snapshot L cần bốn full load/giờ. Một full load trong bộ số riêng này dùng 75 CPU-second nguồn, 640 MB truyền và 110 giây đồng hồ. Các thông số có thể thay đổi theo projection, filter, source và khối lượng; ở đây chúng là giả định đã công bố.

- CPU full load: `4 × 75 = 300 CPU-second/giờ`.
- Truyền full load: `4 × 640 = 2560 MB/giờ`.
- Các truy vấn tương tác của L không tạo remote request trong đường giả lập đã đo, nhưng full load vẫn đọc nguồn.

Vậy ở 120 lượt mở/giờ, **ít request tương tác hơn không đồng nghĩa tổng CPU hay byte ở nguồn thấp hơn**. L dùng 300 CPU-second so với 240 của R trong mô hình này. Khi trình bày lợi ích, phải nói rõ đang giảm tải tương tác hay giảm tổng công việc.

### 6.3. Điểm hòa vốn chỉ đúng trong mô hình đã chốt

Với bốn full load cố định và giữ nguyên CPU trung bình, số lượt mở hòa vốn về CPU là:

```text
300 / (8 × 0.25) = 150 lượt mở/giờ
```

Nếu có 600 lượt mở/giờ, mô hình R cho `600 × 8 × 0.25 = 1200 CPU-second/giờ`, lớn hơn 300 của lịch full load trên. Nhưng không lấy mốc 150 áp dụng cho nguồn khác: filter, cache, peak, loại truy vấn và tần suất nạp đều có thể thay đổi đường cong.

Ứng viên Initial and Delta được giao thêm một bộ quan sát giả lập: sau khởi tạo, trong cửa sổ ổn định một giờ, tổng CPU nguồn 90 CPU-second và truyền 120 MB. Chi phí initial là cửa riêng, không biến mất khỏi kế hoạch chuyển đổi. Không suy rằng mọi delta đều nhỏ: một đợt thay đổi lớn hoặc khởi tạo lại có thể làm tổng tăng mạnh.

### 6.4. Peak làm phương án khác với mức trung bình

Tại phút cao điểm, có 20 lượt mở R trong một phút. Với 8 request/lượt đã xác minh trong mô hình:

```text
20 × 8 = 160 request/phút > budget 100 request/phút
```

CPU tương ứng 40 CPU-second trong cửa sổ một phút theo giả định tuyến tính. Số đó không có nghĩa người dùng chờ 40 giây, và cũng không mô tả đỉnh memory hoặc số connection đồng thời. Case bác R cho dashboard ngay ở cửa request/phút, dù tổng CPU cả giờ chưa lớn.

Một lịch nạp cũng có peak. Trong bộ quan sát giả lập, một full load trùng tác vụ nguồn khác tạo đỉnh 44 CPU-second trên cửa sổ một phút; lịch đã điều phối chỉ còn 36. Nếu chủ nguồn đặt budget 40, phải xem cả lịch gốc và lịch mới, không chỉ số 300 CPU-second/giờ. Số điều phối này chưa chứng minh một cận freshness mới.

### 6.5. Dung lượng lưu không bằng dung lượng cần lúc chuyển đổi

Hồ sơ giả lập cho replica lớn ghi disk ổn định 6,4 GB, memory storage 1,8 GB. Khi thay bản có thể cần overlap disk 6,4 GB và dự phòng thiết kế 2 GB. Ngân sách disk riêng phần này là `6.4 + 6.4 + 2 = 14.8 GB`, không phải 6,4 GB.

Nếu thêm persisted view dùng disk 0,5 GB, ngân sách thành 15,3 GB **trong giả định phần overlap đã được bao phủ như mô tả**, không tự suy từ kích thước kết quả cuối rằng đỉnh processing nhỏ. Tài liệu [Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md) nêu các nhu cầu trung gian khi persist và ảnh hưởng của tải đồng thời.

Không dùng quota space còn trống để suy cả tenant và runtime đều đạt. Hồ sơ phải giữ cửa storage, peak xử lý và workload riêng; thiếu số ở cửa nào thì cửa đó chưa có bằng chứng.

## 7. Đọc cùng bộ số qua các mốc nạp

### 7.1. Một ảnh chụp đạt chưa đủ chấp nhận lịch

Lịch sử dưới đây là dữ kiện giả lập, không phải hành vi mặc định khi SAP gặp lỗi:

| Ca | Thời điểm quan sát | Bản được phép dùng theo manifest của ca | Tuổi nguồn | Kết luận theo ngưỡng 10 phút |
|---|---|---|---:|---|
| F01 | 09:09 | S0, đã chấp nhận lúc 09:06 | 9 phút | Đạt riêng cửa độ mới |
| F02 | 09:18 | Local vẫn S0, lượt S1 chưa được chấp nhận | 18 phút | Không công bố như số hiện hành |
| F03 | 09:23 | Local S1, hoàn thành 09:20, chấp nhận 09:22 | 8 phút | Đạt riêng cửa độ mới |
| F04 | 09:23 | View cuối vẫn lưu kết quả S0 | 23 phút | Chưa đạt dù replica đầu vào đã S1 |
| F05 | 09:18 | Remote có bằng chứng nguồn trả đầy đủ S1 | 3 phút | Đạt riêng cửa độ mới, còn cửa tải và thời gian |
| F06 | 09:30 | Lượt mới lỗi; bản còn dùng là S0 theo manifest giả lập | 30 phút | Quá hạn; không lấy giờ thử mới làm mốc nguồn |
| F07 | 09:18 | Đường delta chưa xác nhận đủ S1 | Chưa được kết luận | Chưa chấp nhận từ nhãn Active |
| F08 | 09:19 | Đường delta S1 đã qua đối chiếu độc lập | 4 phút | Đạt cửa độ mới của ca này |

Đối với F03, tuổi lần nạp là `09:23 - 09:20 = 3 phút`, trong khi tuổi nguồn là 8 phút. Nếu dùng 3 để tuyên bố dữ liệu mới ba phút, báo cáo đã đổi ý nghĩa metric.

### 7.2. Điều gì cần kiểm trước khi chấp nhận S1?

Phép thử phải chứng minh ít nhất:

1. L02 có đúng 270/162, không còn giá trị S0.
2. L06 đã biến mất khỏi bản hiện hành, không chỉ bị che trên một visual.
3. L15 có đúng một lần; L16 có đúng một lần ở U_AB và không xuất hiện ở U_A.
4. Không có khóa S0 và S1 bị append thành bản sao.
5. NET/COST theo từng khóa và từng currency đúng, không chỉ chênh thuần.
6. Nguồn, mô hình, output và quyền đều thuộc phiên bản đã chốt cho lượt này.

Nếu đường delta đã thêm L15/L16 nhưng chưa áp dụng update/delete, không nhận S1 chỉ vì đã thấy các dòng mới. Bằng chứng mốc nguồn phải liên hệ được với đầy đủ thay đổi theo hợp đồng, không dùng `MAX(changed_at)` như một chứng minh chung cho mọi dòng.

### 7.3. Không tự động đổi chế độ khi nguồn lỗi

Trong case, đường backup là bản local đã được chấp nhận trước đó, chỉ được xem ở chế độ “tham khảo có mốc” nếu chính sách cho phép. Khi quá mười phút, nó không còn đủ điều kiện mang nhãn số hiện hành của dashboard.

Một “fallback” từ local sang remote có thể gây bão truy vấn đúng lúc nguồn đang yếu; chiều ngược lại có thể đổi mốc hoặc quyền. Vì thế hồ sơ phải có quyết định trước về đường nào được dùng, ai được duyệt và người xem thấy trạng thái gì. Không bịa rằng sản phẩm tự chuyển an toàn trong mọi lỗi.

Các thao tác với remote table còn có ảnh hưởng trạng thái cần hiểu: tài liệu [Replicate Remote Table Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/replicate-remote-table-data-7e258a7.md) cảnh báo một số hành động snapshot/lịch có thể thay cơ chế cập nhật real-time đang có. Bài này chỉ yêu cầu nhận diện tác động và chuyển quản trị viên xử lý theo kế hoạch, không thực hiện thao tác thay đổi hoặc xóa replica.

## 8. Quyền đọc phải được chứng minh lại khi đổi nơi lưu

### 8.1. Ba danh tính không nên gộp thành một

Hồ sơ cần tách:

- Danh tính thực sự đọc nguồn hoặc vận hành việc nạp.
- Danh tính thực thi lớp dữ liệu được công bố trong Datasphere.
- Người xem và audience của bản báo cáo/tệp đã lưu.

Không giả định federation luôn dùng SSO của người xem, hoặc replication luôn dùng cùng tài khoản như lúc thử thủ công. Cách truyền danh tính tùy đường được hỗ trợ và cấu hình thực tế; phần chưa được xác nhận phải được ghi rõ trước phép so quyền.

Trong fixture, oracle áp policy U_A/U_AB để tạo kỳ vọng, không mô phỏng cơ chế thực thi của một tenant. Ở runtime, đọc dữ liệu bằng tài khoản rộng rồi lọc lại ở ứng dụng không phải bằng chứng rằng U_A không thể nhận dòng B200.

### 8.2. Lưu bản dữ liệu tạo thêm nghĩa vụ, không chỉ lợi ích tốc độ

Quyền ở nguồn thay đổi không tự chứng minh một bản sao đã lưu/xuất đã được thu hồi. Nếu chọn local, cần ghi rõ chủ dữ liệu, mục đích lưu, trường/công ty được duyệt, bảo vệ bản lưu, retention và ai xác nhận khi người dùng chuyển vai trò.

Với DAC, cần xét đúng điểm áp dụng và ranh giới space; không dùng một preview của người có quyền sửa làm phép thử thay cho người tiêu thụ. Tài liệu [Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) mô tả các ràng buộc bảo vệ và persistence cần đánh giá. Không gỡ kiểm soát hoặc mở rộng vai trò để đạt một tùy chọn hiệu năng.

Nếu một đường không bảo đảm được audience yêu cầu, nó thất bại ở cửa quyền dù trả đúng mọi số của U_AB. Việc dừng đó không cần chờ benchmark thêm.

## 9. Oracle tự chứa: kiểm số, thay đổi và phép tính thiết kế

Chương trình sau dùng JavaScript với các số tiền nguyên của fixture. Chỉ có dữ liệu tổng hợp trong bộ nhớ; không có URL, driver, tài khoản, SQL thật, thao tác tệp hay kết nối mạng. Trong case có cents/lẻ phức tạp, cần chọn cách biểu diễn thập phân phù hợp thay vì sao chép giả định số nguyên này.

`scope` chỉ dùng để tạo expected từ fixture. `compare` **không lọc observed theo policy trước**, vì làm vậy sẽ che dòng ngoài phạm vi. Khóa dòng là JSON của đủ thành phần đã chốt, không phải số tiền hoặc nhãn hiển thị.

```javascript
"use strict";
const raw = [
 ["L01","A100","2026","011","POSTED","D100","10","USD",1000,600],
 ["L02","A100","2026","011","POSTED","D100","20","USD",250,150],
 ["L03","A100","2026","011","POSTED","D101","10","USD",-150,-90],
 ["L04","A100","2026","011","POSTED","D102","10","USD",0,0],
 ["L05","A100","2026","011","POSTED","D103","10","EUR",300,180],
 ["L06","A100","2026","011","POSTED","D104","10","USD",100,70],
 ["L07","B200","2026","011","POSTED","D200","10","USD",600,390],
 ["L08","B200","2026","011","POSTED","D201","10","USD",-100,-60],
 ["L09","B200","2026","011","POSTED","D202","10","EUR",200,120],
 ["L10","B200","2026","011","POSTED","D203","10","USD",0,0],
 ["L11","C300","2026","011","POSTED","D300","10","USD",400,240],
 ["L12","A100","2025","011","POSTED","D400","10","USD",900,540],
 ["L13","A100","2026","012","POSTED","D500","10","USD",500,300],
 ["L14","A100","2026","011","DRAFT","D600","10","USD",700,420]
];
function row(a) {
 const [id,company,year,period,state,document,item,currency,net,cost]=a;
 return {id,source:"ERP_SYN",client:"100",company,year,period,state,
         document,item,currency,net,cost};
}
const S0=raw.map(row);
const S1=S0.filter(r=>r.id!=="L06").map(r=>r.id==="L02"
 ? {...r,net:270,cost:162} : {...r});
S1.push(row(["L15","A100","2026","011","POSTED","D105","10","USD",180,108]));
S1.push(row(["L16","B200","2026","011","POSTED","D204","10","USD",50,30]));
const policy={U_A:["A100"],U_AB:["A100","B200"]};
const lineKey=r=>JSON.stringify([r.source,r.client,r.company,r.year,r.document,r.item]);
const docKey=r=>JSON.stringify([r.source,r.client,r.company,r.year,r.document]);
function scope(rows,persona) {
 if(!Object.hasOwn(policy,persona)) throw Error("UNKNOWN_PERSONA");
 return rows.filter(r=>r.source==="ERP_SYN"&&r.client==="100"&&
   r.year==="2026"&&r.period==="011"&&r.state==="POSTED"&&
   policy[persona].includes(r.company)).map(r=>({...r}));
}
function index(rows) {
 const m=new Map();
 for(const r of rows) {
  for(const c of ["source","client","company","year","document","item",
                  "period","state","currency"])
   if(r[c]===null||r[c]===undefined||r[c]==="") throw Error("MISSING_FIELD:"+c);
  if(!Number.isSafeInteger(r.net)||!Number.isSafeInteger(r.cost))
   throw Error("UNKNOWN_OR_UNSAFE_AMOUNT:"+r.id);
  const k=lineKey(r);
  if(m.has(k)) throw Error("DUPLICATE_KEY:"+r.id);
  m.set(k,r);
 }
 return m;
}
function controls(rows) {
 index(rows);
 const byCurrency={};
 for(const r of rows) {
  const g=byCurrency[r.currency]??={lines:0,docs:new Set(),net:0,cost:0,absNet:0};
  g.lines++;g.docs.add(docKey(r));g.net+=r.net;g.cost+=r.cost;g.absNet+=Math.abs(r.net);
 }
 return {lines:rows.length,documents:new Set(rows.map(docKey)).size,
  byCurrency:Object.fromEntries(Object.entries(byCurrency).map(([c,g])=>[c,
   {lines:g.lines,documents:g.docs.size,net:g.net,cost:g.cost,
    margin:g.net-g.cost,absNet:g.absNet,rate:g.net===0?null:(g.net-g.cost)/g.net}]))};
}
function compare(expected,observed) {
 const e=index(expected),o=index(observed),missing=[],unexpected=[],attributes=[],changed=[];
 const deltaByCurrency={};
 for(const [k,r] of e) {
  if(!o.has(k)){missing.push(r.id);continue;}
  const x=o.get(k);
  if(["period","state","currency"].some(c=>r[c]!==x[c])) {
   attributes.push(r.id);continue;
  }
  const net=x.net-r.net,cost=x.cost-r.cost;
  if(net!==0||cost!==0) changed.push(r.id);
  const d=deltaByCurrency[r.currency]??={signedNet:0,absNet:0,signedCost:0,absCost:0};
  d.signedNet+=net;d.absNet+=Math.abs(net);d.signedCost+=cost;d.absCost+=Math.abs(cost);
 }
 for(const [k,r] of o) if(!e.has(k)) unexpected.push(r.id);
 return {pass:![missing,unexpected,attributes,changed].some(a=>a.length),
         missing,unexpected,attributes,changed,deltaByCurrency};
}
const assert=(v,n)=>{if(!v)throw Error("FAIL:"+n);};
function throws(fn,fragment) {
 let ok=false;try{fn();}catch(e){ok=String(e.message).includes(fragment);}
 assert(ok,"expected "+fragment);
}
function eq(a,b,n){assert(JSON.stringify(a)===JSON.stringify(b),n);}
const a0=scope(S0,"U_A"),ab0=scope(S0,"U_AB");
const a1=scope(S1,"U_A"),ab1=scope(S1,"U_AB");
eq([S0.length,S1.length],[14,15],"stored rows");
eq([controls(a0).lines,controls(a0).documents],[6,5],"A S0 keys");
eq([controls(ab0).lines,controls(ab0).documents],[10,9],"AB S0 keys");
eq([controls(a1).lines,controls(a1).documents],[6,5],"A S1 keys");
eq([controls(ab1).lines,controls(ab1).documents],[11,10],"AB S1 keys");
function money(rows,c){const g=controls(rows).byCurrency[c];return [g.net,g.cost,g.margin];}
eq(money(a0,"USD"),[1200,730,470],"A S0 USD");
eq(money(a1,"USD"),[1300,780,520],"A S1 USD");
eq(money(ab0,"USD"),[1700,1060,640],"AB S0 USD");
eq(money(ab1,"USD"),[1850,1140,710],"AB S1 USD");
eq(money(ab1,"EUR"),[500,300,200],"AB S1 EUR");
eq(money(a1,"EUR"),[300,180,120],"A S1 EUR");
assert(compare(a1,a1).pass,"baseline S1");
const stale=compare(a1,a0);
eq(stale.missing,["L15"],"stale missing insert");
eq(stale.unexpected,["L06"],"stale retained delete");
eq(stale.changed,["L02"],"stale old update");
const noZero=a1.filter(r=>r.id!=="L04");
assert(money(noZero,"USD")[0]===1300,"zero removal same net");
eq(compare(a1,noZero).missing,["L04"],"zero missing caught");
const offset=a1.map(r=>r.id==="L01"?{...r,net:r.net-25}:
                         r.id==="L02"?{...r,net:r.net+25}:{...r});
const off=compare(a1,offset);
eq(off.deltaByCurrency.USD,{signedNet:0,absNet:50,signedCost:0,absCost:0},"offset");
assert(!off.pass,"offset must fail");
const cross=a1.map(r=>r.id==="L01"?{...r,net:r.net-10}:
                        r.id==="L05"?{...r,net:r.net+10}:{...r});
const cx=compare(a1,cross);
assert(cx.deltaByCurrency.USD.signedNet===-10&&
       cx.deltaByCurrency.EUR.signedNet===10&&!cx.pass,"no cross currency offset");
throws(()=>compare(a1,[...a1,{...a1[0]}]),"DUPLICATE_KEY");
throws(()=>compare(a1,a1.map(r=>r.id==="L02"?{...r,net:null}:r)),"AMOUNT");
assert(!compare(a1,ab1).pass,"broad source is not viewer evidence");
assert(!compare(a1,a1.map(r=>r.id==="L02"?{...r,currency:"EUR"}:r)).pass,"currency");
throws(()=>controls([...a0,...a1]),"DUPLICATE_KEY");
const insertedOnly=[...a0,row(["L15","A100","2026","011","POSTED","D105","10","USD",180,108])];
assert(!compare(a1,insertedOnly).pass,"insert only is not S1");
eq(money(insertedOnly,"USD"),[1380,838,542],"missed update and delete");
const median=a=>{const b=[...a].sort((x,y)=>x-y);return b[Math.floor(b.length/2)];};
eq([median([5.8,6.1,6,6.4,5.9]),median([.7,.8,.8,1,.9]),median([.4,.5,.5,.6,.5])],
   [6,.8,.5],"medians");
eq([120*8,120*8*.25,4*75,300/(8*.25),20*8],[960,240,300,150,160],"load math");
function age(observed,asof){return (Date.parse(observed)-Date.parse(asof))/60000;}
eq([age("2026-11-30T09:18:00+07:00","2026-11-30T09:00:00+07:00"),
    age("2026-11-30T09:23:00+07:00","2026-11-30T09:15:00+07:00")],[18,8],"freshness");
console.log("ACCESS-04 fixture and arithmetic PASS; SAP runtime NOT_EXECUTED");
console.log(JSON.stringify({S0_A:controls(a0),S1_A:controls(a1),S1_AB:controls(ab1)},null,2));
```

`compare` chỉ tính delta khi hai dòng cùng khóa và cùng các thuộc tính phạm vi. Khác currency làm phép so thất bại trước trừ tiền; delta thiếu/thừa không được coi là đã đối chiếu. Khóa trùng và amount chưa biết làm dừng phép kiểm thay vì tự gộp hoặc thay 0.

Oracle không kiểm được actual identity, nguồn đã hỗ trợ CDC hay chưa, tính nguyên vẹn giao dịch nhiều bảng, trạng thái mạng, cache visual hoặc thời gian nguồn. Các cửa đó cần bằng chứng độc lập; không đổi thông báo PASS của chương trình thành trạng thái hoạt động của hệ thống.

## 10. Hồ sơ lựa chọn đầu-cuối ACCESS-04

### 10.1. Ma trận quyết định theo từng cửa

| Ứng viên | Số liệu S1 | Độ mới 10 phút | Median dashboard | Tải nguồn | Quyền/lưu trữ | Kết luận thiết kế |
|---|---|---|---|---|---|---|
| R: federation | Đạt trên fixture | Ca F05 đạt nếu mốc được xác nhận | 6,0 > 2 giây | Peak 160 > 100 request/phút | Cần xác minh danh tính đường thực | Không chọn cho dashboard theo bộ số này; còn phù hợp nhu cầu tra cứu ít dùng có điều kiện |
| L: full snapshot mỗi 15 phút | Đạt sau khi nhận đủ S1 | Không bảo đảm 10 phút với cận 22 phút của giả định | 0,8 giây | CPU giờ 300; peak tùy lịch | Có trách nhiệm bản sao mới | Chưa đạt hợp đồng dashboard dù F03 riêng lẻ đạt |
| D: Initial and Delta tới local table | Fixture có đủ test thêm/sửa/xóa | Bộ quan sát giả lập có ca 4 phút, chưa là cam kết dài hạn | Dùng bộ L để thiết kế phép thử đọc local, chưa chứng minh D runtime | Quan sát giả lập ổn định 90 CPU-second/giờ, initial riêng | Chưa xác minh khả năng nguồn/identity/retention thật | Ưu tiên PoC có kiểm soát, không ghi đã nghiệm thu |
| V: chỉ thêm persisted view cuối | Có thể đúng khi làm mới đúng mốc | Không sửa được đầu vào S0; có thể thêm độ trễ | 0,5 giây | Lượt làm mới vẫn có chi phí | Cần kiểm cơ chế bảo vệ/persistence | Chưa có lý do bắt buộc vì L đã dưới 2 giây trong bộ thử |

Bảng không cho phép D mượn thời gian của L như một kết quả đã đo. Thời gian đọc local table chỉ gợi ý cách thiết kế thử; flow, schema, indexes, load đồng thời và đường tiêu thụ thực tế của D vẫn phải được kiểm trên sandbox được phép.

### 10.2. Ba quyết định cần giải thích được

**Quyết định 1: tách dashboard khỏi tra cứu ít dùng.** R không bị tuyên bố “xấu” cho mọi sản phẩm. Nó thất bại ở yêu cầu dashboard của case nhưng có thể đáp ứng tra cứu ít dùng với budget mười giây, số truy vấn thấp và nguồn cho phép. Cùng dữ liệu không buộc mọi consumer dùng cùng điểm lưu.

**Quyết định 2: ưu tiên PoC delta, không tự chốt đường triển khai.** Lịch full snapshot mười lăm phút không đáp ứng cận mười phút đã giả định. D có lý do để thử vì giảm lặp full load và hỗ trợ hướng kiểm thêm/sửa/xóa; vẫn cần xác nhận đúng source/release/object/load type, baseline, quyền và mốc đã áp dụng. Nếu nguồn không hỗ trợ, chủ nghiệp vụ phải cân nhắc phương án khác hoặc sửa yêu cầu, không bí mật hạ ngưỡng.

**Quyết định 3: chưa thêm persistence cuối khi chưa có vấn đề được chứng minh.** L đã có median dưới hai giây trong bộ số. Thêm V có thể tăng storage, lịch làm mới và trách nhiệm snapshot. Chỉ cân nhắc khi có bằng chứng một bước tính lặp đáng lưu và cơ chế hỗ trợ phù hợp; không lưu trước rồi mới tìm lý do.

### 10.3. Gói bằng chứng mẫu để giao người rà soát

Một hồ sơ hoàn chỉnh gồm:

1. Hợp đồng ACCESS-04 và ma trận ứng viên với trạng thái từng cửa.
2. Fixture S0/S1, manifest thay đổi và kỳ vọng hai persona.
3. Kết quả oracle, đặc biệt update L02, delete L06, insert L15/L16.
4. Phiếu mốc nguồn/lượt tải/acceptance/observation của đúng output.
5. Bộ đo giả lập có đơn vị, median, tải giờ và peak tách biệt.
6. Danh sách nguồn SAP đã tra, điều kiện chưa xác minh và chủ xác nhận.
7. Kế hoạch PoC: phạm vi chỉ đọc được duyệt, cửa dừng, bằng chứng identity và cách xử lý quá hạn.

Kết luận mẫu:

```text
ACCESS-04: ưu tiên đánh giá đường Initial and Delta tới local table cho dashboard.
Không chấp nhận full snapshot mỗi 15 phút như bằng chứng đáp ứng tuổi nguồn 10 phút.
Giữ federation là ứng viên riêng cho tra cứu ít dùng nếu quyền và tải được duyệt.
Chưa có kết quả SAP runtime; mọi thời gian và tải hiện là dữ kiện học tập giả lập.
Chưa triển khai connection, flow, replica, persisted view hoặc thay đổi quyền.
Bước kiểm tiếp thuộc kế hoạch PoC do chủ nguồn/chủ dữ liệu phê duyệt.
```

### 10.4. Sản phẩm bàn giao và tiêu chí chấp nhận đầu-cuối

Đầu ra của case là **hồ sơ lựa chọn ACCESS-04**, không phải một connection đã triển khai: hợp đồng mục 5.1, fixture và bộ số mục 5.2–5.5, các phép đo giả lập mục 6–7, ma trận quyết định mục 10.1 và kết luận đã điền mục 10.3. Ba quyết định ở mục 10.2 giải thích vì sao tách consumer, ưu tiên thẩm định delta và chưa thêm persisted view. Oracle mục 9 là phần kiểm tính toán có thể tái lập của gói; người rà soát vẫn phải giữ trạng thái runtime chưa thực hiện.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| S1/POSTED/kỳ 011 và từng persona được duyệt | So khóa hai chiều, tần suất, thuộc tính và NET/COST trước tổng hợp | U_A đúng L01–L05/L15, 6 dòng/5 chứng từ, USD 1300/780 và EUR 300/180; U_AB đúng 11 dòng/10 chứng từ, USD 1850/1140 và EUR 500/300. L02 đã sửa, L06 vắng, L15/L16 chỉ có trong phạm vi tương ứng |
| Ca độc lập F02 hoặc F03 tại thời điểm đã nêu | Tính tuổi nguồn từ manifest của output, không từ giờ nạp | F02/S0 lúc 09:18 có tuổi 18 phút nên chưa đạt ngưỡng 10; F03/S1 lúc 09:23 có tuổi nguồn 8 và tuổi tải 3 phút. Chỉ nhận riêng cửa độ mới của F03, chưa nhận cả lịch hay toàn ứng viên |
| Bộ đo giả lập R/L/V và budget dashboard | So median cùng ranh giới, request peak và cận lịch riêng từng ứng viên | Median 6/0,8/0,5 giây không thay bằng chứng tải; R peak 160 vượt 100 request/phút. Lịch L có cận gần 22 phút nên không bảo đảm 10. Không chọn hai phương án này cho dashboard chỉ vì một cửa khác đạt |
| Đề xuất D và nhu cầu tra cứu ít dùng | Rà điều kiện source/object/load type, baseline, identity, quyền lưu và ngoại lệ | D chỉ được ưu tiên PoC; tra cứu R giữ quyết định riêng. Chưa có runtime thì không ghi đã nghiệm thu, không mượn thời gian của L làm số đo D và không gỡ bảo vệ để bật persistence |

Các hàng là ca riêng, không cộng dồn hoặc dùng kết quả của persona này thay persona khác. Thiếu mốc nguồn, sai khóa, amount chưa biết, chưa rõ danh tính hoặc không xác nhận được quyền lưu đều làm cửa tương ứng chưa đạt; dừng công bố như số hiện hành hoặc giữ chưa xác minh theo hợp đồng, thay vì sửa dữ liệu hay tự chuyển đường.

## 11. Bộ kiểm thử phải chạy lại khi đổi đường đọc

Mỗi hàng là một ca độc lập bắt đầu từ baseline đã nêu, không cộng dồn các biến thể.

| Ca | Điều thay đổi | Kỳ vọng kiểm chứng được |
|---|---|---|
| A01 | S0/U_A qua đường đã chốt | 6 dòng/5 chứng từ; USD 1200/730, EUR 300/180 |
| A02 | S1/U_A | Đủ L01–L05/L15; USD 1300/780, không còn L06 |
| A03 | S1/U_AB | 11 dòng/10 chứng từ; USD 1850/1140, EUR 500/300 |
| A04 | Chỉ thêm dòng mới vào bản S0, bỏ qua update/delete | Không đạt; USD U_A thành 1380/838 thay vì 1300/780 |
| A05 | Bỏ L04 số tiền 0 khỏi S1/U_A | Không đạt độ phủ dù tiền không đổi; còn 5 dòng/4 chứng từ |
| A06 | L01 giảm 25 USD, L02 tăng 25 USD | Signed delta 0 nhưng abs delta 50 USD; không đạt |
| A07 | L01 giảm 10 USD, L05 tăng 10 EUR | Tách delta hai currency; không bù thành 0 |
| A08 | Append toàn bộ S1 vào S0 | Chặn khóa trùng trước so tiền; không SUM/DISTINCT để làm sạch |
| A09 | U_A nhận kết quả U_AB | Không đạt phạm vi vì có dòng B200; không lọc observed để che |
| A10 | NET L02 chưa biết | Dừng công bố tổng đầy đủ; không thay NULL thành 0 |
| A11 | L02 bị đổi nhãn currency sang EUR | Không đạt thuộc tính; không trừ USD với EUR |
| A12 | Local S0 còn dùng lúc 09:18 | Tuổi nguồn 18 phút; không đạt ngưỡng 10 |
| A13 | Local S1 lúc 09:23, completed 09:20 | Tuổi nguồn 8, tuổi tải 3; phải ghi đúng cả hai |
| A14 | Replica S1 nhưng persisted output S0 lúc 09:23 | Output tuổi 23 phút; không kế thừa mốc replica |
| A15 | Dashboard dùng R ở peak 20 lượt/phút | 160 request/phút vượt budget 100 trong giả định |
| A16 | Lịch snapshot I=15, D=7 phút, không lỗi | Cận thiết kế gần 22 phút; chưa bảo đảm ngưỡng 10 |
| A17 | D còn Active nhưng chưa xác minh checkpoint | Chưa chấp nhận đầy đủ S1 từ trạng thái tiến trình |
| A18 | Nguồn hoặc consumer đổi quyền sau nạp | Cần lượt xác minh đúng persona/phiên bản; không suy bản sao tự thu hồi |

Nếu chỉ có đầu ra tổng hợp, giữ kiểm nhóm tương ứng nhưng giới hạn kết luận ở mức đó. Khi hợp đồng cần so từng khóa mà không có bằng chứng chi tiết được phép, hồ sơ là chưa đủ bằng chứng; không dựng lại chi tiết từ tổng.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Chọn local chỉ vì median nhỏ | Bỏ mốc output; bản S0 lúc 09:18 đã cũ 18 phút dù đọc nhanh | Kiểm manifest và tuổi nguồn trước khi nhận latency; giữ trạng thái quá hạn của F02 |
| Dùng tên remote table để suy luôn đọc nguồn | Tên object không cho biết đang federation hay replica; bằng chứng tải và độ mới có thể thuộc đường khác | Lưu Data Access, phiên bản và trạng thái của đúng lượt, không suy từ tiền tố RT_ |
| Tưởng 15 phút/lần nghĩa tuổi luôn dưới 15 phút | Bỏ thời gian hoàn thành/chấp nhận; giả định I=15/D=7 cho cận gần 22 phút | Ghi I, D, checkpoint, chờ/lỗi và thử cận theo hợp đồng; không dùng F03 đơn lẻ chấp nhận cả lịch |
| Gọi nhãn real-time là độ trễ 0 | Tiến trình Active có thể chưa áp dụng đủ thay đổi S1 | Xác nhận checkpoint cùng update L02, delete L06 và insert L15/L16; chưa đủ thì giữ chưa chấp nhận |
| Chỉ nhìn request tương tác giảm | Full load vẫn đọc nguồn; ở 120 lượt, L dùng 300 CPU-second/giờ so với R 240 | Tính cả initial, nạp và tái khởi tạo; tách CPU giờ, byte và peak theo phút |
| Suy mỗi visual luôn tạo một request nguồn | Query, filter và cache làm số request khác số visual; phép nhân người dùng không phải log đo | Dùng quan sát đúng ranh giới; chỉ áp 8 request/lượt cho bộ số giả lập đã chốt |
| Append S1 vào S0 để giữ lịch sử | Trộn hai trạng thái current làm lặp khóa và tiền, trong khi L06 đáng lẽ đã xóa | Tách phiên bản lịch sử khỏi bản hiện hành; kiểm trùng khóa trước so tiền và không dùng DISTINCT tiền để che |
| Delta nhận insert nên báo đầy đủ | Bỏ update/delete cho USD U_A 1380/838 thay vì 1300/780 | Đối chiếu cả tập khóa và giá trị; chặn L06 còn thừa, L02 còn cũ rồi thử lại sau sửa được duyệt |
| Yêu cầu U_A và U_AB có cùng tổng | Hai persona có phạm vi khác; dùng số rộng làm chuẩn sẽ che vi phạm quyền | Chốt expected riêng, so vùng A100 chung và phần B200 riêng; không lọc observed trước để giấu dòng thừa |
| Tự đổi đường khi nguồn lỗi | Có thể làm bùng tải hoặc đổi mốc/danh tính ngoài hợp đồng | Theo fallback đã duyệt; quá hạn thì hiện rõ mốc/trạng thái, không mặc định remote và local thay được nhau |
| Gỡ DAC để bật persistence | Đánh đổi yêu cầu bảo vệ lấy tính năng hiệu năng, chưa chứng minh audience đúng | Dừng ứng viên đó; nhờ chủ kiến trúc xét đường hỗ trợ vẫn giữ bảo vệ và quyền lưu đã duyệt |
| Lấy PASS oracle làm SAP PASS | Chương trình chỉ tính trên hằng số, không biết actual identity, mạng hay runtime | Ghi riêng tính toán, quan sát giả lập và phần sandbox chưa kiểm; không biến fixture thành chứng nhận tenant |

## Bài thực hành

### Bài 1. Chọn đúng bản để so

Lúc 09:18, remote có manifest S1; local vẫn có manifest S0. Người kiểm nói local sai vì thấp hơn 100 USD ở U_A. Hãy nêu phần nào là khác mốc, phần nào cần kiểm sau khi cùng mốc. Tính tuổi nguồn của từng bản theo dữ kiện case và kết luận riêng về cửa độ mới.

### Bài 2. Đường delta bỏ qua sửa và xóa

Một observed giả lập được tạo bằng cách giữ a0 rồi thêm L15, chưa sửa L02, chưa xóa L06. Tính số dòng/chứng từ, USD NET/COST và so với U_A/S1. Chỉ ra danh sách khóa thiếu/thừa và giá trị thay đổi; không đề xuất sửa amount thủ công.

### Bài 3. Đúng tổng chưa đúng dữ liệu

Bắt đầu từ U_A/S1. Ca A bỏ L04. Ca B giữ đủ khóa nhưng giảm NET L01 25 và tăng NET L02 25. Tính số dòng/chứng từ và delta của từng ca, nêu phép kiểm nào sẽ chặn. Không cộng dồn hai ca.

### Bài 4. So tải theo giờ và theo phút

Dùng 8 request/lượt, 0,25 CPU-second/request và bốn full load mỗi giờ × 75 CPU-second. Tính tải ở 120 và 600 lượt mở/giờ, điểm hòa vốn CPU. Sau đó xét phút có 20 lượt mở và budget 100 request/phút. Có được dùng kết luận mức giờ để bỏ qua peak không?

### Bài 5. Sửa giả định độ mới

Một nhóm đề nghị giữ full snapshot I=15 phút vì tại 09:23 bản S1 mới tám phút. Với D=7 phút của mô hình đơn giản, giải thích vì sao luận điểm chưa đủ. Nếu đề nghị I=5, D=7 thì cận thiết kế là bao nhiêu, có bảo đảm ngưỡng 10 không? Nêu ít nhất hai bằng chứng còn cần ngoài phép cộng.

### Bài 6. Viết quyết định có giới hạn

Viết một kết luận ngắn cho ACCESS-04: phân biệt dashboard, tra cứu ít dùng, local snapshot, ứng viên Initial and Delta và persisted view. Kết luận phải nêu một cửa chưa đạt, một cửa chưa có bằng chứng và điều kiện giữ đúng quyền. Không dùng câu “đã triển khai thành công”.

### Tự đối chiếu bài thực hành

<details>
<summary>Gợi ý lời giải và lập luận Bài 1–6</summary>

**Bài 1:** Remote S1 có tuổi 3 phút, local S0 có tuổi 18 phút. Chênh 100 USD NET của U_A giữa S0 và S1 là biến động `+20 -100 +180`, không tự chứng minh logic local tính sai. Local chưa đạt cửa độ mới của dashboard. Khi cùng S1, phải so đủ L01–L05/L15, L02=270/162, không L06, rồi bộ tiền USD 1300/780 và EUR 300/180. Remote mới hơn vẫn còn cửa tải/quyền/thời gian.

**Bài 2:** Observed có 7 dòng/6 chứng từ; USD 1380/838, margin 542; EUR 300/180. So expected S1: không thiếu L15, nhưng thừa L06, L02 giữ giá trị cũ. L02 thiếu 20 NET/12 COST và L06 thừa 100/70 làm tổng chênh +80/+58 USD. Không cộng hai snapshot; sửa cơ chế áp thay đổi trong môi trường được phép rồi chạy lại đầy đủ.

**Bài 3:** Ca A còn 5 dòng/4 chứng từ, tiền không đổi vì L04=0; kiểm tập khóa chặn missing L04. Ca B vẫn 6 dòng/5 chứng từ; NET tổng USD giữ 1300, signed delta 0 nhưng abs delta 50 USD và hai khóa khác giá trị. COST không đổi. Cả hai không đạt; không nới dung sai từ việc tổng khớp.

**Bài 4:** R ở 120 lượt là 960 request/giờ và 240 CPU-second/giờ; ở 600 là 4800 và 1200. Snapshot cố định là 300 CPU-second/giờ, chưa tính thay đổi khối lượng hoặc initial khác mô hình. Điểm hòa vốn CPU là 150 lượt/giờ. Peak R là 160 request/phút nên vượt budget 100, không được lấy trung bình giờ hoặc CPU giờ thay thế. Cần kiểm cả peak nạp và các tài nguyên khác.

**Bài 5:** Ảnh F03 là một thời điểm; lịch I=15/D=7 có cận gần 22 phút theo giả định. I=5/D=7 vẫn có cận gần 12 phút trong mô hình không chờ, chưa bảo đảm 10. Nếu thời gian nạp thực dài hơn interval làm chồng hoặc chờ lượt thì giả định không còn đúng và cận có thể tệ hơn. Cần dữ kiện mốc snapshot lúc bắt đầu hay lúc kết thúc, thời gian chờ/backlog/lỗi, tính hoàn chỉnh nhiều object, phạm vi đọc và điều kiện nguồn. Không biến các cận lý thuyết thành SLA sản phẩm hoặc tự tăng tần suất khi chưa duyệt tải.

**Bài 6:** Một cách viết: “Theo bộ số học tập, giữ federation làm ứng viên tra cứu ít dùng, không chọn cho dashboard vì median 6 giây và peak 160 request/phút. Full snapshot 15 phút chưa bảo đảm tuổi nguồn 10 phút; ưu tiên PoC Initial and Delta nếu đúng nguồn/object/load type được hỗ trợ và có quyền lưu. Chưa cần persisted view cuối khi chưa chứng minh nút thắt tính toán; mọi ứng viên phải qua đối chiếu S1 bằng đúng persona, không dùng tài khoản rộng rồi lọc lại. Chưa có SAP runtime để nghiệm thu.”

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một remote table có metadata trong Datasphere chưa đủ kết luận dữ liệu đã nằm cục bộ?
2. `LOAD_COMPLETED_AT` vừa mới có chứng minh bản đang xem mới tới chính thời điểm đó không?
3. Tại sao giảm request tương tác về 0 chưa đủ chứng minh giảm CPU nguồn cả giờ?
4. Đối với S0→S1, vì sao kiểm insert không phát hiện đủ lỗi dữ liệu?
5. Khi NET tổng khớp, vì sao vẫn cần tập khóa và abs delta riêng theo currency?
6. Persisted view cuối có tự làm mới mốc của đầu vào cũ hoặc tự tạo lịch sử tái lập không?
7. Vì sao cùng fixture chạy đúng dưới tài khoản vận hành nạp chưa xác minh quyền của U_A?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Metadata mô tả object; Data Access thực tế cho biết đọc từ nguồn hay replica. Trạng thái có thể đổi theo cấu hình đã duyệt, nên phải lưu bằng chứng của lượt đang kiểm.
2. Không. Lượt hoàn thành có thể đọc source checkpoint cũ; output cuối có thể vẫn dùng bản trước. Tuổi nguồn lấy từ mốc của chính snapshot được hiển thị, có timezone và bằng chứng liên hệ.
3. Full load, delta, khởi tạo lại và xử lý định kỳ vẫn có thể đọc nguồn. Case snapshot dùng 300 CPU-second/giờ dù không có remote request tương tác, so với R 240 ở 120 lượt.
4. L15/L16 chỉ chứng minh phần thêm đã có. L02 còn giá trị cũ và L06 chưa xóa vẫn làm S1 sai; kiểm đủ khóa/giá trị/update/delete mới có căn cứ chấp nhận.
5. Dòng 0 có thể mất mà tổng không đổi; hai amount khác nhau có thể bù cùng currency. Không cộng delta USD/EUR; sai đơn vị là lỗi thuộc tính trước khi tính delta.
6. Không. Cần đúng đầu vào, logic, lượt làm mới và manifest riêng. Lưu kết quả hiện hành không tự tạo sản phẩm lịch sử hoặc phục hồi một source checkpoint đã mất.
7. Danh tính nguồn, tài khoản chạy nạp, danh tính tiêu thụ và audience bản sao có thể khác. Cần thử đúng đường được duyệt của U_A với kỳ vọng riêng, không dùng filter ứng dụng thay bảo vệ.

</details>

## Checklist nghiệm thu hồ sơ chọn đường đọc

- [ ] Hợp đồng tách dashboard và tra cứu; ngưỡng 10 phút/2 giây/100 request của case không bị gọi là mặc định SAP.
- [ ] Source/release/object/feature/load type cùng trạng thái federation/replica/flow/persist được xác nhận cho đúng đường đọc.
- [ ] S0/S1, model version và persona được chốt trước so số; không dùng kết quả U_AB làm bằng chứng cho U_A.
- [ ] S1/U_A đúng sáu khóa L01–L05/L15 và năm chứng từ; không còn L06, không mất L04 bằng 0.
- [ ] L02=270/162, L15/L16 đúng một lần theo phạm vi; NET/COST U_A là USD 1300/780 và EUR 300/180.
- [ ] Thiếu/thừa/trùng, NULL, sai currency và bù trừ bị chặn; delta giữ riêng từng currency, không lọc observed để che phạm vi.
- [ ] SOURCE_AS_OF thuộc chính output đang xem; source age, load age và giờ acceptance có timezone và ý nghĩa riêng.
- [ ] F02/F03/F04 được phân loại 18/8/23 phút; cận lịch I+D không bị biến thành SLA hoặc thay bằng một ảnh chụp tốt.
- [ ] Median R/L/V 6/0,8/0,5 giây cùng ranh giới; năm lần đo không bị dùng làm p95/p99 hoặc runtime D.
- [ ] Tải nguồn có request giờ/phút, CPU, byte, initial/nạp lại và peak riêng; 160 request/phút không bị trung bình giờ che.
- [ ] Storage/overlap/processing, quyền lưu, retention, identity và fallback có chủ xác nhận; không gỡ DAC hay tự đổi chế độ.
- [ ] Kết luận nêu từng cửa đạt/chưa đạt/chưa xác minh; dữ kiện synthetic và oracle tách khỏi SAP runtime chưa chạy, không có secret trong gói.

## 12. Kết luận cần mang sang hồ sơ kết nối

Chọn federation hay bản local là chọn **vị trí công việc và trách nhiệm bằng chứng**, không phải chọn một nhãn luôn tốt hơn. Truy cập từ xa đặt một phần tải và sự sẵn sàng trên đường nguồn; bản local chuyển công việc sang lượt nạp, bản sao và điều kiện chấp nhận dữ liệu.

Với ACCESS-04, ứng viên nhanh vẫn bị từ chối khi quá hạn, còn ứng viên mới vẫn bị từ chối khi vượt budget hoặc sai quyền. Sản phẩm bàn giao tốt phải giải thích được vì sao L02 thay đổi, L06 biến mất, L15/L16 xuất hiện đúng người và mốc nào thực sự nằm sau những ô tổng đó.

## Tài liệu tham khảo

Các nguồn sau là tài liệu chính thức SAP. Fixture ACCESS-04, các ngưỡng 10 phút/2 giây/100 request, phép tính tải, benchmark và quyết định PoC là nội dung học tập tự xây dựng, không phải cấu hình mặc định, số đo tenant hay chứng nhận của SAP. Các trang SAP Help tương tác không trả nội dung được đối chiếu qua chỉ mục chính thức; SAP Learning và kho SAP-docs được đọc trực tiếp. Khi triển khai phải kiểm lại đúng source, release, adapter, object, loại space và đường tiêu thụ.

1. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): phân biệt federation, snapshot và cập nhật thay đổi của remote table.
2. [SAP Help — Monitoring Remote Tables](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/4dd95d7bff1f48b399c8b55dbdd34b9e.html): Data Access, lịch, trạng thái và dữ liệu của replica.
3. [SAP Learning — Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2): công cụ nạp riêng, load type và điều kiện hỗ trợ.
4. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US): tra feature của đúng loại connection.
5. [SAP-docs — Remote Tables in Data Access Remote Only vs Remote and Replication](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/remote-tables-in-data-access-remote-only-vs-data-access-remote-and-replication-9b9db14.md): phạm vi tùy chọn Remote Only, đường flow và tránh tạo bản sao trùng mục đích.
6. [SAP-docs — Replicate Remote Table Data](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Acquiring-and-Preparing-Data-in-the-Data-Builder/replicate-remote-table-data-7e258a7.md): phân biệt thao tác snapshot/lịch/real-time và tác động thay đổi chế độ.
7. [SAP-docs — Monitoring Remote Queries](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/monitoring-remote-queries-806d7f0.md): phạm vi quan sát yêu cầu federation, runtime và thông tin số dòng.
8. [SAP-docs — Persisting and Monitoring Views](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisting-and-monitoring-views-9af04c9.md): lưu kết quả view, làm mới và các thành phần trong đường dữ liệu.
9. [SAP-docs — Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md): bộ nhớ trung gian, pushdown và công việc đồng thời.
10. [SAP-docs — Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): ranh giới kiểm soát dòng, danh tính và cân nhắc persistence.
