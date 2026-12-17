# Mapping báo cáo cũ sang ERP hoặc nền tảng phân tích

## 1. Mục tiêu của việc mapping báo cáo

Trong dự án **ERP_IMPLEMENTATION**, thay hệ thống ERP cũ không chỉ là chuyển dữ liệu và quy trình giao dịch. Doanh nghiệp còn phải bảo đảm các báo cáo đang được dùng để điều hành, kiểm soát, lập kế hoạch và ra quyết định tiếp tục cung cấp đúng thông tin sau chuyển đổi. Một báo cáo cũ có thể lấy dữ liệu từ nhiều bảng, dùng công thức tự xây dựng, áp dụng bộ lọc ngầm hoặc được chỉnh sửa thủ công trước khi gửi. Nếu chỉ sao chép tên cột và giao diện sang hệ thống mới, kết quả có thể khác về ý nghĩa dù nhìn giống nhau.

**Mapping báo cáo cũ** là quá trình phân tích từng báo cáo hiện hữu, xác định nhu cầu nghiệp vụ và logic dữ liệu của nó, sau đó ánh xạ sang báo cáo chuẩn trong ERP, báo cáo tùy chỉnh hoặc mô hình dữ liệu trên nền tảng phân tích. Kết quả cần chỉ ra báo cáo nào được giữ, thay thế, hợp nhất, thiết kế lại hoặc ngừng sử dụng; dữ liệu và công thức lấy từ đâu; ai sở hữu định nghĩa; cách kiểm tra kết quả và thời điểm chuyển đổi.

Mục tiêu không phải giữ nguyên mọi báo cáo cũ bằng mọi giá. Mục tiêu là giữ đúng quyết định nghiệp vụ mà báo cáo hỗ trợ, giảm báo cáo trùng lặp, làm rõ định nghĩa chỉ tiêu và tạo một nguồn thông tin đáng tin cậy trên ERP hoặc nền tảng phân tích.

Sau bài học, người học có thể:

1. Lập danh mục báo cáo cũ và xác định người dùng, mục đích, tần suất, mức độ quan trọng.
2. Phân tích grain, nguồn dữ liệu, công thức, bộ lọc, phân cấp và logic ẩn.
3. Quyết định báo cáo nên chuyển sang ERP native, nền tảng phân tích, hay được ngừng/hợp nhất.
4. Lập mapping từ trường, measure, dimension và quy tắc nghiệp vụ cũ sang mô hình đích.
5. Xử lý lịch sử, cutoff, dữ liệu chuyển đổi và khác biệt giữa hai hệ thống.
6. Thiết kế đối soát, kiểm thử, phê duyệt và quản lý thay đổi báo cáo.

## 2. Mapping báo cáo không chỉ là mapping cột

### 2.1. Bốn lớp cần ánh xạ

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Nhu cầu nghiệp vụ | Người dùng cần quyết định hoặc kiểm soát điều gì? | Theo dõi công nợ quá hạn để ưu tiên thu hồi. |
| Định nghĩa thông tin | Chỉ tiêu, grain, kỳ, bộ lọc và công thức có nghĩa gì? | Số dư phải thu theo hóa đơn tại ngày báo cáo. |
| Dữ liệu và logic | Trường nguồn, quan hệ, biến đổi và quy tắc tính nằm ở đâu? | Invoice balance, due date, customer, payment allocation. |
| Cách trình bày và phân phối | Ai xem, khi nào, theo quyền nào và ở dạng nào? | Báo cáo tuổi nợ theo khách hàng, gửi hàng ngày cho AR manager. |

Nếu chỉ ánh xạ cột, nhóm dự án có thể bỏ sót định nghĩa “số dư còn phải thu”, cách tính tuổi nợ, khoản ứng trước, credit note, hóa đơn bị khóa hoặc ngày dùng để phân nhóm quá hạn.

### 2.2. Phân biệt report, dashboard, extract và semantic model

- **Report:** đầu ra có cấu trúc phục vụ một câu hỏi hoặc nhiệm vụ nghiệp vụ cụ thể.
- **Dashboard:** tập hợp KPI, biểu đồ và bộ lọc để theo dõi trạng thái hoặc xu hướng.
- **Extract:** tập dữ liệu được xuất ra file hoặc giao cho hệ thống khác.
- **Semantic model:** lớp định nghĩa thống nhất measure, dimension, quan hệ và quyền truy cập để nhiều báo cáo dùng chung.
- **Operational query:** truy vấn phục vụ tra cứu hoặc xử lý giao dịch gần thời gian thực.

Một báo cáo cũ có thể được thay bằng nhiều đầu ra: ERP cung cấp danh sách giao dịch cần xử lý; nền tảng phân tích cung cấp xu hướng và so sánh lịch sử. Không nên ép một báo cáo thành một màn hình duy nhất nếu nhu cầu thực tế gồm cả vận hành và phân tích.

## 3. Lập danh mục báo cáo hiện hữu

### 3.1. Thu thập từ nhiều nguồn

Danh mục báo cáo cần được thu thập từ:

- Menu báo cáo và chức năng xuất dữ liệu của hệ thống cũ.
- File Excel, spreadsheet, macro và mẫu tính do phòng ban tự duy trì.
- Báo cáo gửi định kỳ qua email hoặc thư mục dùng chung.
- Dashboard, BI workspace, data mart và truy vấn SQL đã triển khai.
- Báo cáo phục vụ kiểm toán, thuế, quản trị, ngân hàng hoặc đối tác.
- Báo cáo được tạo thủ công từ nhiều file nguồn.

Không chỉ dựa vào menu của ERP cũ. Báo cáo quan trọng có thể tồn tại ngoài hệ thống, được người dùng vận hành như một phần của quy trình dù không có tài liệu chính thức.

### 3.2. Trường thông tin trong Report Inventory

