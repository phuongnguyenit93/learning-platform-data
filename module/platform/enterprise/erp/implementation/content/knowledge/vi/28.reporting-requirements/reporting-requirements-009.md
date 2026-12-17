# Bàn giao quyền sở hữu định nghĩa chỉ tiêu sau dự án

## 1. Vì sao quyền sở hữu định nghĩa chỉ tiêu phải được bàn giao?

Trong dự án ERP, nhóm triển khai thường xây dựng báo cáo, dashboard và bộ chỉ tiêu để kiểm thử, theo dõi chuyển đổi và hỗ trợ go-live. Trong giai đoạn dự án, chuyên gia tư vấn hoặc nhóm BI có thể trực tiếp định nghĩa công thức, chọn nguồn dữ liệu, xử lý ngoại lệ và giải thích chênh lệch. Khi dự án kết thúc, những người này có thể rời khỏi vận hành thường ngày. Nếu doanh nghiệp không chỉ định người sở hữu định nghĩa chỉ tiêu, báo cáo vẫn chạy nhưng không còn ai chịu trách nhiệm khi công thức sai, dữ liệu thay đổi hoặc các phòng ban hiểu cùng một KPI theo những cách khác nhau.

Ví dụ, bộ phận bán hàng tính doanh thu theo ngày giao hàng, kế toán tính theo ngày ghi sổ và ban điều hành xem doanh thu theo ngày hóa đơn. Cả ba báo cáo đều có thể đúng theo mục đích riêng, nhưng nếu cùng hiển thị nhãn “Doanh thu tháng” mà không ghi rõ định nghĩa, người dùng sẽ so sánh các con số không cùng cơ sở. Khi nhóm dự án bàn giao, vấn đề không chỉ là chuyển quyền sửa dashboard; doanh nghiệp phải tiếp nhận cả ý nghĩa nghiệp vụ, công thức, phạm vi dữ liệu, nguồn, lịch cập nhật, kiểm soát chất lượng và trách nhiệm phê duyệt.

Trong dịch vụ **ERP_IMPLEMENTATION**, bàn giao quyền sở hữu định nghĩa chỉ tiêu là một phần của nghiệm thu và chuyển sang hỗ trợ vận hành. Kết quả bàn giao phải giúp đơn vị kinh doanh duy trì cách hiểu thống nhất, giải thích được số liệu, phê duyệt thay đổi và xử lý sự cố mà không phụ thuộc vào trí nhớ của nhóm dự án.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt quyền sở hữu chỉ tiêu, quyền quản trị báo cáo và quyền vận hành dữ liệu.
2. Xây dựng metric definition/metric contract đủ để tái tạo và giải thích KPI.
3. Chỉ định business owner, data steward, technical custodian và report owner.
4. Bàn giao nguồn dữ liệu, lineage, công thức, filter, grain, lịch cập nhật và kiểm soát.
5. Thiết lập chứng nhận báo cáo, quản lý phiên bản và quy trình thay đổi định nghĩa.
6. Chuyển giao SLA, runbook, xử lý sự cố và năng lực hỗ trợ sau go-live.
7. Nghiệm thu việc tiếp nhận trách nhiệm bằng bằng chứng và xác nhận của các bên.

## 2. Quyền sở hữu định nghĩa chỉ tiêu là gì?

Quyền sở hữu định nghĩa chỉ tiêu là trách nhiệm chính thức đối với ý nghĩa và cách sử dụng một chỉ tiêu nghiệp vụ. Người sở hữu có quyền xác nhận định nghĩa, giải quyết tranh luận nghiệp vụ, chấp thuận thay đổi và chịu trách nhiệm về việc chỉ tiêu phản ánh đúng mục đích quản trị đã thống nhất.

Quyền sở hữu này không đồng nghĩa với việc sở hữu máy chủ, công cụ BI hoặc file dashboard. Một KPI có thể được tính bởi data warehouse, semantic layer hoặc ERP, nhưng ý nghĩa nghiệp vụ phải do đơn vị có thẩm quyền xác nhận.

### 2.1. Phân biệt các loại quyền sở hữu

| Vai trò/quyền | Phạm vi trách nhiệm | Ví dụ |
| --- | --- | --- |
| Metric owner | Ý nghĩa, mục đích, công thức nghiệp vụ và quyết định thay đổi chỉ tiêu | CFO sở hữu định nghĩa DSO dùng trong báo cáo quản trị tài chính |
| Data owner | Chất lượng, quyền sử dụng và chính sách dữ liệu thuộc miền dữ liệu | Chủ dữ liệu khách hàng xác nhận customer master |
| Data steward | Duy trì metadata, quy tắc chất lượng và xử lý ngoại lệ hằng ngày | Steward tài chính rà soát mapping tài khoản |
| Report owner | Nội dung, đối tượng sử dụng và vòng đời một báo cáo | Trưởng kế hoạch sở hữu báo cáo doanh thu theo vùng |
| Technical custodian | Nền tảng, pipeline, mô hình dữ liệu và vận hành kỹ thuật | Nhóm Data Platform quản lý job và semantic model |
| Dashboard administrator | Phân quyền, workspace, lịch refresh và phát hành | BI administrator quản lý workspace |
| Metric consumer | Sử dụng và phản hồi về chỉ tiêu | Giám đốc bán hàng dùng KPI OTD |

Một người có thể kiêm nhiều vai trò ở doanh nghiệp nhỏ, nhưng trách nhiệm phải được ghi rõ và các xung đột kiểm soát phải được xử lý.

### 2.2. Metric owner chịu trách nhiệm điều gì?

Metric owner cần:

- Xác nhận câu hỏi quản trị mà chỉ tiêu trả lời.
- Phê duyệt tên, định nghĩa, công thức và phạm vi.
- Xác định grain và chiều phân tích cần thiết.
- Quyết định cách xử lý ngoại lệ nghiệp vụ.
- Chấp thuận ngưỡng, mục tiêu và cách diễn giải.
- Phê duyệt thay đổi có ảnh hưởng tới kết quả hoặc so sánh lịch sử.
- Xác nhận chỉ tiêu tiếp tục phù hợp sau thay đổi quy trình hoặc chính sách.
- Chỉ định người thay thế và cơ chế tiếp nhận khi đổi nhân sự.