| Trường | Nội dung cần ghi |
|---|---|
| Report ID | Mã duy nhất để quản lý xuyên suốt dự án. |
| Tên báo cáo cũ | Tên đang được người dùng nhận diện. |
| Đơn vị sở hữu | Phòng ban hoặc quy trình chịu trách nhiệm. |
| Business owner | Người quyết định định nghĩa và mục đích sử dụng. |
| User group | Nhóm người xem và nhóm thực hiện hành động từ báo cáo. |
| Business purpose | Câu hỏi hoặc quyết định mà báo cáo hỗ trợ. |
| Frequency | Real-time, hàng ngày, hàng tuần, cuối kỳ hoặc theo yêu cầu. |
| Criticality | Mức độ ảnh hưởng nếu báo cáo sai hoặc không có. |
| Source system | ERP cũ, WMS, CRM, file hoặc nguồn ngoài. |
| Data scope | Pháp nhân, đơn vị, kho, kỳ, loại chứng từ. |
| Output/channel | Màn hình, PDF, Excel, email, dashboard hoặc API. |
| Manual intervention | Bước chỉnh sửa, ghép file hoặc nhập tay. |
| Usage evidence | Tần suất truy cập, người dùng, thời điểm gần nhất. |
| Target decision | ERP native, analytics, redesign, merge, retain hoặc retire. |
| Target report/model | Mã báo cáo hoặc mô hình đích dự kiến. |
| Owner/status | Người phụ trách mapping và trạng thái phê duyệt. |

### 3.3. Đo mức độ sử dụng và mức độ quan trọng

Tần suất mở báo cáo không phải tiêu chí duy nhất. Một báo cáo ít dùng nhưng bắt buộc cho kiểm toán hoặc chốt sổ vẫn có thể có criticality cao. Ngược lại, một file được gửi hàng ngày nhưng không ai dùng để ra quyết định có thể là ứng viên ngừng hoặc hợp nhất.

Đánh giá tối thiểu:

- Số người dùng và nhóm người dùng.
- Tần suất sử dụng thực tế.
- Quyết định hoặc kiểm soát phụ thuộc vào báo cáo.
- Rủi ro nếu thiếu hoặc sai.
- Có yêu cầu pháp lý, kiểm toán hoặc hợp đồng không.
- Có báo cáo khác cung cấp cùng thông tin không.
- Có thể truy xuất trực tiếp từ ERP mới hay cần phân tích lịch sử.

## 4. Phân loại báo cáo và quyết định đích

### 4.1. Các quyết định phổ biến

| Quyết định | Khi phù hợp | Kết quả |
|---|---|---|
| **Replicate** | Báo cáo còn cần thiết và logic hiện tại hợp lệ. | Xây dựng lại với định nghĩa và kết quả tương đương đã được xác nhận. |
| **Redesign** | Báo cáo có logic cũ khó hiểu, thao tác thủ công hoặc không còn phù hợp quy trình mới. | Thiết kế lại theo nhu cầu đã xác nhận. |
| **Merge** | Nhiều báo cáo trùng câu hỏi, chỉ khác bộ lọc hoặc cách trình bày. | Hợp nhất thành một báo cáo có tham số hoặc phân quyền phù hợp. |
| **Replace** | ERP hoặc nền tảng đích có báo cáo chuẩn đáp ứng nhu cầu. | Dùng báo cáo chuẩn và kiểm thử khoảng cách. |
| **Retain temporarily** | Cần duy trì trong giai đoạn chuyển tiếp hoặc đối chiếu lịch sử. | Giữ có thời hạn, có owner và ngày kết thúc. |
| **Retire** | Không còn người dùng, mục đích hoặc nghĩa vụ lưu trữ. | Ngừng phát hành sau khi được owner phê duyệt. |

### 4.2. Chọn ERP native hay nền tảng phân tích

**ERP native reporting** thường phù hợp khi:

- Người dùng cần danh sách giao dịch và trạng thái vận hành.
- Báo cáo dùng dữ liệu hiện tại của một quy trình ERP.
- Người dùng cần drill-through tới chứng từ để xử lý.
- Kết quả cần bám sát quyền và ngữ cảnh giao dịch trong ERP.
- Yêu cầu độ trễ thấp và phạm vi dữ liệu tương đối hẹp.

**Nền tảng phân tích** thường phù hợp khi:

- Cần kết hợp nhiều hệ thống như ERP, WMS, CRM, MES hoặc dữ liệu bên ngoài.
- Cần phân tích xu hướng, so sánh nhiều kỳ, dự báo hoặc phân tích lịch sử.
- Cần mô hình dimension/fact dùng chung cho nhiều phòng ban.
- Cần dashboard quản trị, drill-down đa chiều hoặc phân tích theo thời gian.
- Cần giữ dữ liệu lịch sử đã đóng mà không đưa toàn bộ giao dịch cũ vào ERP mới.

Một số báo cáo có thể cần cả hai: ERP cung cấp danh sách công nợ cần xử lý; analytics cung cấp xu hướng tuổi nợ, tỷ lệ thu hồi và so sánh theo tháng.

### 4.3. Ma trận lựa chọn

| Tiêu chí | ERP native | Analytics platform |
|---|---|---|
| Tra cứu giao dịch hiện tại | Rất phù hợp | Có thể trễ theo lịch đồng bộ |
| Cập nhật hoặc xử lý chứng từ | Phù hợp khi có chức năng nghiệp vụ | Thường không phải nơi ghi giao dịch nguồn |
| Kết hợp nhiều hệ thống | Phụ thuộc khả năng tích hợp | Phù hợp |
| Phân tích lịch sử dài hạn | Có thể bị giới hạn bởi mô hình vận hành | Phù hợp |
| KPI và phân tích đa chiều | Có thể có nhưng phạm vi hẹp | Phù hợp |
| Drill-through về chứng từ | Thường thuận lợi | Cần liên kết về hệ thống nguồn |
| Định nghĩa chỉ tiêu dùng chung | Cần quản trị tập trung | Có thể xây semantic layer dùng chung |
| Độ trễ | Thường gần thời gian thực | Theo năng lực pipeline và lịch refresh |

Quyết định đích phải dựa trên nhu cầu, quyền, độ trễ, kiến trúc dữ liệu và chi phí vận hành. Không chọn nền tảng chỉ vì giao diện đẹp hoặc chọn ERP native chỉ vì dữ liệu đã nằm trong ERP.

## 5. Xác nhận yêu cầu nghiệp vụ trước khi mapping

### 5.1. Viết câu hỏi nghiệp vụ

Mỗi báo cáo cần trả lời rõ:

1. Ai sử dụng?
2. Họ cần quyết định hoặc hành động gì?
3. Chỉ tiêu nào cần xem?
4. Ở mức chi tiết nào?
5. Theo thời điểm nào và kỳ nào?
6. Có bộ lọc, phân quyền hoặc ngưỡng cảnh báo nào?
7. Cần dữ liệu mới đến mức nào?
8. Kết quả được dùng ở đâu sau khi xem?

Ví dụ “báo cáo công nợ” quá rộng. Yêu cầu cụ thể hơn có thể là: “AR manager xem các hóa đơn còn số dư tại ngày chốt, phân nhóm theo số ngày quá hạn, lọc theo pháp nhân và nhân viên phụ trách, drill-through tới hóa đơn để lập kế hoạch thu hồi”.