Metric owner không nhất thiết tự viết SQL hoặc vận hành ETL. Họ chịu trách nhiệm về quyết định nghiệp vụ và phối hợp với các vai trò kỹ thuật để triển khai đúng quyết định đó.

## 3. Từ sản phẩm dự án sang tài sản vận hành

Trong dự án ERP, báo cáo và KPI thường được tạo để đáp ứng thiết kế To-Be, kiểm thử và nhu cầu quản trị ban đầu. Sau go-live, chúng trở thành tài sản vận hành có vòng đời riêng.

### 3.1. Trạng thái trước và sau bàn giao

| Nội dung | Trong dự án | Sau bàn giao |
| --- | --- | --- |
| Định nghĩa | Có thể do consultant/BA phối hợp xây dựng | Business owner xác nhận và sở hữu |
| Công thức | Được thử nghiệm qua SIT/UAT | Được kiểm soát theo version và change process |
| Nguồn dữ liệu | Nhóm dự án lập mapping | Data owner/steward duy trì ownership |
| Dashboard | Nhóm BI triển khai | Report owner quản lý mục đích và người dùng |
| Pipeline | Nhóm tích hợp xây dựng | Technical custodian vận hành theo SLA |
| Chất lượng | Được kiểm thử theo kế hoạch dự án | Có monitoring, threshold và incident owner |
| Thay đổi | Qua change request dự án | Qua governance thường kỳ |
| Hỗ trợ | Key user/consultant hỗ trợ | Service desk và owner theo mô hình BAU |

### 3.2. Không bàn giao chỉ bằng cách chuyển quyền truy cập

Việc thêm người dùng vào workspace hoặc gửi đường dẫn dashboard không phải là bàn giao quyền sở hữu. Bàn giao cần có:

- Người tiếp nhận được chỉ định và chấp nhận trách nhiệm.
- Định nghĩa được ghi thành tài liệu có phiên bản.
- Nguồn, lineage, công thức và phụ thuộc được mô tả.
- Quy trình cập nhật, kiểm soát và phê duyệt được xác định.
- Runbook, SLA và đầu mối hỗ trợ sẵn sàng.
- Người tiếp nhận có thể giải thích và kiểm tra kết quả mà không cần người bàn giao làm thay.

## 4. Metric contract: hợp đồng định nghĩa chỉ tiêu

Metric contract là tài liệu có cấu trúc mô tả một chỉ tiêu từ góc nhìn nghiệp vụ và kỹ thuật. Đây là tài liệu trung tâm để tránh các dashboard tự định nghĩa cùng một KPI theo nhiều cách.

### 4.1. Các trường tối thiểu

| Trường | Nội dung cần ghi |
| --- | --- |
| Metric ID | Mã ổn định, duy nhất |
| Metric name | Tên nghiệp vụ dễ hiểu |
| Business purpose | Câu hỏi/quyết định mà KPI hỗ trợ |
| Business definition | Diễn giải chính xác chỉ tiêu |
| Formula | Công thức, tử số, mẫu số và phép tổng hợp |
| Unit | VND, %, ngày, đơn vị, đơn hàng |
| Grain | Mức chi tiết của một quan sát |
| Dimensions | Công ty, vùng, kho, sản phẩm, khách hàng, kỳ |
| Inclusion/exclusion | Phạm vi đưa vào và loại trừ |
| Time basis | Ngày chứng từ, ngày giao, ngày ghi sổ hoặc kỳ |
| Source of record | Hệ thống/đối tượng có thẩm quyền |
| Data lineage | Đường đi từ nguồn tới metric |
| Refresh/SLA | Tần suất và hạn dữ liệu sẵn sàng |
| Quality rules | Điều kiện hợp lệ và đối soát |
| Owner/steward | Người chịu trách nhiệm nghiệp vụ |
| Technical custodian | Đơn vị vận hành kỹ thuật |
| Security classification | Phân loại và quyền truy cập |
| Version/effective date | Phiên bản và ngày hiệu lực |
| Approval/evidence | Người duyệt, ngày duyệt và bằng chứng |

### 4.2. Tên chỉ tiêu không đủ để định nghĩa

“Tồn kho”, “Doanh thu”, “Tỷ lệ giao đúng hạn” hay “Công nợ quá hạn” đều có thể có nhiều cách tính. Metric contract phải trả lời:

- Đếm theo dòng, chứng từ, khách hàng hay SKU?
- Dùng ngày nào để xác định kỳ?
- Giá trị gross hay net?
- Có bao gồm giao dịch hủy, trả hàng, credit note hoặc hàng QC Hold không?
- Tỷ lệ được tính từ tổng tử số/tổng mẫu số hay trung bình các tỷ lệ nhóm?
- Đơn vị tiền tệ và tỷ giá nào được sử dụng?
- Khi dữ liệu đến muộn, có cập nhật lại kỳ trước không?

Nếu các câu hỏi này chưa được quyết định, chỉ tiêu chưa đủ điều kiện chứng nhận.

## 5. Xác định grain và chiều phân tích

Grain là mức chi tiết mà một dòng dữ liệu hoặc một giá trị metric đại diện. Grain quyết định cách tổng hợp và ngăn cộng trùng.

### 5.1. Ví dụ grain

| Chỉ tiêu | Grain có thể dùng | Rủi ro khi chọn sai |
| --- | --- | --- |
| Doanh thu | Dòng hóa đơn hoặc dòng giao hàng | Cộng cả invoice và delivery gây trùng |
| OTD | Một dòng đơn hàng đến hạn giao | Đếm header thay vì line làm sai mẫu số |
| Tồn kho | SKU–kho–vị trí–lô–trạng thái tại thời điểm | Cộng snapshot nhiều ngày thành tồn hiện tại |
| DSO | Pháp nhân–kỳ báo cáo | Trung bình DSO từng khách không tương đương DSO toàn công ty |
| AP overdue | Khoản mục hóa đơn mở tại ngày chốt | Dùng ngày nhập thay ngày đến hạn |
| Purchase price variance | Dòng PO/receipt/invoice theo quy tắc giá | Trộn UOM hoặc currency khác nhau |

### 5.2. Chiều phân tích

Metric contract cần chỉ rõ các chiều được phép phân tích, ví dụ:

- Pháp nhân/company code.
- Business unit, cost center, profit center.
- Khách hàng, nhà cung cấp và nhóm đối tác.
- Sản phẩm, nhóm hàng, kho và trạng thái.
- Kênh bán, vùng, nhân viên phụ trách.
- Ngày, tuần, tháng, quý và năm tài chính.
- Tiền tệ giao dịch và tiền tệ báo cáo.

Không phải metric nào cũng cộng được qua mọi chiều. Ví dụ số dư tồn kho tại một thời điểm là semi-additive theo thời gian; không cộng tồn cuối ngày của 30 ngày để tạo tồn tháng.

### 5.3. Additive, semi-additive và non-additive

- **Additive:** có thể cộng qua các chiều phù hợp, ví dụ số tiền giao dịch cùng currency và cùng quy tắc quy đổi.
- **Semi-additive:** cộng được qua một số chiều nhưng không qua chiều thời gian, ví dụ số dư tài khoản hoặc tồn kho tại thời điểm.
- **Non-additive:** không nên cộng trực tiếp, ví dụ tỷ lệ, phần trăm, đơn giá hoặc số ngày trung bình.

Với tỷ lệ, nên tổng hợp tử số và mẫu số rồi tính lại thay vì lấy trung bình đơn giản các tỷ lệ nhóm, trừ khi định nghĩa nghiệp vụ yêu cầu cách khác.

## 6. Công thức, bộ lọc và quy tắc thời gian

### 6.1. Ghi rõ tử số và mẫu số

Một KPI tỷ lệ cần định nghĩa:

- Tập bản ghi thuộc tử số.
- Tập bản ghi thuộc mẫu số.
- Điều kiện đủ điều kiện.
- Các trường hợp loại trừ.
- Cách xử lý mẫu số bằng 0.
- Cách xử lý dữ liệu thiếu.
- Phương pháp tổng hợp ở cấp cao hơn.

### 6.2. Ngày nghiệp vụ và ngày hệ thống

ERP thường có nhiều mốc thời gian: document date, posting date, due date, requested date, promised date, actual date, created time và updated time. Chọn sai ngày có thể làm KPI lệch kỳ.

Metric contract phải nêu:

- Ngày nào quyết định kỳ báo cáo.
- Timezone và cut-off.
- Có dùng ngày hiệu lực hay thời điểm ghi nhận.
- Cách xử lý giao dịch backdate.
- Cách xử lý event đến muộn.
- Có restate kỳ đã đóng hay ghi adjustment ở kỳ hiện tại.

### 6.3. Ví dụ định nghĩa OTD

Một định nghĩa mẫu:

\[
\text{OTD} =
\frac{\text{Số dòng đơn hàng giao đủ vào hoặc trước ngày cam kết}}
{\text{Số dòng đơn hàng đến hạn trong kỳ}}
\times 100\%
\]

Metric contract cần bổ sung:

- Grain là dòng đơn hàng.
- Dùng ngày cam kết đã được chốt theo quy tắc nghiệp vụ.
- “Giao đủ” dựa trên quantity delivered/accepted theo chính sách.
- Loại trừ dòng bị hủy hợp lệ trước cut-off.
- Giao một phần không được tính là giao đủ.
- Dòng bị khách hàng thay đổi ngày giao chỉ được cập nhật khi có change history được duyệt.

### 6.4. Ví dụ định nghĩa AP overdue

\[
\text{Overdue AP} =
\sum \text{Remaining Amount}
\]

trên các khoản mục AP còn mở mà due date nhỏ hơn ngày chốt, theo currency và pháp nhân được chọn. Phải xác định cách xử lý payment in transit, disputed invoices, payment block, credit note chưa phân bổ và khoản chưa đến hạn.

## 7. Nguồn dữ liệu, lineage và phụ thuộc

Metric owner phải biết chỉ tiêu được tạo từ đâu và phụ thuộc những thành phần nào, dù họ không trực tiếp vận hành pipeline.

### 7.1. Lineage đầu-cuối

Một chỉ tiêu có thể đi qua:

1. Giao dịch nguồn trong ERP.
2. View/API/extract hoặc event.
3. Staging/landing zone.
4. Transformation và mapping.
5. Data warehouse/lakehouse.
6. Semantic model/metric layer.
7. Dashboard, báo cáo hoặc API cung cấp KPI.

Mỗi bước cần xác định owner, lịch chạy, khóa truy vết và quy tắc biến đổi.

### 7.2. Data lineage record

| Thành phần | Thông tin cần bàn giao |
| --- | --- |
| Source system/object | ERP module, bảng, API hoặc đối tượng nghiệp vụ |
| Source field | Trường đầu vào và business meaning |
| Transformation | Join, filter, mapping, calculation, aggregation |
| Target dataset | Bảng/view/semantic model |
| Target field/metric | Trường hoặc measure cuối |
| Schedule/dependency | Lịch chạy, upstream job và thứ tự |
| Control | Count, amount, key, quality check |
| Failure owner | Đầu mối xử lý khi lỗi |

### 7.3. Source of record

Không nên mặc định dashboard hoặc data warehouse là nguồn sự thật. Với mỗi thuộc tính phải chỉ ra hệ thống có thẩm quyền. Ví dụ:

- Số dư công nợ: sổ phụ AR/AP và tài khoản đối chiếu theo thiết kế kế toán.
- Giá trị ghi sổ: ERP Finance theo kỳ và trạng thái posting.
- Trạng thái giao hàng: nguồn logistics được chỉ định, sau khi thống nhất sự kiện hoàn tất.
- Danh tính khách hàng: customer master được quản trị.
- Tỷ giá báo cáo: bảng tỷ giá và loại tỷ giá do Finance phê duyệt.

Khi nhiều hệ thống cùng cung cấp dữ liệu, cần quy tắc ưu tiên, thời điểm hiệu lực và xử lý xung đột.

## 8. Ví dụ metric contract cho KPI ERP

### 8.1. OTD – giao hàng đúng hạn