### 5.2. Xác định grain

Grain là mức chi tiết của một dòng dữ liệu. Đây là quyết định nền tảng vì nó ảnh hưởng phép cộng, phép đếm và cách liên kết.

Ví dụ:

- Một dòng cho mỗi hóa đơn.
- Một dòng cho mỗi hóa đơn và lần thanh toán.
- Một dòng cho mỗi mặt hàng, kho và ngày.
- Một dòng cho mỗi đơn hàng và trạng thái.
- Một dòng cho mỗi khách hàng và tháng.

Không cộng số dư hóa đơn từ bảng payment allocation ở grain từng lần thanh toán mà không gom đúng cấp. Điều đó có thể nhân số dư khi một hóa đơn có nhiều lần thanh toán.

### 5.3. Định nghĩa measure và dimension

- **Measure:** số lượng, số tiền, doanh thu, chi phí, số ngày, số chứng từ hoặc tỷ lệ.
- **Dimension:** thời gian, pháp nhân, khách hàng, nhà cung cấp, mặt hàng, kho, nhân viên, kênh bán hoặc loại chứng từ.
- **Filter:** điều kiện giới hạn tập dữ liệu.
- **Hierarchy:** cấp phân cấp như tập đoàn → pháp nhân → chi nhánh hoặc nhóm hàng → mặt hàng.
- **Drill path:** cách đi từ tổng hợp xuống chi tiết.

Với mỗi measure, phải ghi đơn vị, currency, dấu, cách làm tròn, thời điểm ghi nhận và cách xử lý null/zero.

## 6. Phân tích báo cáo cũ và logic ẩn

### 6.1. Tách báo cáo thành các thành phần

Đối với mỗi báo cáo, thu thập:

- Tiêu đề, cột, thứ tự và định dạng.
- Bộ lọc mặc định và bộ lọc người dùng có thể thay đổi.
- Công thức trong báo cáo, spreadsheet hoặc macro.
- Truy vấn, bảng, view, API hoặc file nguồn.
- Join condition và quan hệ giữa các bảng.
- Quy tắc loại trừ, trạng thái và ngày hiệu lực.
- Quy đổi tiền tệ, đơn vị và múi giờ.
- Bước làm sạch, sửa tay hoặc ghép dữ liệu sau khi xuất.
- Quyền truy cập và phạm vi dữ liệu.
- Ví dụ đầu ra đã được business owner xác nhận.

### 6.2. Phát hiện logic không được tài liệu hóa

Một báo cáo Excel có thể có:

- Công thức nằm ở cột ẩn.
- Filter cố định không hiển thị trên giao diện.
- Dòng tổng được sửa tay.
- Lookup sang bảng mã do một cá nhân duy trì.
- Macro loại bỏ các dòng trùng.
- Điều chỉnh ngày cuối tháng hoặc timezone.
- Ghép dữ liệu từ email hoặc file ngân hàng.

Không coi kết quả hiện tại là định nghĩa chuẩn nếu không hiểu cách tạo ra nó. Hãy hỏi owner về mục đích và xác minh bằng chứng với dữ liệu giao dịch.

### 6.3. Phân loại logic

| Loại logic | Ví dụ | Cách xử lý khi mapping |
|---|---|---|
| Logic nghiệp vụ chuẩn | Chỉ tính hóa đơn đã ghi sổ. | Đưa vào định nghĩa measure/filter. |
| Logic kỹ thuật | Join invoice header với line. | Map sang mô hình dữ liệu đích. |
| Logic làm sạch | Chuẩn hóa mã khách. | Ghi quy tắc và xử lý ngoại lệ. |
| Logic trình bày | Định dạng âm trong ngoặc. | Giữ ở lớp presentation nếu cần. |
| Điều chỉnh thủ công | Người dùng sửa tổng sau xuất. | Xác định lý do; thay bằng quy trình kiểm soát hoặc loại bỏ có phê duyệt. |
| Logic lỗi thời | Loại mã đã ngừng sử dụng. | Xác nhận có còn cần lịch sử hay không. |

## 7. Thiết kế mô hình đích và luồng dữ liệu

### 7.1. Các lớp dữ liệu tham khảo

Khi dùng nền tảng phân tích, có thể tổ chức luồng:

~~~text
ERP / WMS / CRM / MES / External
            |
            v
     Extract / Ingestion
            |
            v
      Raw / Landing
            |
            v
   Standardized / Staging
            |
            v
 Canonical / Conformed Model
            |
            v
 Semantic Model / Measures
            |
            v
 Reports / Dashboards / Extracts
~~~

ERP native report có thể đọc trực tiếp mô hình giao dịch hoặc view được hỗ trợ. Nền tảng phân tích thường cần lớp chuẩn hóa để kết hợp nhiều nguồn và quản lý lịch sử. Kiến trúc thực tế phụ thuộc năng lực nền tảng, độ trễ, bảo mật và khối lượng.

### 7.2. Xác định system of record

Với từng trường, xác định hệ thống nguồn chuẩn:

| Dữ liệu | Nguồn chuẩn có thể là | Lưu ý |
|---|---|---|
| Customer master | ERP hoặc MDM | CRM có thể giữ thuộc tính marketing riêng. |
| Supplier master | ERP hoặc MDM | Bank details cần quy trình xác minh độc lập. |
| Item/UOM | ERP hoặc MDM | WMS có thể sở hữu bin/location. |
| Sales order | ERP/Commerce tùy mô hình | Xác định hệ thống phát sinh và hệ thống quản lý vòng đời. |
| Inventory movement | ERP/WMS | Chốt owner cho quantity, location và posting status. |
| Production actual | MES | ERP có thể sở hữu costing và hạch toán. |
| Exchange rate | Nguồn tỷ giá được phê duyệt | Giữ loại tỷ giá và ngày hiệu lực. |

Không giả định một hệ thống sở hữu mọi trường. Một báo cáo có thể kết hợp customer từ MDM, invoice từ ERP và hoạt động giao hàng từ WMS.

### 7.3. Chọn data model phù hợp

Với phân tích, có thể dùng:

- **Fact table:** sự kiện hoặc số liệu ở grain xác định, ví dụ invoice line, payment allocation, inventory movement.
- **Dimension table:** mô tả khách hàng, sản phẩm, thời gian, pháp nhân, kho.
- **Snapshot fact:** số dư tại một thời điểm, ví dụ AR aging cuối ngày hoặc tồn kho cuối tháng.
- **Transaction fact:** sự kiện phát sinh, ví dụ ghi hóa đơn, thu tiền, xuất kho.
- **Bridge table:** liên kết nhiều-nhiều khi một chứng từ có nhiều đối tượng phân bổ.

Không trộn snapshot và transaction fact trong một measure nếu không định nghĩa rõ. Cộng số dư cuối ngày qua nhiều ngày thường tạo số liệu vô nghĩa.

## 8. Lập bảng mapping báo cáo

### 8.1. Cấu trúc Report Mapping

Mỗi báo cáo nên có một hồ sơ mapping gồm:

| Nhóm | Trường cần ghi |
|---|---|
| Nhận diện | Report ID, tên cũ, owner, phiên bản và trạng thái. |
| Nhu cầu | Business purpose, user, quyết định, criticality. |
| Đầu ra | Target platform, target report/model, format và refresh. |
| Grain | Mức một dòng, phạm vi thời gian và snapshot/transaction. |
| Measure | Tên, định nghĩa, công thức, đơn vị và dấu. |
| Dimension | Trường, hierarchy, code mapping và default. |
| Source | Hệ thống, object/table/API, field và system of record. |
| Transformation | Join, filter, aggregation, derivation, currency/UOM conversion. |
| Security | Role, row-level scope, masking và export. |
| Reconciliation | Tổng kiểm soát, mẫu đối chiếu và ngưỡng chấp nhận. |
| Approval | Business owner, data owner, technical owner và ngày ký. |

### 8.2. Mapping ở cấp trường

| Báo cáo cũ | Trường nguồn | Trường/mô hình đích | Biến đổi | Kiểm soát |
|---|---|---|---|---|
| AR Aging | Customer code | Customer dimension key | Map theo bảng mã và pháp nhân | Không ghép theo tên. |
| AR Aging | Invoice date | Invoice date | Giữ ngày chứng từ gốc | Kiểm tra timezone/date type. |
| AR Aging | Due date | Due date | Map theo payment term và ngày đến hạn đã ghi nhận | Đối chiếu hóa đơn mẫu. |
| AR Aging | Open amount | Open amount measure | Original amount trừ allocations/credits hợp lệ | Khớp AP/AR subledger. |
| AR Aging | Currency | Transaction currency | Map ISO/code list | Không cộng khác currency khi chưa quy đổi. |
| Inventory | Item code | Item dimension key | Map theo item ID và company scope | Kiểm tra item trùng. |
| Inventory | Warehouse/bin | Location dimension | Map warehouse và bin riêng | Không gộp kho và vị trí. |
| Inventory | Quantity | Quantity measure | Quy đổi về base UOM theo rule | Đối chiếu số lượng và conversion. |

### 8.3. Mapping ở cấp measure

Mỗi measure cần một định nghĩa chuẩn:

- Tên nghiệp vụ và mô tả.
- Grain và tập bản ghi tham gia.
- Công thức và thứ tự áp dụng điều kiện.
- Dấu dương/âm.
- Currency/UOM và cách quy đổi.
- Thời điểm ghi nhận.
- Cách xử lý null, zero, reversal và partial.
- Người phê duyệt định nghĩa.

Ví dụ “Doanh thu thuần” có thể được tính từ invoice revenue trừ credit note/return và discount theo chính sách. Không tự lấy tổng giá trị đơn hàng làm doanh thu nếu hàng chưa giao hoặc hóa đơn chưa ghi nhận.

## 9. Mapping measure, công thức và thời điểm ghi nhận

### 9.1. Doanh thu

Phải xác định doanh thu được ghi nhận tại thời điểm nào: đặt hàng, giao hàng, chuyển quyền kiểm soát hay lập hóa đơn theo chính sách kế toán. Báo cáo bán hàng theo đơn hàng có thể khác báo cáo doanh thu kế toán.

Một định nghĩa mẫu:

~~~text
Net revenue
  = Posted invoice revenue
  - Posted credit notes / returns
  - Discounts recorded against revenue
~~~

Các khoản thuế thu hộ không mặc định là doanh thu. Hủy hóa đơn, hóa đơn điều chỉnh và credit note phải được xử lý theo trạng thái và dấu.

### 9.2. Giá vốn và lợi nhuận gộp

~~~text
Gross profit = Net revenue - Cost of goods sold
Gross margin % = Gross profit / Net revenue
~~~

Phải thống nhất phương pháp giá vốn, thời điểm cập nhật valuation, chi phí mua được phân bổ, hàng trả lại và điều chỉnh cuối kỳ. Nếu giá vốn chưa được kết chuyển hoặc đang tạm tính, báo cáo phải ghi rõ trạng thái.

### 9.3. Công nợ và tuổi nợ

Số dư còn mở có thể được xác định theo công thức khái quát:

~~~text
Open amount
  = Posted invoice amount
  - Applied receipts/payments
  - Applied credit notes
  +/- Approved adjustments
~~~

Tuổi nợ có thể dựa trên ngày hóa đơn hoặc ngày đến hạn. Báo cáo phải chọn một quy tắc và đặt tên nhóm tương ứng. Với aging theo due date:

~~~text
Days overdue = Report date - Due date
~~~

Nếu số ngày âm, hóa đơn chưa đến hạn. Phải xác định ngày báo cáo dùng local date của pháp nhân hay timestamp chuẩn; không để timezone làm hóa đơn chuyển nhóm sai.

### 9.4. Tồn kho

Phải phân biệt:

- Tồn vật lý.
- Tồn khả dụng.
- Tồn đã giữ chỗ.
- Tồn đang kiểm tra chất lượng.
- Hàng đang đi đường.
- Hàng trả lại/chờ xử lý.

Không cộng tất cả trạng thái thành available stock. Measure số lượng và measure giá trị cũng cần nguồn và phương pháp valuation riêng.

### 9.5. KPI tỷ lệ và mẫu số

Mỗi tỷ lệ phải định nghĩa tử số, mẫu số, phạm vi và xử lý khi mẫu số bằng 0. Ví dụ:

~~~text
On-time delivery rate
  = Deliveries received on/before the latest approved appointment
    / Deliveries with a valid approved appointment
~~~

Không dùng ngày ERP nhận phiếu xuất thay cho ngày khách thực nhận nếu KPI đo giao hàng đúng hẹn. Thay đổi định nghĩa mẫu số có thể làm tỷ lệ khác dù dữ liệu giao dịch không đổi.