| Trường | Định nghĩa mẫu |
| --- | --- |
| Metric ID | SCM-OTD-001 |
| Owner | Trưởng chuỗi cung ứng |
| Purpose | Đánh giá mức độ đáp ứng cam kết giao hàng |
| Grain | Dòng đơn hàng đến hạn |
| Numerator | Dòng giao đủ vào/trước ngày cam kết |
| Denominator | Dòng đủ điều kiện đến hạn trong kỳ |
| Time basis | Ngày cam kết được chốt và actual delivery date |
| Exclusion | Dòng hủy hợp lệ trước cut-off theo policy |
| Dimensions | Pháp nhân, khách hàng, vùng, sản phẩm, kho |
| Refresh | Theo lịch cập nhật logistics đã công bố |
| Quality | Không thiếu ngày cam kết, quantity và trạng thái giao |

### 8.2. DSO – số ngày thu tiền bình quân

Một cách tính DSO thường dùng:

\[
\text{DSO} =
\frac{\text{Average Trade Receivables}}
{\text{Net Credit Sales in Period}}
\times \text{Days in Period}
\]

Metric contract phải quy định:

- Trade receivables có gồm thuế hay không.
- Dùng số dư đầu/cuối kỳ hay bình quân ngày/tháng.
- Net credit sales gồm/loại trừ loại giao dịch nào.
- Số ngày kỳ theo lịch hay quy ước tài chính.
- Currency conversion và pháp nhân hợp nhất.
- Xử lý khoản tranh chấp, write-off và credit note.

DSO là chỉ tiêu có nhiều phương pháp hợp lệ; doanh nghiệp phải chọn một phương pháp chính thức và ghi rõ, không so sánh các dashboard dùng cách tính khác nhau.

### 8.3. Inventory turnover

Một định nghĩa mẫu:

\[
\text{Inventory Turnover} =
\frac{\text{Cost of Goods Sold in Period}}
{\text{Average Inventory Value in Period}}
\]

Phải xác định cách tính average inventory, phạm vi kho, hàng ký gửi, hàng QC Hold, hàng đang vận chuyển, phương pháp định giá và currency. Không dùng một snapshot tồn kho cuối kỳ làm average inventory nếu metric contract yêu cầu bình quân trong kỳ.

### 8.4. AP overdue value

| Trường | Định nghĩa mẫu |
| --- | --- |
| Metric ID | FIN-AP-OVD-001 |
| Owner | Controller/AP Manager theo phân công |
| Grain | Open AP item tại ngày chốt |
| Formula | Tổng remaining amount có due date trước ngày chốt |
| Time basis | Due date và reporting cut-off |
| Exclusion | Khoản đã tất toán; các khoản khác chỉ loại khi policy ghi rõ |
| Dimensions | Pháp nhân, vendor, currency, aging bucket |
| Quality | Mỗi open item có vendor, due date, currency và remaining amount hợp lệ |

### 8.5. Bảng định nghĩa không nên dùng chung nhãn

| Nhãn hiển thị | Định nghĩa cần phân biệt |
| --- | --- |
| Revenue by invoice date | Doanh thu theo ngày hóa đơn |
| Revenue by posting date | Doanh thu theo ngày ghi sổ |
| Revenue by delivery date | Giá trị giao hàng theo ngày giao |
| On-hand inventory | Tồn theo trạng thái và grain đã chọn |
| Available inventory | Tồn có thể dùng cho nhu cầu sau khi loại trạng thái không khả dụng |
| Open AP | Khoản phải trả còn mở |
| Overdue AP | Phần open AP quá hạn theo ngày chốt |

Không đổi tên một measure có công thức khác rồi giữ lại lịch sử như thể không có thay đổi.

## 9. Chỉ tiêu dẫn xuất và phụ thuộc giữa KPI

Một KPI có thể được xây từ nhiều measure nền. Nếu định nghĩa nền thay đổi, các KPI dẫn xuất có thể bị ảnh hưởng.

Ví dụ:

- Gross sales và returns tạo net sales.
- Net sales và average receivables tạo DSO.
- COGS và average inventory tạo inventory turnover.
- Ordered quantity và delivered quantity tạo fulfillment rate.
- Payment due date và remaining AP tạo aging buckets.

Metric catalog cần lưu quan hệ phụ thuộc để khi thay đổi một measure, owner biết những dashboard, báo cáo và KPI nào bị tác động.

### 9.1. Dependency matrix

| Measure nền thay đổi | Chỉ tiêu có thể bị ảnh hưởng |
| --- | --- |
| Net sales | Revenue growth, DSO, margin ratio |
| COGS | Gross margin, inventory turnover |
| Due date | AP aging, overdue AP |
| Accepted quantity | OTD, fulfillment, inventory availability |
| Currency rate | Revenue, AR/AP, margin và báo cáo hợp nhất |

### 9.2. Impact assessment

Trước khi đổi một định nghĩa nền, phải xác định:

- KPI nào phụ thuộc trực tiếp/gián tiếp.
- Dashboard, file export, API và báo cáo định kỳ nào sử dụng.
- Đối tượng ra quyết định nào bị ảnh hưởng.
- Có cần tính lại lịch sử không.
- Có cần duy trì metric version cũ song song không.
- Có ảnh hưởng target, incentive hoặc covenant không.

## 10. Danh mục chỉ tiêu (Metric Catalog)

Metric catalog là nơi người dùng tìm định nghĩa chính thức và trạng thái chứng nhận của chỉ tiêu.

### 10.1. Nội dung catalog

- Metric ID và tên chuẩn.
- Business definition và formula.
- Owner/steward/custodian.
- Grain, dimensions và filter.
- Source of record và lineage.
- Refresh schedule, SLA và quality rules.
- Report/dashboard sử dụng.
- Version, effective date và approval status.
- Classification và quyền truy cập.
- Related metrics và dependencies.

### 10.2. Trạng thái chỉ tiêu

| Trạng thái | Ý nghĩa |
| --- | --- |
| Draft | Đang xây dựng, chưa dùng làm số liệu chính thức |
| In Review | Chờ nghiệp vụ và dữ liệu rà soát |
| Certified | Được phê duyệt làm định nghĩa chính thức |
| Deprecated | Không khuyến nghị dùng cho báo cáo mới |
| Retired | Đã ngừng, chỉ giữ lịch sử/tra cứu |
| Suspended | Tạm ngừng do lỗi dữ liệu hoặc thay đổi nguồn |

Dashboard cần hiển thị hoặc liên kết trạng thái metric. Người dùng không nên nhầm chỉ tiêu Draft với chỉ tiêu Certified.