## 10. Mapping dimension, hierarchy và code list

### 10.1. Dimension chuẩn

Các dimension thường gặp:

- Thời gian: ngày, tuần, tháng, quý, năm, kỳ tài chính.
- Tổ chức: tập đoàn, pháp nhân, chi nhánh, business unit.
- Địa lý: quốc gia, vùng, tỉnh/thành, địa điểm.
- Đối tác: khách hàng, nhà cung cấp, nhóm đối tác.
- Sản phẩm: nhóm hàng, dòng sản phẩm, item, UOM.
- Vận hành: kho, vị trí, tuyến giao hàng, work center.
- Tài chính: tài khoản, cost center, profit center, project.
- Kênh: cửa hàng, online, đại lý, marketplace.

### 10.2. Hierarchy và hiệu lực theo thời gian

Một khách hàng có thể chuyển nhóm, một chi nhánh có thể chuyển pháp nhân, một mặt hàng có thể đổi nhóm. Cần xác định báo cáo lịch sử hiển thị:

- Phân cấp hiện tại (current hierarchy).
- Phân cấp tại thời điểm giao dịch (historical/as-was hierarchy).
- Cả hai để so sánh.

Nếu dùng hierarchy hiện tại cho toàn bộ lịch sử, doanh thu các năm trước có thể bị phân loại lại theo cơ cấu tổ chức mới. Nếu cần báo cáo lịch sử theo cơ cấu tại thời điểm phát sinh, phải lưu hiệu lực từ ngày/đến ngày hoặc version dimension.

### 10.3. Mapping code list

| Mã cũ | Mã đích | Quy tắc |
|---|---|---|
| WH-A | K01 | Map theo pháp nhân và địa điểm; không chỉ theo tên. |
| EA | PC | Chỉ map nếu hai mã cùng ý nghĩa đơn vị chiếc theo contract. |
| CUST-01 | BP-001 | Map bằng cross-reference đã xác nhận. |
| CLOSED-OLD | Closed | Xác định tương đương trạng thái, không chỉ dịch chuỗi. |

Không map mã chỉ vì tên gần giống. Các mã có thể khác phạm vi, ý nghĩa hoặc trạng thái hiệu lực. Giá trị không ánh xạ được phải vào exception list với owner và quyết định.

## 11. Mapping bộ lọc, tham số và phân quyền

### 11.1. Bộ lọc

Ghi rõ:

- Bộ lọc bắt buộc và bộ lọc tùy chọn.
- Giá trị mặc định.
- Phạm vi thời gian và cách xử lý khoảng ngày.
- Có bao gồm chứng từ draft, cancelled, reversed hoặc unposted không.
- Pháp nhân mặc định và quyền xem nhiều pháp nhân.
- Có loại trừ dữ liệu test hoặc dữ liệu migration không.

Bộ lọc mặc định thường là logic ẩn nhưng có ảnh hưởng lớn đến tổng báo cáo. Phải ghi vào mapping và kiểm thử.

### 11.2. Row-level security

Báo cáo có thể lọc theo pháp nhân, đơn vị, vùng, kho hoặc nhóm khách hàng. Mapping cần ghi:

- Vai trò nào được xem dữ liệu nào.
- Người quản lý có được xem tổng hợp nhiều đơn vị không.
- Có che/mask thông tin cá nhân, tài khoản ngân hàng hoặc giá mua không.
- Export có tuân theo cùng quyền với màn hình không.
- Dữ liệu trên analytics có cần tái áp dụng quyền nguồn không.

Không giả định quyền trong ERP tự động truyền sang nền tảng phân tích. Phải thiết kế và kiểm thử quyền ở cả lớp semantic model, dashboard và export.

## 12. Lịch sử, cutoff và chuyển đổi báo cáo

### 12.1. Chia dữ liệu theo mục đích

Không phải toàn bộ dữ liệu lịch sử phải được nạp vào ERP mới. Có thể chia:

- Số dư đầu kỳ và khoản mở cần tiếp tục xử lý.
- Giao dịch đang mở cần tiếp tục vòng đời.
- Lịch sử đã đóng cần tra cứu/kiểm toán.
- Dữ liệu tổng hợp phục vụ xu hướng và phân tích.
- Dữ liệu không còn mục đích hoặc hết thời hạn lưu trữ.

ERP mới thường cần master và giao dịch đang mở để vận hành. Nền tảng phân tích hoặc kho lưu trữ có thể giữ lịch sử chi tiết dài hạn. Quyết định phải xét yêu cầu kiểm toán, pháp lý, tốc độ truy vấn và chi phí.

### 12.2. Cutoff và delta

Với mỗi báo cáo, xác định:

- Snapshot date/time và timezone.
- Ngày cuối hệ thống cũ được phép phát sinh giao dịch.
- Ngày bắt đầu ghi nhận trên ERP mới.
- Giao dịch trong khoảng freeze/cutover được xử lý ở đâu.
- Delta nào được nạp bổ sung và cách tránh trùng.
- Báo cáo lịch sử và báo cáo vận hành có dùng cùng mốc không.

Nếu báo cáo cũ chốt lúc 23:59 theo giờ Việt Nam còn báo cáo đích dùng UTC, cần chuẩn hóa thời điểm trước khi so sánh. Không dùng ngày refresh của dashboard thay cho ngày nghiệp vụ.

### 12.3. So sánh song song

Trong thời gian chuyển tiếp, chạy báo cáo cũ và mới trên cùng snapshot hoặc cùng tập giao dịch. Nếu không thể dùng cùng snapshot, phải giải thích và lượng hóa khác biệt do thời điểm trích xuất.

## 13. Đối soát báo cáo cũ và mới

### 13.1. Ba lớp đối soát

**Lớp 1 – Kỹ thuật**

- Số bản ghi nguồn/đích theo cùng phạm vi.
- Tính đầy đủ của extract, batch và refresh.
- Kiểu dữ liệu, null, duplicate và lỗi mapping.
- Quan hệ khóa và lineage.

**Lớp 2 – Dữ liệu**

- So sánh key, ngày, trạng thái, currency, UOM và thuộc tính quan trọng.
- So tổng số lượng và giá trị theo nhóm.
- Kiểm tra các trường hợp biên, reversal, partial payment và record late-arriving.

**Lớp 3 – Nghiệp vụ**

- Cùng định nghĩa measure và filter.
- Cùng grain và thời điểm ghi nhận.
- Cùng cách phân nhóm, hierarchy và rounding.
- Kết quả hỗ trợ đúng quyết định nghiệp vụ.

### 13.2. Không dùng một tỷ lệ khớp chung

Có thể báo cáo:

- Tỷ lệ bản ghi được map đúng.
- Tỷ lệ measure khớp trong ngưỡng được duyệt.
- Số dimension/code chưa map.
- Số bản ghi reject/quarantine.
- Số sai lệch chưa giải thích.
- Số báo cáo đã được owner ký.

Không gộp lỗi trọng yếu với sai lệch định dạng nhỏ thành một tỷ lệ tổng. Một báo cáo có thể khớp 99,9% số dòng nhưng sai toàn bộ nhóm khách hàng lớn do mapping key.

### 13.3. Ngưỡng chấp nhận

Ngưỡng phải được định nghĩa theo loại chỉ tiêu:

- Khóa định danh và quan hệ trọng yếu: không chấp nhận sai mapping.
- Số lượng tồn: theo đơn vị và độ chính xác của nguồn.
- Tiền tệ: theo precision, rounding và chính sách kế toán.
- Tỷ lệ/KPI: theo định nghĩa tử số, mẫu số và kỳ.
- Định dạng: có thể khác nếu không làm thay đổi ý nghĩa.

Mọi ngoại lệ phải có owner, nguyên nhân, tác động, phương án và phê duyệt. Không tự đặt dung sai sau khi đã thấy kết quả sai lệch.

## 14. Ví dụ mapping báo cáo tuổi nợ phải thu

### 14.1. Yêu cầu nghiệp vụ

AR manager cần xem các hóa đơn còn số dư tại ngày báo cáo, phân nhóm theo số ngày quá hạn, lọc theo pháp nhân và khách hàng, đồng thời mở được chi tiết hóa đơn để lập kế hoạch thu hồi.

Đích đề xuất:

- ERP native report cho danh sách khoản mở và thao tác xử lý.
- Analytics model cho xu hướng tuổi nợ, tỷ trọng quá hạn và so sánh nhiều kỳ.

### 14.2. Mapping trường

| Thành phần báo cáo cũ | Nguồn logic cũ | Đích | Kiểm tra |
|---|---|---|---|
| Company | Company code | Legal entity dimension | Phạm vi pháp nhân đúng. |
| Customer | Customer code | Business partner/customer key | Cross-reference duy nhất. |
| Invoice | Invoice number + company | AR document key | Không trùng trong phạm vi khóa. |
| Invoice date | Posting/document date theo báo cáo cũ | Invoice/document date | Owner xác nhận loại ngày. |
| Due date | Payment term calculation hoặc due date đã lưu | Net due date | Đối chiếu từng hóa đơn mẫu. |
| Original amount | Posted AR amount | Original amount measure | Cùng currency và dấu. |
| Applied amount | Receipts/credits đã phân bổ | Applied amount measure | Không đếm khoản chưa phân bổ. |
| Open amount | Số còn phải thu | Open balance measure | Khớp AR subledger. |
| Days overdue | Report date trừ due date | Aging days | Cùng ngày báo cáo và timezone. |
| Aging bucket | Quy tắc nhóm ngày quá hạn | Aging band dimension | Ngưỡng không chồng lấn. |

### 14.3. Định nghĩa measure và bucket

Ví dụ quy tắc:

~~~text
Open amount = Posted amount - Applied receipts - Applied credits
Days overdue = Report date - Due date
~~~

Nhóm tuổi nợ có thể là:

| Nhóm | Điều kiện theo ngày quá hạn |
|---|---|
| Chưa đến hạn | Days overdue < 0 |
| 0 ngày | Days overdue = 0 |
| 1–30 ngày | 1 đến 30 |
| 31–60 ngày | 31 đến 60 |
| 61–90 ngày | 61 đến 90 |
| Trên 90 ngày | Lớn hơn 90 |

Các bucket chỉ là ví dụ; doanh nghiệp phải xác nhận ngưỡng đang dùng. Không đổi bucket giữa báo cáo cũ và mới mà không thông báo vì xu hướng có thể thay đổi.

### 14.4. Kiểm tra mẫu

Với hóa đơn 12.000.000 đồng, đã phân bổ thu 8.000.000 đồng và credit note 800.000 đồng:

- Open amount = 12.000.000 – 8.000.000 – 800.000 = 3.200.000 đồng.
- Nếu ngày báo cáo là 30/06 và due date là 25/06, Days overdue = 5 ngày.
- Khoản này nằm trong nhóm 1–30 ngày theo bucket ví dụ.

Kiểm tra thêm trường hợp hóa đơn chưa đến hạn, thanh toán một phần, credit note chưa phân bổ, khoản ứng trước, hóa đơn bị đảo và khoản ngoại tệ. Không chỉ đối chiếu tổng AR của toàn công ty.

## 15. Ví dụ mapping báo cáo tồn kho

### 15.1. Yêu cầu

Trưởng kho cần xem số lượng vật lý, số đã giữ, số khả dụng và giá trị theo item, kho, vị trí và ngày chốt. Báo cáo phân tích cần xem biến động nhập/xuất và xu hướng tồn theo tháng.

### 15.2. Mapping measure

| Measure | Định nghĩa | Nguồn/đích cần xác nhận |
|---|---|---|
| Physical quantity | Số lượng đang ghi nhận tại vị trí theo trạng thái được tính. | Inventory balance/snapshot. |
| Reserved quantity | Số lượng đã giữ cho đơn/lệnh. | Reservation/open allocation. |
| Available quantity | Physical quantity trừ reserved và các trạng thái không khả dụng theo rule. | Derived measure. |
| In-transit quantity | Hàng đang chuyển giữa địa điểm hoặc đang đi đường. | Transfer/shipment status. |
| Inventory value | Giá trị theo phương pháp định giá đã chọn. | Inventory valuation/GL reconciliation. |

Không mặc định Available = Physical – Reserved nếu còn trạng thái chất lượng, hàng bị hold hoặc hàng đang kiểm kê. Công thức phải theo chính sách kho.

### 15.3. Snapshot và movement

Snapshot cuối ngày/tháng trả lời “còn bao nhiêu tại thời điểm đó”. Movement trả lời “đã phát sinh những gì trong khoảng thời gian”. Không cộng snapshot qua nhiều ngày để tính tổng xuất nhập. Với analytics, nên giữ hai loại fact riêng và xác định cách tính opening + movement = closing.

## 16. Thiết kế kiểm thử và nghiệm thu

### 16.1. Các cấp kiểm thử