### 10.3. Tìm kiếm và sử dụng lại

Trước khi tạo KPI mới, người làm báo cáo phải tìm metric catalog để xem đã có measure tương đương chưa. Nếu cần khác biệt, ghi rõ lý do và tạo metric mới hoặc biến thể có tên riêng. Tránh tạo các bản sao cùng nhãn nhưng khác filter.

## 11. Chứng nhận báo cáo và chỉ tiêu

Chứng nhận (certification) là quy trình xác nhận một metric/report đã đạt tiêu chí nghiệp vụ, dữ liệu, bảo mật và vận hành để được dùng làm nguồn tham chiếu chính thức.

### 11.1. Gate chứng nhận

- Định nghĩa và formula được metric owner phê duyệt.
- Nguồn dữ liệu và lineage được xác nhận.
- Kết quả đối soát với nguồn có thẩm quyền đạt ngưỡng.
- Test case và kết quả SIT/UAT được lưu.
- Quyền truy cập và masking đúng.
- Refresh schedule và SLA được thiết lập.
- Data quality monitoring và alert có owner.
- Runbook và đầu mối hỗ trợ đã sẵn sàng.
- Tên, version và trạng thái metric được công bố trong catalog.

### 11.2. Phạm vi chứng nhận

Chứng nhận có thể áp dụng cho:

- Metric definition.
- Semantic model hoặc dataset.
- Dashboard/report cụ thể.
- Data pipeline cung cấp metric.

Một metric được chứng nhận không tự động chứng nhận mọi dashboard dùng nó nếu dashboard có filter, aggregation hoặc logic bổ sung chưa được kiểm tra.

### 11.3. Khi dữ liệu không đạt

Nếu nguồn bị thiếu, job trễ hoặc đối soát sai lệch vượt ngưỡng:

- Đánh dấu dữ liệu chưa sẵn sàng hoặc metric bị ảnh hưởng.
- Thông báo người dùng và owner.
- Không tiếp tục hiển thị trạng thái Certified/Current nếu không còn đúng.
- Ghi nhận số liệu tạm tính nếu được phép, kèm nhãn rõ.
- Chỉ khôi phục trạng thái sau khi chạy lại đối soát và được xác nhận.

## 12. Quy trình thay đổi định nghĩa chỉ tiêu

Định nghĩa KPI có thể thay đổi khi quy trình, chính sách kế toán, tổ chức, nguồn dữ liệu hoặc yêu cầu quản trị thay đổi. Mọi thay đổi cần được kiểm soát để bảo toàn khả năng so sánh.

### 12.1. Change request

Một yêu cầu thay đổi cần có:

- Metric ID và version hiện tại.
- Vấn đề hoặc mục đích thay đổi.
- Định nghĩa/công thức hiện tại và đề xuất.
- Ví dụ số liệu trước/sau.
- Lý do nghiệp vụ và owner đề nghị.
- Dashboard, báo cáo và người dùng bị ảnh hưởng.
- Tác động lịch sử và thời điểm hiệu lực.
- Nguồn dữ liệu hoặc mapping thay đổi.
- Test plan và kế hoạch truyền thông.
- Người duyệt và ngày quyết định.

### 12.2. Phân loại thay đổi

| Loại | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Editorial | Sửa mô tả nhưng không đổi ý nghĩa | Steward review và version metadata |
| Technical no semantic change | Tối ưu query, đổi partition nhưng kết quả giữ nguyên | Regression test và technical approval |
| Semantic change | Đổi tử số, mẫu số, filter hoặc grain | Metric owner approval, impact analysis, version mới |
| Source change | Chuyển source of record hoặc mapping | Data owner/technical owner approval và reconciliation |
| Policy/regulatory change | Đổi quy tắc kế toán hoặc báo cáo | Owner, Finance/Compliance/Legal theo thẩm quyền |

### 12.3. Versioning

Không ghi đè định nghĩa cũ khi thay đổi làm kết quả khác. Tạo version mới, ngày hiệu lực và quyết định có restate lịch sử hay không.

Ví dụ:

- v1: OTD theo ngày giao hàng đầu tiên.
- v2: OTD theo ngày giao đủ toàn bộ số lượng.

Nếu đổi từ v1 sang v2, báo cáo cần ghi rõ thời điểm áp dụng. Có thể duy trì hai measure song song trong giai đoạn chuyển tiếp để giải thích chênh lệch.

### 12.4. Restatement

Khi thay đổi định nghĩa, owner phải quyết định:

- Giữ lịch sử theo định nghĩa tại thời điểm đó.
- Tính lại lịch sử theo định nghĩa mới.
- Cung cấp cả chuỗi lịch sử cũ và chuỗi restated.

Không tự động restate dữ liệu đã công bố hoặc đã dùng trong quyết định quản trị nếu chưa đánh giá tác động và có phê duyệt.

## 13. Quản lý mục tiêu, ngưỡng và diễn giải KPI

Định nghĩa measure và mục tiêu (target) là hai phần khác nhau. Một metric có thể ổn định nhưng target thay đổi theo năm, ngân sách hoặc chiến lược.

### 13.1. Target record

Target cần có:

- Metric ID/version.
- Kỳ và phạm vi tổ chức.
- Giá trị mục tiêu và đơn vị.
- Phương pháp phân bổ target xuống đơn vị.
- Người đề xuất và người phê duyệt.
- Ngày hiệu lực.
- Ngưỡng xanh/vàng/đỏ và cách diễn giải.

### 13.2. Không thay đổi công thức để đạt target

Nếu kết quả KPI không đạt, không được thay filter hoặc mẫu số để làm dashboard chuyển sang xanh. Thay đổi định nghĩa phải có lý do nghiệp vụ độc lập, đánh giá tác động và phê duyệt theo governance.

### 13.3. Diễn giải

Metric catalog nên có mô tả:

- KPI tăng là tốt hay xấu.
- Các nguyên nhân thường gặp.
- Những giới hạn khi so sánh.
- Các chiều cần drill-down.
- Hành động nghiệp vụ được khuyến nghị hoặc cần xem xét.

Diễn giải không thay thế công thức; nó giúp người dùng hiểu ý nghĩa và giới hạn của chỉ tiêu.