| Cấp | Mục tiêu | Bằng chứng |
|---|---|---|
| Mapping review | Xác nhận định nghĩa, nguồn, công thức và target. | Mapping specification có owner ký. |
| Unit/data test | Kiểm tra transform, join, filter và measure. | Test result theo trường và tập mẫu. |
| SIT | Kiểm tra luồng dữ liệu từ nguồn tới report/model. | Extract log, pipeline log và reconciliation. |
| UAT | Xác nhận báo cáo trả lời đúng nhu cầu nghiệp vụ. | Người dùng chạy kịch bản và ký. |
| Parallel run | So báo cáo cũ/mới trên cùng snapshot. | Variance report và quyết định xử lý. |
| Regression | Bảo đảm thay đổi không làm sai báo cáo liên quan. | Bộ test hồi quy. |
| Performance/security | Đáp ứng thời gian, tải và quyền. | Load test, access test và audit evidence. |

### 16.2. Test case cần có

- Dữ liệu bình thường và đủ trường.
- Thiếu trường, null, mã không map và duplicate.
- Giao dịch đảo, hủy, partial payment và late-arriving.
- Ngày cuối kỳ, timezone, kỳ đóng và giao dịch sau cutoff.
- Currency khác nhau, rounding và UOM conversion.
- Phân cấp tổ chức thay đổi theo thời gian.
- Người dùng có quyền và không có quyền.
- Export, drill-through và filter mặc định.
- Refresh trễ, thiếu batch hoặc chạy lại pipeline.
- So sánh tổng hợp với sổ phụ và GL.

### 16.3. Tiêu chí nghiệm thu

Một báo cáo chỉ được nghiệm thu khi:

1. Business owner xác nhận mục đích, grain, measure, filter và kết quả.
2. Data owner xác nhận nguồn chuẩn, mapping và chất lượng dữ liệu.
3. Technical owner xác nhận pipeline, hiệu năng, vận hành và lineage.
4. Security owner xác nhận quyền, masking và export.
5. Sai lệch trọng yếu đã được xử lý hoặc có ngoại lệ được phê duyệt.
6. Runbook, lịch refresh, owner hỗ trợ và quy trình change đã sẵn sàng.
7. Báo cáo cũ có quyết định giữ, thay thế hoặc retire và ngày hiệu lực.

## 17. Quản lý thay đổi định nghĩa báo cáo

### 17.1. Những thay đổi cần kiểm soát

- Đổi công thức measure hoặc cách ghi nhận.
- Đổi grain hoặc cách tổng hợp.
- Đổi nguồn chuẩn, join hoặc mapping code.
- Đổi bộ lọc mặc định, trạng thái được tính hoặc cutoff.
- Đổi hierarchy, phân quyền hoặc phạm vi pháp nhân.
- Đổi lịch refresh hoặc SLA.
- Đổi target platform, semantic model hoặc report ID.

### 17.2. Quy trình change

1. Người yêu cầu mô tả thay đổi và lý do nghiệp vụ.
2. Report owner đánh giá tác động tới quyết định và người dùng.
3. Data owner đánh giá nguồn, mapping và lịch sử.
4. Technical owner đánh giá pipeline, hiệu năng và dependency.
5. Security owner đánh giá quyền nếu phạm vi dữ liệu thay đổi.
6. Cập nhật mapping/version và test.
7. Thông báo người dùng, phát hành theo release và lưu phiên bản cũ.

Không sửa định nghĩa KPI trực tiếp trong dashboard mà không cập nhật semantic model và tài liệu mapping dùng chung. Nếu hai báo cáo dùng cùng measure, cần một định nghĩa chuẩn hoặc ghi rõ lý do khác biệt.

## 18. Quản trị vòng đời báo cáo cũ

### 18.1. Điều kiện ngừng báo cáo

Chỉ retire khi:

- Business owner xác nhận không còn nhu cầu.
- Báo cáo thay thế đã được nghiệm thu.
- Người dùng đã được thông báo và biết nơi truy cập mới.
- Lịch gửi tự động, subscription và job phụ thuộc đã được xử lý.
- Yêu cầu lưu trữ/kiểm toán đã được đáp ứng.
- File, query và quyền truy cập cũ được quản lý theo retention.

### 18.2. Giai đoạn chạy song song

Có thể chạy báo cáo cũ và mới song song trong một số kỳ để xác minh. Cần đặt:

- Thời gian bắt đầu/kết thúc.
- Snapshot và bộ lọc dùng chung.
- Người chịu trách nhiệm phân tích variance.
- Ngưỡng và tiêu chí kết thúc parallel run.
- Ngày chuyển người dùng sang báo cáo mới.
- Ngày tắt báo cáo cũ và xử lý dữ liệu lưu trữ.

Không duy trì chạy song song vô thời hạn. Điều đó tạo hai nguồn số liệu và tăng chi phí đối soát.

## 19. Chỉ số theo dõi chương trình mapping báo cáo

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Inventory coverage | Báo cáo đã có trong danh mục / báo cáo được phát hiện. | Đo độ đầy đủ danh mục. |
| Owner coverage | Báo cáo có business owner và data owner / tổng báo cáo. | Đo trách nhiệm. |
| Mapping completion | Báo cáo có mapping được review / tổng báo cáo trong phạm vi. | Đo tiến độ thiết kế. |
| Definition approval | Measure/filter/grain được owner ký / tổng measure cần duyệt. | Đo mức thống nhất định nghĩa. |
| Reconciliation pass rate | Báo cáo đạt tiêu chí đối soát / số báo cáo đã chạy. | Đo chất lượng chuyển đổi. |
| Unresolved variance | Số sai lệch trọng yếu chưa giải thích. | Theo dõi rủi ro. |
| Retired report count | Báo cáo cũ được retire sau phê duyệt. | Đo mức giảm trùng lặp. |
| Refresh SLA attainment | Lần refresh đạt thời gian cam kết / tổng lần refresh. | Đo vận hành. |