## 14. Chất lượng dữ liệu và SLA sau bàn giao

Metric owner chịu trách nhiệm chấp nhận ý nghĩa nghiệp vụ, nhưng vận hành dữ liệu cần các owner kỹ thuật và data steward cụ thể.

### 14.1. Data quality rules

Tùy metric, có thể gồm:

- Completeness: không thiếu trường hoặc bản ghi bắt buộc.
- Validity: giá trị đúng miền và format.
- Uniqueness: không đếm trùng.
- Referential integrity: khóa tham chiếu tồn tại.
- Consistency: tổng hợp giữa module khớp.
- Timeliness: dữ liệu sẵn sàng đúng SLA.
- Accuracy/reconciliation: khớp nguồn có thẩm quyền.

### 14.2. SLA/OLA

| Thành phần | Ví dụ nội dung cần thỏa thuận |
| --- | --- |
| Refresh frequency | Theo giờ, hằng ngày, cuối kỳ |
| Data availability | Hạn dữ liệu sẵn sàng sau cut-off |
| Incident response | Thời gian xác nhận và phân loại sự cố |
| Resolution target | Mục tiêu khôi phục theo mức độ |
| Reconciliation | Lịch, ngưỡng và người xác nhận |
| Planned maintenance | Cửa sổ bảo trì và thông báo |
| Escalation | Cấp xử lý khi vi phạm SLA |

SLA cụ thể phải dựa trên khả năng nền tảng, nhu cầu quyết định và thỏa thuận vận hành. Không cam kết refresh real-time nếu nguồn hoặc quy trình không hỗ trợ.

### 14.3. Incident workflow

1. Phát hiện refresh trễ, dữ liệu thiếu hoặc sai lệch.
2. Gắn metric/report bị ảnh hưởng và mức độ.
3. Thông báo owner, steward, technical custodian và người dùng liên quan.
4. Xác định nguyên nhân ở nguồn, pipeline, mapping, semantic model hay dashboard.
5. Sửa theo change/incident process.
6. Chạy lại data quality và reconciliation.
7. Owner xác nhận kết quả và cho phép bỏ nhãn cảnh báo.
8. Ghi root cause và hành động phòng ngừa.

## 15. Bảo mật và quyền truy cập khi bàn giao

Metric có thể chứa số liệu tài chính, thông tin nhà cung cấp, khách hàng hoặc nhân sự. Việc bàn giao quyền sở hữu không đồng nghĩa cấp quyền truy cập không giới hạn.

### 15.1. Các quyền cần tách

- Xem metric/report.
- Xem chi tiết dữ liệu.
- Export dữ liệu.
- Sửa định nghĩa/semantic model.
- Phát hành/chứng nhận.
- Quản trị workspace và refresh.
- Xem log/điều tra.

### 15.2. Row-level và column-level security

Nếu người dùng chỉ được xem dữ liệu theo pháp nhân, vùng hoặc bộ phận, quyền phải được kiểm tra ở semantic/data layer phù hợp, không chỉ ẩn tab trên dashboard. Trường nhạy cảm có thể cần masking hoặc loại khỏi metric dataset.

### 15.3. Rà soát quyền khi chuyển giao

- Thu hồi tài khoản tạm thời của consultant theo kế hoạch.
- Chuyển quyền quản trị cho người được chỉ định.
- Giữ quyền break-glass theo quy trình.
- Kiểm tra service account, credential ownership và secret rotation.
- Rà soát quyền export và chia sẻ báo cáo.
- Audit các thay đổi quyền và truy cập sau bàn giao.

Không chuyển credential cá nhân hoặc chia sẻ mật khẩu để bàn giao. Dùng quy trình cấp quyền và vault của tổ chức.

## 16. Hồ sơ bàn giao định nghĩa chỉ tiêu

### 16.1. Bộ hồ sơ tối thiểu

| Tài liệu/tài sản | Nội dung |
| --- | --- |
| Metric catalog | Danh mục KPI và trạng thái |
| Metric contracts | Định nghĩa, công thức, grain, filter, time basis |
| Source-to-target mapping | Nguồn, field, transform và target |
| Data lineage | Luồng dữ liệu và phụ thuộc |
| Semantic model | Measures, dimensions, relationships và security |
| Report inventory | Dashboard/report, owner, audience và mục đích |
| Test evidence | SIT/UAT, reconciliation và regression |
| Certification record | Người duyệt, version, ngày hiệu lực |
| SLA/OLA | Refresh, support, incident và escalation |
| Runbooks | Refresh, lỗi dữ liệu, rollback và recovery |
| Access matrix | Quyền xem, sửa, export và quản trị |
| Change log | Lịch sử thay đổi và tác động |
| Known issues | Giới hạn, ngoại lệ và nợ kỹ thuật |
| Contact list | Owner, steward, custodian và nhà cung cấp |

### 16.2. Inventory báo cáo

Mỗi báo cáo nên ghi:

- Report ID và tên.
- Mục đích và người dùng.
- Metric ID/version sử dụng.
- Owner và technical support.
- Workspace/path và lịch refresh.
- Phân loại dữ liệu và quyền.
- Mức độ quan trọng.
- Trạng thái Certified/Draft/Deprecated.
- Phụ thuộc upstream và downstream.

### 16.3. Known issues và giới hạn

Không che giấu vấn đề chưa giải quyết. Ghi rõ:

- Nguồn chưa cung cấp đủ dữ liệu.
- Một số trường hợp đang dùng phương pháp ước tính.
- Chênh lệch được chấp nhận và lý do.
- Dashboard chưa hỗ trợ drill-down.
- Báo cáo phụ thuộc file thủ công.
- Lịch sử chưa được restate.
- Hạn chế về hiệu năng hoặc phân quyền.

Mỗi vấn đề cần owner, tác động, phương án tạm thời và hạn xử lý.

## 17. Quy trình chuyển giao từ dự án sang BAU

### 17.1. Giai đoạn chuẩn bị

1. Lập inventory KPI, dashboard, dataset và pipeline.
2. Xác định owner/steward/custodian cho từng metric.
3. Hoàn thiện metric contract và lineage.
4. Xác nhận nguồn có thẩm quyền, công thức và phạm vi.
5. Đánh giá chất lượng, bảo mật và SLA.
6. Chuẩn bị hồ sơ, runbook và known issues.

### 17.2. Giai đoạn xác nhận

1. Business owner rà soát ý nghĩa và công thức.
2. Data owner/steward xác nhận nguồn và chất lượng.
3. Technical custodian xác nhận pipeline và khả năng vận hành.
4. Report owner xác nhận người dùng và mục đích báo cáo.
5. Security/Privacy xác nhận quyền và phân loại.
6. Người tiếp nhận thực hành xử lý một yêu cầu thay đổi hoặc một incident mẫu.

### 17.3. Giai đoạn tiếp nhận

- Ký biên bản nhận quyền sở hữu và trách nhiệm.
- Chuyển quyền workspace, catalog và công cụ phù hợp.
- Thu hồi quyền tạm thời theo kế hoạch.
- Kích hoạt lịch support và escalation.
- Công bố metric version/status chính thức.
- Theo dõi giai đoạn hypercare và chuyển sang BAU.

### 17.4. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Inventory KPI, report, dataset"] --> B["Draft metric contracts and lineage"]
    B --> C["Assign business and technical owners"]
    C --> D["Validate formula, source, quality and security"]
    D --> E{"Business and technical sign-off?"}
    E -- "No" --> F["Resolve gaps / record known issues"]
    F --> D
    E -- "Yes" --> G["Certify metric and publish version"]
    G --> H["Train receiving owners and run incident drill"]
    H --> I{"Can BAU team operate independently?"}
    I -- "No" --> H
    I -- "Yes" --> J["Accept ownership and transfer access"]
    J --> K["Hypercare, then BAU"]
~~~

## 18. Hypercare và tiêu chí kết thúc hỗ trợ dự án

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live. Trong giai đoạn này, nhóm dự án và nhóm vận hành phối hợp xử lý lỗi, xác nhận số liệu và hoàn thiện tài liệu.

### 18.1. Nội dung theo dõi

- KPI trọng yếu có refresh đúng SLA.
- Số liệu khớp với nguồn có thẩm quyền.
- Không có lỗi nghiêm trọng chưa có owner.
- Người dùng biết metric nào Certified và metric nào tạm thời.
- Dashboard và quyền truy cập hoạt động.
- Nhóm BAU xử lý được lỗi thường gặp theo runbook.
- Change request được ghi nhận và phê duyệt đúng luồng.

### 18.2. Điều kiện kết thúc hypercare

- Không còn incident Critical/High chưa có phương án được phê duyệt.
- Các metric trọng yếu có owner và steward chính thức.
- Metric contract và lineage đã được bàn giao.
- Refresh, reconciliation và alert vận hành ổn định theo thời gian quan sát đã thống nhất.
- Đội BAU hoàn thành bài diễn tập xử lý sự cố.
- Access, credential và quyền quản trị được chuyển giao/thu hồi đúng.
- Known issues có owner và kế hoạch.
- Service desk và escalation đã nhận tài liệu.

Kết thúc hypercare không có nghĩa mọi vấn đề đã biến mất; nghĩa là tổ chức vận hành đã có đủ trách nhiệm, năng lực và quy trình để tiếp tục xử lý.

## 19. RACI cho quyền sở hữu KPI sau dự án

| Hoạt động | Metric Owner | Data Owner/Steward | Report Owner | Technical Custodian | PM/Transition Lead |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác nhận business definition | A/R | C | C | I | C |
| Duyệt formula và phạm vi | A | C | C | R | I |
| Xác nhận source of record | C | A/R | I | C | I |
| Duy trì data quality rules | C | A/R | I | R | I |
| Vận hành pipeline/refresh | I | C | C | A/R | I |
| Quản lý dashboard/audience | C | I | A/R | R | I |
| Phê duyệt semantic change | A/R | C | C | R | I |
| Đánh giá impact/lineage | C | R | C | A/R | I |
| Chứng nhận metric/report | A | R | R | C | I |
| Bàn giao và tiếp nhận | A | R | R | R | R trong giai đoạn chuyển tiếp |
| Kết thúc hypercare | C | C | C | R | A |

RACI phải được cụ thể hóa bằng tên vai trò hoặc đơn vị thực tế. Tránh gán “IT” hoặc “Business” chung chung mà không có người chịu trách nhiệm cuối cùng. Mỗi hoạt động chỉ nên có một vai trò Accountable; PM/Transition Lead điều phối việc chuyển giao nhưng không thay thế Metric Owner trong quyết định về ý nghĩa và định nghĩa KPI. Với mỗi metric, chỉ định một Metric Owner chính; có thể có nhiều contributor và reviewer.

## 20. KPI đo chất lượng bàn giao

| Chỉ số | Cách đo | Mục đích |
| --- | --- | --- |
| Ownership coverage | Metric trọng yếu có owner được chấp nhận / tổng metric trọng yếu | Không để KPI vô chủ |
| Contract completeness | Metric có contract đủ trường / tổng metric trong phạm vi | Độ đầy đủ tài liệu |
| Lineage coverage | Metric truy được tới source of record / tổng metric | Khả năng giải thích |
| Certification coverage | Metric/report được chứng nhận / tổng metric/report chính thức | Mức sẵn sàng sử dụng |
| BAU readiness | Hạng mục vận hành đã được tiếp nhận / tổng hạng mục | Năng lực vận hành |
| SLA compliance | Lần refresh đúng SLA / tổng lần refresh đến hạn | Độ ổn định |
| Reconciliation pass rate | Lần đối soát đạt / tổng lần đối soát | Độ tin cậy dữ liệu |
| Unowned change count | Số thay đổi định nghĩa không có owner/phê duyệt | Rủi ro governance |
| Incident resolution time | Thời gian xử lý sự cố dữ liệu/báo cáo | Hiệu quả hỗ trợ |
| Knowledge transfer completion | Người nhận hoàn thành các bài thực hành / tổng người nhận | Mức tiếp nhận năng lực |

Không dùng tỷ lệ tài liệu đã upload làm đại diện duy nhất cho mức sẵn sàng. Người nhận cần chứng minh họ hiểu định nghĩa, truy được nguồn, giải thích được sai lệch và biết cách thay đổi có kiểm soát.

## 21. Bài tập thực hành: bàn giao KPI doanh thu và OTD

### 21.1. Bối cảnh