Không dùng số lượng báo cáo đã xây dựng làm thước đo duy nhất. Một chương trình có thể hoàn thành nhiều dashboard nhưng vẫn thất bại nếu measure không thống nhất hoặc owner không chấp nhận.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ sao chép giao diện báo cáo cũ | Giữ nguyên logic lỗi hoặc thao tác thủ công không rõ. | Phân tích nhu cầu, grain và định nghĩa measure trước. |
| Chỉ mapping tên cột | Bỏ sót công thức, filter, hierarchy và thời điểm ghi nhận. | Mapping nhiều lớp từ nghiệp vụ đến dữ liệu. |
| Giữ mọi báo cáo | Tăng chi phí và duy trì số liệu trùng. | Rationalize: replicate, redesign, merge, replace, retire. |
| Chọn ERP hay BI theo cảm tính | Báo cáo không phù hợp độ trễ hoặc nhu cầu phân tích. | Dùng ma trận lựa chọn theo mục đích, nguồn và quyền. |
| Không xác định grain | Đếm/cộng trùng khi join nhiều bảng. | Ghi grain và kiểm tra quan hệ trước aggregation. |
| Dùng hierarchy hiện tại cho toàn bộ lịch sử | Phân loại lịch sử thay đổi ngoài ý muốn. | Quản lý hierarchy theo thời gian nếu cần as-was. |
| So sánh hai báo cáo khác cutoff | Sai lệch do thời điểm bị hiểu là lỗi mapping. | Chạy cùng snapshot hoặc lượng hóa delta. |
| Chấp nhận tổng khớp nhưng key sai | Dữ liệu theo khách hàng/kho/pháp nhân bị sai. | Đối soát cả key, thuộc tính và tổng. |
| Không kiểm tra quyền export | Lộ dữ liệu dù màn hình có giới hạn. | Test quyền ở report, semantic model và export. |
| Không retire báo cáo cũ | Người dùng tiếp tục dùng số liệu cũ. | Có ngày kết thúc và thông báo chính thức. |

## 21. Bài tập thực hành

Một doanh nghiệp đang dùng báo cáo AR Aging trên ERP cũ và một file Excel gửi hàng ngày cho trưởng phòng thu hồi công nợ. Báo cáo cũ có các trường: company, customer, invoice, invoice date, due date, original amount, applied amount, open amount, days overdue và aging bucket. File Excel có một cột ghi chú thủ công và một bộ lọc mặc định chỉ hiển thị hóa đơn đã ghi sổ.

Doanh nghiệp triển khai ERP mới và nền tảng phân tích. ERP mới có màn hình khoản phải thu theo khách hàng và chứng từ; nền tảng phân tích có thể giữ lịch sử nhiều năm. Business owner cần danh sách xử lý hàng ngày và xu hướng tỷ trọng nợ quá hạn theo tháng.

**Yêu cầu:**

1. Lập Report Inventory và xác định business owner, data owner, user group, criticality.
2. Quyết định phần nào dùng ERP native, phần nào dùng analytics.
3. Xác định grain và mapping từng trường.
4. Định nghĩa open amount, days overdue và aging bucket.
5. Xử lý cột ghi chú thủ công và filter chỉ lấy hóa đơn đã ghi sổ.
6. Thiết kế kiểm thử cho partial payment, credit note, invoice chưa đến hạn, invoice bị đảo và ngày cuối kỳ.
7. Nêu cách parallel run và tiêu chí retire báo cáo cũ.

### 21.1. Hướng tự đối chiếu

- ERP native phù hợp danh sách khoản mở cần xử lý và drill-through tới chứng từ.
- Analytics phù hợp xu hướng nhiều tháng/năm, tỷ trọng nợ quá hạn và so sánh theo pháp nhân/khách hàng.
- Grain có thể là một dòng cho mỗi open invoice tại report date; nếu cần payment detail thì xây fact riêng hoặc xác định quan hệ allocation để không nhân số dư.
- Open amount phải trừ khoản thu và credit đã phân bổ; không trừ khoản thu chưa phân bổ nếu định nghĩa báo cáo cũ không làm vậy.
- Days overdue dùng report date trừ due date nếu chọn aging theo hạn thanh toán.
- Cột ghi chú thủ công cần xác định owner, mục đích, lịch sử và nơi lưu; không âm thầm bỏ hoặc đưa vào measure.
- Filter posted-only phải được ghi rõ và kiểm thử với draft, cancelled, reversed.
- Parallel run cần cùng snapshot, cùng cutoff, cùng currency và cùng bucket; variance được phân tích theo invoice/customer trước khi ký.
- Chỉ retire báo cáo cũ sau khi báo cáo mới được owner ký, người dùng được hướng dẫn và lịch gửi cũ được tắt.

## 22. Checklist mapping báo cáo cũ

### Danh mục và nhu cầu

- [ ] Đã thu thập báo cáo trong ERP, file, dashboard, email và truy vấn riêng.
- [ ] Mỗi báo cáo có Report ID, owner, user group, mục đích và criticality.
- [ ] Đã ghi tần suất, nguồn, bộ lọc, manual intervention và output.
- [ ] Đã quyết định replicate, redesign, merge, replace, retain hoặc retire.

### Định nghĩa và dữ liệu

- [ ] Business question và grain được xác nhận.
- [ ] Measure có công thức, đơn vị, dấu, currency và thời điểm ghi nhận.
- [ ] Dimension, hierarchy, code list và hiệu lực theo thời gian được mapping.
- [ ] Source of record và ownership từng trường rõ ràng.
- [ ] Join, filter, transform, null/default và logic ẩn đã được ghi.
- [ ] Snapshot, transaction, history, cutoff và delta được phân biệt.

### Nền tảng và kiểm soát

- [ ] Đích ERP native/analytics được chọn theo nhu cầu và độ trễ.
- [ ] Quyền màn hình, row-level, masking và export đã được kiểm tra.
- [ ] Lineage, refresh schedule, SLA và owner vận hành được xác định.
- [ ] Đối soát kỹ thuật, dữ liệu và nghiệp vụ có tiêu chí chấp nhận.
- [ ] UAT, parallel run và regression có bằng chứng.
- [ ] Sai lệch có owner, tác động, phương án và phê duyệt.

### Chuyển đổi và vòng đời

- [ ] Report mapping được business/data/technical owner review.
- [ ] Báo cáo thay thế được nghiệm thu trước khi retire báo cáo cũ.
- [ ] Người dùng biết nơi truy cập và cách hiểu định nghĩa mới.
- [ ] Subscription, job và consumer cũ được xử lý.
- [ ] Lịch sử được lưu theo yêu cầu và quyền phù hợp.
- [ ] Ngày retire, người phê duyệt và hồ sơ archive được ghi.

**Đầu ra cần đạt:** Report Inventory đầy đủ, quyết định đích cho từng báo cáo, Report Mapping Specification gồm grain/measure/dimension/source/transform/security, bộ đối soát và test, cùng kế hoạch parallel run và retire. Khi định nghĩa và kết quả được business owner xác nhận, báo cáo mới có thể trở thành nguồn thông tin đáng tin cậy cho vận hành và quản trị.