Một dự án ERP sắp kết thúc. Nhóm dự án đã xây dựng dashboard điều hành có hai KPI:

- Revenue: doanh thu theo tháng, lấy từ hóa đơn và bút toán.
- OTD: tỷ lệ dòng đơn hàng giao đúng hạn.

Trong kiểm thử, Finance sử dụng posting date để tính Revenue. Sales muốn dùng invoice date. Logistics dùng actual delivery date để đánh giá OTD, trong khi dashboard hiện tại lại lấy ngày xác nhận giao từ hệ thống vận chuyển. Nhóm tư vấn chuẩn bị rời dự án sau giai đoạn hypercare.

### 21.2. Yêu cầu

1. Xác định những điểm chưa đủ rõ trong hai metric definition.
2. Chỉ định Metric Owner, Data Owner/Steward, Report Owner và Technical Custodian.
3. Viết metric contract tối thiểu cho Revenue và OTD.
4. Xác định source of record, grain, time basis và các trường hợp loại trừ.
5. Đề xuất cách xử lý hai định nghĩa Revenue khác nhau.
6. Xác định bằng chứng cần có trước khi chứng nhận dashboard.
7. Lập quy trình thay đổi nếu doanh nghiệp quyết định chuyển Revenue từ posting date sang invoice date.
8. Đề xuất tiêu chí kết thúc hypercare và tiếp nhận BAU.

### 21.3. Hướng dẫn tự đối chiếu

- Revenue theo posting date và Revenue theo invoice date là hai measure có thể cùng hợp lệ nhưng trả lời hai câu hỏi khác nhau. Không đổi công thức ngầm dưới cùng một tên. Metric Owner Finance cần xác nhận chỉ tiêu chính thức; Sales có thể cần measure riêng với tên và mục đích rõ.
- OTD phải chốt grain là dòng đơn hàng hoặc đơn vị đo khác được phê duyệt; xác định thế nào là giao đủ, ngày cam kết nào có hiệu lực và nguồn xác nhận actual delivery.
- Data Owner/Steward xác nhận dữ liệu nguồn, mapping và chất lượng; Technical Custodian vận hành pipeline; Report Owner quản lý dashboard và người dùng.
- Chứng nhận cần formula, lineage, đối soát, SIT/UAT, quyền truy cập, SLA và runbook.
- Thay đổi Revenue cần change request, impact assessment, version mới, quyết định restatement và truyền thông người dùng.
- BAU chỉ nhận khi có owner cụ thể, tài liệu, quyền, SLA, quy trình incident và người nhận đã thực hành được.

## 22. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ chuyển quyền workspace | Không có người chịu trách nhiệm ý nghĩa KPI | Bổ nhiệm Metric Owner và ký nhận |
| Gọi mọi báo cáo là nguồn sự thật | Nhiều công thức mâu thuẫn | Metric catalog và source of record |
| Không ghi grain | Cộng trùng hoặc tổng hợp sai | Chốt grain và additive behavior |
| Chỉ ghi công thức, thiếu filter | Người dùng tính ra số khác | Ghi inclusion/exclusion và time basis |
| Owner là một nhóm chung | Không ai quyết định cuối | Chỉ định một owner chính cho từng metric |
| Không bàn giao lineage | Không tìm được nguyên nhân sai số | Bàn giao source-to-target lineage |
| Chứng nhận dashboard nhưng không chứng nhận metric | Cùng KPI khác nghĩa ở báo cáo khác | Chứng nhận metric và report theo phạm vi |
| Thay công thức không version | Mất khả năng so sánh lịch sử | Versioning, effective date và restatement policy |
| Bỏ qua SLA và incident | Không ai xử lý khi dữ liệu trễ | OLA/SLA, runbook và escalation |
| Giữ quyền consultant sau dự án | Rủi ro truy cập và phụ thuộc | Thu hồi quyền tạm thời và chuyển quyền chính thức |
| Chỉ upload tài liệu, không thực hành | Đội BAU không thể vận hành | Knowledge transfer và incident drill |
| Kết thúc hypercare khi còn lỗi vô chủ | Sự cố chuyển sang vận hành mà không ai nhận | Known issue register và owner/date |

## 23. Checklist nghiệm thu bàn giao quyền sở hữu định nghĩa chỉ tiêu

- [ ] Có inventory metric, dashboard, dataset và pipeline trong phạm vi.
- [ ] Mỗi metric trọng yếu có một Metric Owner chính được chỉ định.
- [ ] Data Owner/Steward, Report Owner và Technical Custodian được phân công.
- [ ] Metric contract ghi purpose, definition, formula, unit, grain và dimensions.
- [ ] Inclusion/exclusion, time basis, timezone và cut-off được xác nhận.
- [ ] Source of record, source-to-target mapping và lineage có thể truy vết.
- [ ] Additive/semi-additive/non-additive behavior được ghi rõ.
- [ ] Data quality rules, reconciliation và SLA có ngưỡng/owner.
- [ ] Metric catalog có version, effective date và certification status.
- [ ] Báo cáo/dashboard được liên kết tới metric ID/version sử dụng.
- [ ] Có dependency và impact assessment cho chỉ tiêu dẫn xuất.
- [ ] Quy trình change request, approval, versioning và restatement được bàn giao.
- [ ] Target/threshold và cách diễn giải được quản lý riêng với công thức.
- [ ] Quyền truy cập, export, admin và credential được rà soát.
- [ ] Runbook, known issues, contact list và escalation được bàn giao.
- [ ] Người nhận thực hành giải thích KPI, kiểm tra nguồn và xử lý incident mẫu.
- [ ] Hypercare có tiêu chí kết thúc và người phê duyệt.
- [ ] Biên bản tiếp nhận ghi rõ phạm vi, trách nhiệm và ngày hiệu lực.

**Nguyên tắc cần nhớ:** sau dự án, KPI phải có một chủ sở hữu nghiệp vụ chịu trách nhiệm về ý nghĩa và quyết định thay đổi; dữ liệu, báo cáo và pipeline phải có các owner vận hành tương ứng. Bàn giao chỉ hoàn tất khi định nghĩa có thể tái tạo, nguồn có thể truy vết, thay đổi có kiểm soát và đội BAU có thể giải thích cũng như xử lý sự cố độc lập.
