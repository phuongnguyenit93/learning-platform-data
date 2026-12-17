# Lập báo cáo quản trị hoặc báo cáo bắt buộc đầu tiên

## 1. Mục tiêu và bối cảnh chu kỳ đầu vận hành

Sau khi ERP được đưa vào sử dụng, doanh nghiệp cần hoàn thành chu kỳ vận hành đầu tiên và phát hành các báo cáo phục vụ điều hành hoặc nghĩa vụ báo cáo bên ngoài. Đây là lần đầu dữ liệu giao dịch thực tế đi qua các quy trình mới, được ghi nhận vào sổ phụ, chuyển vào sổ cái, tổng hợp theo kỳ và trình bày trên báo cáo. Một báo cáo có thể được tạo thành công về mặt kỹ thuật nhưng vẫn sai do dữ liệu đầu vào chưa đầy đủ, mapping tài khoản chưa đúng, giao dịch đến muộn, kỳ kế toán chưa khóa hoặc công thức chỉ tiêu chưa được xác nhận.

**Báo cáo quản trị** cung cấp thông tin cho lãnh đạo và người quản lý để theo dõi kết quả, chi phí, dòng tiền, tồn kho, năng suất và các quyết định vận hành. **Báo cáo bắt buộc** được lập theo yêu cầu pháp luật, chuẩn mực, cơ quan quản lý hoặc hợp đồng áp dụng cho pháp nhân và hoạt động cụ thể. Hai loại báo cáo có thể dùng chung dữ liệu nguồn nhưng có mục đích, cấu trúc, quy tắc trình bày, quy trình phê duyệt và thời hạn khác nhau.

Bài học thuộc chương **Chu kỳ đầu vận hành** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, báo cáo đầu tiên phải chứng minh dữ liệu được kết nối xuyên suốt từ giao dịch, sổ phụ và sổ cái đến chỉ tiêu báo cáo; người chịu trách nhiệm kiểm tra, phê duyệt và phát hành cũng phải được xác định.

Sau bài học, người học có thể:
- Xác định danh mục, mục đích, đối tượng nhận và chủ sở hữu báo cáo.
- Phân biệt báo cáo quản trị với báo cáo bắt buộc.
- Thiết lập kỳ, cut-off, phiên bản và nguồn dữ liệu.
- Đối soát dữ liệu từ module nghiệp vụ đến sổ cái và báo cáo.
- Xác định công thức KPI, quy tắc tổng hợp và mapping tài khoản.
- Kiểm tra báo cáo theo pháp nhân, đơn vị, tiền tệ và kỳ.
- Tổ chức kiểm tra, ký duyệt, phát hành và lưu bằng chứng.
- Xử lý báo cáo sai, điều chỉnh và phát hành lại có kiểm soát.
- Thiết lập lịch lập báo cáo định kỳ sau chu kỳ đầu tiên.

**Phạm vi:** nội dung trình bày nguyên tắc và ví dụ minh họa. Báo cáo bắt buộc, biểu mẫu, cơ sở kế toán, cách tính thuế, kỳ hạn nộp và yêu cầu ký số phải được xác định theo pháp nhân, ngành nghề, nơi hoạt động và quy định hiện hành đã được bộ phận pháp chế/kế toán xác nhận. Không suy ra một nghĩa vụ pháp lý cụ thể chỉ từ tên báo cáo trong ERP.

## 2. Kết quả cần đạt ở lần lập báo cáo đầu tiên

Báo cáo đầu tiên không chỉ là một file PDF hoặc bảng tính. Kết quả cần có một gói báo cáo có thể truy vết và tái lập, gồm:

1. Danh mục báo cáo thuộc phạm vi kỳ đầu.
2. Kỳ báo cáo, ngày chốt dữ liệu và thời điểm trích xuất.
3. Định nghĩa chỉ tiêu, công thức và đơn vị tính.
4. Nguồn dữ liệu và phiên bản mapping.
5. Kết quả kiểm tra chất lượng và đối soát.
6. Danh sách ngoại lệ, điều chỉnh và cách xử lý.
7. Bản nháp báo cáo và kết quả kiểm tra độc lập.
8. Xác nhận của chủ dữ liệu/chủ quy trình và người phê duyệt.
9. Bản phát hành cuối, phiên bản, thời điểm và danh sách người nhận.
10. Hồ sơ lưu trữ để có thể giải thích số liệu về sau.

Một báo cáo được xem là sẵn sàng phát hành khi người nhận có thể hiểu chỉ tiêu, biết số liệu lấy từ đâu, kỳ nào được phản ánh, sai lệch nào còn tồn tại và ai đã chấp thuận kết quả.

## 3. Phân biệt báo cáo quản trị và báo cáo bắt buộc

| Tiêu chí | Báo cáo quản trị | Báo cáo bắt buộc |
|---|---|---|
| Mục đích | Điều hành, phân tích, ra quyết định | Đáp ứng yêu cầu pháp luật/cơ quan quản lý/chuẩn mực áp dụng |
| Người sử dụng | Ban lãnh đạo, trưởng bộ phận, quản lý đơn vị | Cơ quan quản lý, kiểm toán, đối tác hoặc bên nhận được chỉ định |
| Cấu trúc | Có thể tùy chỉnh theo nhu cầu quản trị | Theo biểu mẫu, nội dung và quy tắc được yêu cầu |
| Kỳ báo cáo | Ngày, tuần, tháng, quý, năm hoặc theo sự kiện | Theo quy định cụ thể áp dụng cho đối tượng báo cáo |
| Chỉ tiêu | KPI, ngân sách, forecast, vận hành | Chỉ tiêu và thuyết minh theo cơ sở báo cáo áp dụng |
| Phê duyệt | Chủ dữ liệu, quản lý nghiệp vụ, lãnh đạo | Người có thẩm quyền theo quy định và governance |
| Thay đổi | Có thể điều chỉnh theo nhu cầu đã phê duyệt | Thay đổi phải tuân thủ quy tắc và thủ tục áp dụng |
| Phân phối | Theo nhu cầu và quyền nội bộ | Theo danh sách và kênh được phép |
| Lưu trữ | Theo chính sách quản trị thông tin | Theo yêu cầu lưu trữ, kiểm toán và pháp lý |

Một báo cáo quản trị không tự động trở thành báo cáo bắt buộc chỉ vì có các chỉ tiêu giống nhau. Ngược lại, một báo cáo bắt buộc có thể dùng số liệu từ ERP nhưng vẫn cần bước kiểm tra, chuyển đổi và xác nhận theo yêu cầu bên nhận.

## 4. Lập danh mục báo cáo và xác định chủ sở hữu

### 4.1. Report inventory

Trước khi lập báo cáo, tạo danh mục có các trường:

| Trường | Nội dung |
|---|---|
| Report ID | Mã duy nhất |
| Tên báo cáo | Tên nghiệp vụ và tên hiển thị |
| Loại | Quản trị, bắt buộc, kiểm soát hoặc vận hành |
| Mục đích | Quyết định hoặc nghĩa vụ mà báo cáo hỗ trợ |
| Entity/scope | Pháp nhân, site, đơn vị, bộ phận |
| Kỳ/tần suất | Ngày, tuần, tháng, quý, năm |
| Cut-off | Thời điểm chốt giao dịch |
| Data owner | Người chịu trách nhiệm dữ liệu |
| Report owner | Người chịu trách nhiệm nội dung báo cáo |
| Reviewer/approver | Người kiểm tra và người duyệt |
| Source systems | ERP, WMS, MES, CRM, ngân hàng, hệ thống khác |
| Output/channel | Dashboard, PDF, bảng tính, cổng nộp, kho tài liệu |
| Access classification | Mức độ bảo mật và nhóm được truy cập |
| Retention | Thời hạn và nơi lưu theo chính sách |
| Version/status | Phiên bản định nghĩa và trạng thái |

### 4.2. Ví dụ danh mục báo cáo đầu kỳ

| Report ID | Báo cáo | Loại | Chủ sở hữu |
|---|---|---|---|
| MGT-01 | Kết quả kinh doanh theo tháng | Quản trị | Finance Controller |
| MGT-02 | Doanh thu và biên lợi nhuận theo sản phẩm/kênh | Quản trị | Sales Finance |
| MGT-03 | Tuổi nợ phải thu và phải trả | Quản trị/kiểm soát | AR/AP Lead |
| MGT-04 | Tồn kho và hàng chậm luân chuyển | Quản trị | Inventory Controller |
| MGT-05 | Dòng tiền và dự báo thanh khoản | Quản trị | Treasury |
| MGT-06 | Tiến độ mua hàng và giao hàng nhà cung cấp | Quản trị | Procurement |
| MGT-07 | Sản lượng, tiêu hao và chi phí sản xuất | Quản trị | Production/Costing |
| FIN-01 | Báo cáo tài chính theo cơ sở áp dụng | Bắt buộc hoặc nội bộ tùy phạm vi | Chief Accountant/Finance Owner |
| TAX-01 | Báo cáo thuế theo nghĩa vụ áp dụng | Bắt buộc nếu pháp nhân thuộc diện | Tax Owner |
| REG-01 | Báo cáo chuyên ngành/cơ quan quản lý | Theo phạm vi pháp nhân | Regulatory Reporting Owner |

Tên và nội dung của các báo cáo FIN-01, TAX-01, REG-01 chỉ là nhãn quản lý danh mục. Dự án phải xác định chính xác biểu mẫu và nghĩa vụ áp dụng; không được mặc định mọi pháp nhân phải nộp tất cả báo cáo này.

### 4.3. Xác định người chịu trách nhiệm

- **Data Owner:** xác nhận nguồn và chất lượng dữ liệu.
- **Report Owner:** định nghĩa nội dung, công thức, bộ lọc và cách trình bày.
- **Reviewer:** kiểm tra độc lập số liệu và ngoại lệ.
- **Approver:** chấp thuận phát hành theo thẩm quyền.
- **Publisher:** chạy và phát hành đúng phiên bản đến đúng người nhận.
- **System Owner:** duy trì job, quyền, kết nối và môi trường báo cáo.

Một người có thể giữ nhiều vai trò ở báo cáo ít rủi ro nếu policy cho phép; với báo cáo tài chính, báo cáo bắt buộc hoặc dữ liệu nhạy cảm, phải giữ tính độc lập cần thiết giữa người lập, người kiểm tra và người phê duyệt.

## 5. Xác định kỳ báo cáo và cut-off

### 5.1. Kỳ báo cáo

Trước khi chạy, phải xác định:
- Pháp nhân và đơn vị được bao gồm.
- Ngày bắt đầu và kết thúc kỳ.
- Múi giờ và quy tắc timestamp.
- Ngày hạch toán (posting date) và ngày chứng từ (document date).
- Quy tắc ghi nhận giao dịch đến muộn.
- Trạng thái kỳ kế toán (mở, đang close, đã khóa).
- Có bao gồm điều chỉnh cuối kỳ hay không.
- Phiên bản snapshot dùng để lập báo cáo.

Ngày chứng từ, ngày phát sinh nghiệp vụ và ngày hạch toán có thể khác nhau. Báo cáo phải sử dụng đúng thuộc tính thời gian theo định nghĩa chỉ tiêu và cơ sở báo cáo, không tự động dùng timestamp hệ thống.

### 5.2. Cut-off và giao dịch đến muộn

Ví dụ một hàng hóa nhận thực tế vào ngày cuối tháng nhưng GR chỉ được ghi vào ERP ngày đầu tháng sau. Report Owner và Finance phải xác định:
- Ngày nào quyết định kỳ ghi nhận theo chính sách?
- Có chứng từ/accrual cần ghi nhận tại kỳ trước không?
- Ai có quyền phê duyệt điều chỉnh?
- Báo cáo nào bị ảnh hưởng: tồn kho, GR/IR, AP, giá vốn hay KPI giao hàng?
- Điều chỉnh có được ghi vào kỳ đã khóa hay phải qua kỳ sau?

Không sửa ngày giao dịch để làm báo cáo “đẹp” nếu không có căn cứ và phê duyệt. Giao dịch đến muộn phải có exception log, quyết định xử lý và bằng chứng.

### 5.3. Khóa kỳ và snapshot

Quy trình có thể gồm:
1. Thông báo cut-off.
2. Xác nhận các job/batch trọng yếu đã hoàn tất.
3. Xác nhận interface và queue không còn giao dịch chưa xử lý vượt ngưỡng.
4. Chạy các bước close được phê duyệt.
5. Lưu snapshot/report run ID.
6. Chạy báo cáo nháp.
7. Đối soát và xử lý ngoại lệ.
8. Khóa kỳ theo thẩm quyền.
9. Phát hành bản cuối.

Nếu phải chạy lại sau khi dữ liệu thay đổi, cần tạo run/version mới và giải thích chênh lệch với bản trước.

## 6. Xác định nguồn dữ liệu và data lineage

### 6.1. Từ giao dịch đến chỉ tiêu

Mỗi chỉ tiêu phải truy được chuỗi:

~~~text
Giao dịch nguồn
   |
   v
Module nghiệp vụ / Interface
   |
   v
Subledger hoặc dữ liệu vận hành
   |
   v
Journal / General Ledger
   |
   v
Data mart / Semantic model
   |
   v
Công thức và bộ lọc báo cáo
   |
   v
Bản phát hành và người nhận
~~~

Không phải mọi báo cáo quản trị đều lấy trực tiếp từ GL. Ví dụ báo cáo tồn kho theo vị trí cần chi tiết từ inventory subledger; báo cáo năng suất cần dữ liệu production confirmation; báo cáo ngân hàng cần bank statement. Tuy nhiên, các số liệu tài chính tổng hợp phải có khả năng đối chiếu với sổ cái hoặc nguồn kiểm soát thích hợp.

### 6.2. Data lineage register

Mỗi trường/chỉ tiêu cần lưu:
- Report ID và KPI ID.
- Tên trường trên báo cáo.
- Source system/table/view hoặc API.
- Source field và business key.
- Mapping/transformation.
- Filter và aggregation.
- Currency/UOM conversion.
- Time basis và timezone.
- Data owner.
- Report definition version.
- Thời điểm extract và snapshot ID.

Nếu một chỉ tiêu được tổng hợp từ nhiều nguồn, ghi rõ cách loại trùng và quy tắc chọn bản ghi. Không cộng cùng một giao dịch từ ERP và WMS nếu hai hệ thống cùng phản ánh một sự kiện.

## 7. Thiết kế công thức KPI và quy tắc trình bày

### 7.1. Định nghĩa KPI

Một KPI cần có:
- Tên và mục đích.
- Công thức tử số/mẫu số.
- Đơn vị và độ chính xác.
- Phạm vi tổ chức/sản phẩm/khách hàng.
- Kỳ đo và timestamp.
- Nguồn dữ liệu.
- Quy tắc loại trừ.
- Ngưỡng cảnh báo/target.
- Owner và người duyệt định nghĩa.

Ví dụ:

| KPI | Công thức minh họa | Lưu ý |
|---|---|---|
| Doanh thu thuần | Doanh thu bán hàng − giảm trừ theo chính sách | Xác định tax và freight |
| Biên lợi nhuận gộp | (Doanh thu thuần − Giá vốn) / Doanh thu thuần | Quy tắc landed cost và returns |
| DSO | AR bình quân / doanh thu tín dụng trong kỳ × số ngày kỳ | Cần thống nhất phương pháp |
| Tỷ lệ giao hàng đúng hạn | Số lượng giao đúng hạn / tổng số lượng đủ điều kiện | Chốt due date và actual date |
| Vòng quay tồn kho | Giá vốn / tồn kho bình quân | Cần xác định cách tính bình quân |
| Tỷ lệ invoice match lần đầu | Invoice match không ngoại lệ / invoice được kiểm tra | Xác định mẫu số và thời điểm |

Công thức trong bảng là ví dụ quản trị. Không dùng chúng thay cho định nghĩa đã được doanh nghiệp phê duyệt hoặc công thức bắt buộc theo quy định.

### 7.2. Quy tắc đơn vị và dấu

- Quy định đơn vị tiền tệ: VND, nghìn đồng, triệu đồng hoặc ngoại tệ.
- Nêu rõ báo cáo theo số nguyên hay số thập phân.
- Thống nhất dấu âm/dương cho doanh thu, chi phí, tài sản và công nợ.
- Nêu rõ số trước hay sau thuế.
- Xác định tỷ giá và ngày tỷ giá.
- Quy định UOM gốc và quy tắc quy đổi.
- Tránh làm tròn ở từng dòng nếu yêu cầu tính tổng trên số chưa làm tròn.
- Hiển thị chú thích cho số ước tính, accrual hoặc chưa đối soát.

### 7.3. So sánh kỳ đầu

Ở kỳ vận hành đầu tiên, có thể chưa có kỳ trước trên ERP hoặc dữ liệu so sánh không cùng cơ sở. Khi đó:
- Không tạo số kỳ trước giả để làm biểu đồ.
- Dùng baseline đã được xác nhận nếu có.
- Phân biệt dữ liệu lịch sử được migrate với dữ liệu phát sinh trên ERP mới.
- Nếu so sánh ngân sách/forecast, ghi phiên bản và ngày phê duyệt.
- Đánh dấu “không có cơ sở so sánh” khi phù hợp.
- Không so sánh kỳ ngắn với kỳ đủ ngày nếu không chuẩn hóa.

## 8. Lập báo cáo quản trị đầu tiên

### 8.1. Báo cáo kết quả kinh doanh

Một cấu trúc thường dùng:
- Doanh thu gộp.
- Giảm trừ doanh thu.
- Doanh thu thuần.
- Giá vốn.
- Lợi nhuận gộp.
- Chi phí bán hàng.
- Chi phí quản lý.
- Chi phí tài chính.
- Thu nhập/chi phí khác.
- Lợi nhuận trước thuế.
- Thuế thu nhập theo cơ sở áp dụng.
- Lợi nhuận sau thuế.

Các dòng cần map từ tài khoản hoặc mô hình dữ liệu được duyệt. Cần kiểm tra tài khoản chưa được gán, tài khoản map nhiều nơi, tài khoản sai chiều và journal thủ công cuối kỳ.

### 8.2. Báo cáo doanh thu và biên lợi nhuận

Có thể phân tích theo:
- Pháp nhân, đơn vị kinh doanh và kênh.
- Khách hàng/nhóm khách hàng.
- Sản phẩm/nhóm sản phẩm.
- Khu vực hoặc nhân viên bán hàng.
- Đơn hàng, hóa đơn và ngày ghi nhận.

Đối soát doanh thu với billing/AR và GL. Đối soát giá vốn với inventory/COGS. Xác định rõ returns, credit memo, discount, freight và tax có nằm trong chỉ tiêu hay không.

### 8.3. Báo cáo tuổi nợ AR/AP

Cần hiển thị:
- Partner và chứng từ.
- Ngày chứng từ, ngày đến hạn.
- Số tiền gốc, số đã thanh toán, số dư mở.
- Nhóm tuổi nợ theo ngày quá hạn.
- Trạng thái dispute/block.
- Currency và quy tắc quy đổi.
- Tổng theo partner và đối chiếu tài khoản kiểm soát.

Khoản chưa đến hạn không được xếp vào bucket quá hạn. Khoản credit hoặc số dư âm phải được xử lý theo quy tắc đã duyệt, không tự bù trừ giữa các đối tác.

### 8.4. Báo cáo tồn kho

Nên có:
- Material, plant, warehouse, storage location.
- Lot/serial và stock type.
- Quantity theo UOM.
- Giá trị và phương pháp định giá.
- Hàng quality hold, blocked, consignment hoặc in-transit.
- Tồn chậm luân chuyển/obsolete theo rule.
- Chênh lệch kiểm kê và giao dịch chưa post.

Đối soát inventory subledger với tài khoản tồn kho GL; kiểm tra hàng đang vận chuyển, hàng giữ chất lượng và giao dịch sau cut-off.

### 8.5. Báo cáo dòng tiền và ngân quỹ

Tách:
- Số dư ngân hàng đã đối chiếu.
- Thu/chi thực tế.
- Payment đã gửi nhưng chưa có kết quả.
- Giao dịch Unknown.
- Dự báo dòng tiền từ AR/AP và kế hoạch vận hành.
- Hạn mức và covenant nếu thuộc phạm vi.

Không coi ACK ngân hàng là tiền đã ghi nợ/ghi có. Giao dịch chưa rõ kết quả phải được trình bày riêng, không đưa vào số đã thanh toán.

### 8.6. Báo cáo vận hành mua hàng và sản xuất

Mua hàng có thể theo dõi PR-to-PO cycle, PO receipt completion, supplier on-time delivery, invoice exception và backlog. Sản xuất có thể theo dõi kế hoạch/actual output, yield, scrap, material consumption, WIP và variance. Mỗi KPI phải định nghĩa nguồn sự kiện và cách tính thời điểm.

## 9. Chuẩn bị báo cáo bắt buộc

### 9.1. Xác định nghĩa vụ áp dụng

Trước khi cấu hình hoặc phát hành:
1. Xác định pháp nhân và nơi hoạt động.
2. Xác định ngành nghề, loại hình và chế độ áp dụng.
3. Xác định cơ quan/bên nhận và mục đích báo cáo.
4. Xác định biểu mẫu, nội dung, kỳ và hạn nộp từ nguồn có thẩm quyền.
5. Xác định cơ sở kế toán, thuế và chuẩn mực áp dụng.
6. Xác định người ký, phương thức nộp và chứng từ đính kèm.
7. Xác định quy tắc sửa, bổ sung hoặc nộp lại.
8. Lưu phiên bản yêu cầu và ngày hiệu lực.

ERP có thể cung cấp report template nhưng không thay thế trách nhiệm xác nhận nghĩa vụ. Khi quy định thay đổi, Legal/Tax/Finance Owner phải xác nhận phiên bản mới và đánh giá tác động.

### 9.2. Mapping tài khoản và biểu mẫu

- Lập mapping từ tài khoản GL đến chỉ tiêu biểu mẫu.
- Kiểm tra tài khoản chưa map hoặc map trùng.
- Kiểm tra tài khoản điều chỉnh, tài khoản ngoại bảng và tài khoản đặc thù theo cơ sở áp dụng.
- Xác định cách trình bày số âm/dương.
- Xác định phân loại ngắn hạn/dài hạn nếu biểu mẫu yêu cầu.
- Xác định thuyết minh và nguồn số liệu.
- Đối chiếu tổng chỉ tiêu với Trial Balance và sổ phụ.
- Ghi lại mapping version và người phê duyệt.

### 9.3. Kiểm soát trước khi nộp

- Đúng pháp nhân, kỳ và biểu mẫu.
- Đúng phiên bản yêu cầu đang có hiệu lực.
- Số liệu đã được đối chiếu.
- Không còn khoản ngoại lệ trọng yếu chưa xử lý.
- Các thuyết minh và phụ lục đầy đủ.
- Người ký có thẩm quyền.
- Chữ ký số/credential được bảo vệ.
- Bản nộp và biên nhận được lưu.
- Có lịch theo dõi phản hồi hoặc yêu cầu bổ sung.

Không tự suy đoán deadline, biểu mẫu hoặc cách tính thuế từ ví dụ chung. Các nghĩa vụ đó phải được xác minh theo trường hợp cụ thể trước khi vận hành.

## 10. Đối soát trước khi lập báo cáo

### 10.1. Đối soát module với GL

| Domain | Đối soát cần thực hiện |
|---|---|
| AR | Tổng open item theo customer và invoice với tài khoản phải thu |
| AP | Tổng open item theo supplier và invoice với tài khoản phải trả |
| Inventory | Giá trị theo material/site/stock type với tài khoản tồn kho |
| Fixed Assets | Gross cost, accumulated depreciation, NBV với tài khoản tài sản/hao mòn |
| Cash/Bank | Số dư bank subledger với statement và GL |
| Sales | Billing, returns, tax và revenue posting |
| Procurement | GR/IR, invoice receipt và AP |
| Production | WIP, material consumption, variance và settlement |
| Payroll | Payroll result, liability và expense nếu thuộc phạm vi |

### 10.2. Đối soát theo khóa

Không chỉ so tổng:
- Theo partner và chứng từ.
- Theo material, lot, location và UOM.
- Theo asset ID.
- Theo bank account và statement line.
- Theo company code, profit center, cost center.
- Theo currency và exchange rate.
- Theo posting date và document date.

Tổng bằng nhau nhưng các dòng bị hoán đổi giữa hai khách hàng hoặc hai tài khoản vẫn là sai lệch. Cần kiểm tra cả record count, distinct key count, amount, status và orphan.

### 10.3. Trial Balance và control accounts

- Tổng Nợ bằng tổng Có.
- Các tài khoản kiểm soát khớp subledger.
- Không double count opening balance và open items.
- Không đưa NBV vào thêm nếu đã có gross cost và accumulated depreciation.
- Journal thủ công có approval và reference.
- Tài khoản suspense/clearing có owner và disposition.
- Kỳ kế toán và currency đúng.

## 11. Kiểm tra chất lượng dữ liệu báo cáo

Các kiểm tra tối thiểu:
- Completeness: đủ giao dịch và trường bắt buộc.
- Accuracy: giá trị và mapping đúng.
- Validity: mã, trạng thái, ngày và đơn vị hợp lệ.
- Uniqueness: không đếm một giao dịch hai lần.
- Consistency: subledger, GL và data mart nhất quán.
- Timeliness: dữ liệu đúng snapshot/cut-off.
- Referential integrity: không có partner/material/account orphan.
- Traceability: có source key, target key, report run và lineage.

Kiểm tra dữ liệu đến muộn, bị từ chối, dead-letter, pending và Unknown. Một report job thành công không chứng minh mọi record đã được xử lý.

## 12. Quy trình lập và phát hành báo cáo đầu tiên

Một quy trình tham khảo:

1. **Initiate:** mở lịch báo cáo, xác nhận Report ID, kỳ và scope.
2. **Freeze/cut-off:** xác nhận thời điểm chốt và quy tắc giao dịch đến muộn.
3. **Close preparation:** hoàn tất batch, accrual, depreciation, inventory costing và các bước close đã duyệt.
4. **Extract:** chạy dữ liệu theo snapshot và version.
5. **Validate:** kiểm tra completeness, mapping, duplicate và data quality.
6. **Reconcile:** đối chiếu subledger, GL, nguồn ngoài và control totals.
7. **Calculate:** chạy công thức KPI và report transformation.
8. **Review:** Report Owner kiểm tra logic, xu hướng, ngoại lệ và presentation.
9. **Approve:** Finance/Process Owner và cấp có thẩm quyền ký.
10. **Publish/submit:** phát hành đúng kênh, người nhận và deadline.
11. **Archive:** lưu bản cuối, dữ liệu nguồn, log và sign-off.
12. **Monitor:** theo dõi phản hồi, yêu cầu sửa và kỳ kế tiếp.

Nếu một bước fail, ghi nhận issue, owner và quyết định. Không bỏ qua lỗi chỉ để hoàn thành lịch phát hành.

## 13. Kiểm thử báo cáo trước khi sử dụng

### 13.1. Functional test

- Đúng filter, kỳ, pháp nhân và đơn vị.
- Đúng công thức và cách làm tròn.
- Đúng grouping, subtotal và grand total.
- Đúng dấu và đơn vị tiền tệ.
- Đúng logic loại trừ và trạng thái.
- Drill-down đến chứng từ nguồn.
- Export và print không làm thay đổi số liệu.
- Report refresh phản ánh đúng snapshot/version.

### 13.2. Reconciliation test

- Tổng doanh thu khớp billing/GL theo định nghĩa.
- AR/AP aging khớp open items.
- Inventory report khớp inventory subledger và GL.
- Fixed asset report khớp asset register.
- Cash report khớp bank reconciliation.
- KPI vận hành khớp nguồn sự kiện.
- Báo cáo bắt buộc khớp mapping và biểu mẫu đã duyệt.

### 13.3. Regression và parallel run

Nếu có báo cáo từ hệ thống cũ:
- Chọn cùng kỳ và cùng phạm vi.
- Chuẩn hóa khác biệt về chart of accounts, UOM, currency và cutoff.
- Phân loại variance do migration, thiết kế hoặc chính sách.
- Không yêu cầu hai hệ thống có cùng số khi cơ sở ghi nhận khác nhau mà chưa chuẩn hóa.
- Lưu report definition và mapping version của mỗi hệ thống.

Parallel run phải có tiêu chí sai lệch và người phê duyệt. Không copy số từ báo cáo cũ vào ERP mới chỉ để làm hai báo cáo trùng nhau.

## 14. Bảo mật và phân phối báo cáo

Báo cáo có thể chứa giá, lương, công nợ, dữ liệu khách hàng, tài khoản ngân hàng và kết quả tài chính. Cần:
- Role-based access theo pháp nhân, đơn vị và vai trò.
- Row-level security khi người dùng chỉ được xem một phần dữ liệu.
- Phân biệt quyền xem, chạy, export, sửa định nghĩa và phát hành.
- Hạn chế tải xuống dữ liệu nhạy cảm.
- Kiểm soát email, thư mục chia sẻ và kênh phát hành.
- Audit người chạy, người xem, người export và người phê duyệt.
- Dùng bản đã mask khi cần chia sẻ cho mục đích kiểm thử.
- Thu hồi quyền tạm sau khi hoàn tất.

Không gửi báo cáo tài chính hoặc dữ liệu cá nhân đến danh sách nhận chưa được xác minh. File đính kèm cần có phân loại, quyền truy cập và thời hạn lưu phù hợp.

## 15. Phê duyệt và sign-off

### 15.1. Các lớp xác nhận

| Lớp | Người xác nhận | Nội dung |
|---|---|---|
| Source validation | Data Owner | Nguồn, completeness, mapping |
| Domain reconciliation | Process/Domain Owner | Sổ phụ, số lượng và trạng thái |
| Financial review | Finance Controller | GL, control accounts, kỳ và số liệu |
| Report review | Report Owner | Công thức, filter, presentation |
| Compliance review | Tax/Legal/Regulatory Owner khi áp dụng | Biểu mẫu, nghĩa vụ và nội dung |
| Final approval | Người có thẩm quyền | Cho phép phát hành/nộp |
| Publication control | Publisher/Records Owner | Đúng bản, đúng người nhận, lưu bằng chứng |

### 15.2. Nội dung sign-off

Biên bản cần nêu:
- Report ID và version.
- Kỳ, pháp nhân, scope và snapshot.
- Tổng số record và control totals.
- Các đối soát đã thực hiện.
- Variance và disposition.
- Defect/risk còn mở.
- Xác nhận công thức và mapping.
- Người lập, reviewer và approver.
- Thời điểm phê duyệt.
- Kênh phát hành và danh sách nhận.

Không ký “đã xem” nếu chưa xác định người ký chịu trách nhiệm về nội dung nào. Sign-off phải nêu phạm vi xác nhận.

## 16. Xử lý sai lệch và phát hành lại

### 16.1. Trước khi phát hành

Nếu phát hiện sai:
- Dừng phát hành.
- Ghi issue/defect và phạm vi ảnh hưởng.
- Xác định nguồn sai: transaction, master, mapping, formula, filter, currency hoặc cut-off.
- Sửa theo quy trình được duyệt.
- Chạy lại báo cáo bằng report run/version mới.
- Reconcile lại các chỉ tiêu bị ảnh hưởng.
- Xin sign-off mới.

### 16.2. Sau khi phát hành

Nếu bản phát hành có sai lệch:
1. Đánh giá mức độ và người nhận bị ảnh hưởng.
2. Thông báo theo quy trình được phê duyệt.
3. Bảo toàn bản đã phát hành và evidence gốc.
4. Xác định có cần điều chỉnh ERP, báo cáo hay cả hai.
5. Ghi nhận lý do và approval cho điều chỉnh.
6. Tạo phiên bản thay thế/restated report nếu policy yêu cầu.
7. Liên kết bản cũ và bản mới.
8. Gửi lại đúng danh sách người nhận.
9. Lưu biên nhận và xác nhận.
10. Mở problem record nếu nguyên nhân có khả năng tái diễn.

Không ghi đè bản đã phát hành mà không giữ lịch sử. Nếu báo cáo bắt buộc đã nộp, cách sửa/bổ sung phải theo quy trình của cơ quan nhận và tư vấn chuyên môn có thẩm quyền.

## 17. Lưu trữ, tái lập và kiểm toán

Lưu trữ tối thiểu theo policy áp dụng:
- Report file và format phát hành.
- Report ID, version và definition.
- Snapshot ID và timestamp.
- Source extract hoặc reference đến kho dữ liệu.
- Mapping và transformation version.
- Filter, parameter và user.
- Log chạy và lỗi.
- Reconciliation report.
- Variance/exception log.
- Sign-off và decision log.
- Danh sách người nhận và bằng chứng gửi/nộp.
- Bản cũ nếu có phát hành lại.

Một người kiểm toán hoặc người tiếp nhận sau này phải có thể tái lập vì sao con số được tạo ra, từ nguồn nào và theo công thức/version nào. Tuân thủ retention và quyền truy cập theo chính sách và nghĩa vụ áp dụng; không lưu bản sao không kiểm soát.

## 18. Chu kỳ báo cáo định kỳ sau lần đầu

Sau khi hoàn thành kỳ đầu:
- Duy trì report calendar và owner.
- Tự động hóa extract, calculation và distribution ở mức phù hợp.
- Giữ checkpoint kiểm soát trước khi phát hành.
- Theo dõi data freshness và job completion.
- Quản lý thay đổi định nghĩa KPI qua version.
- Đánh giá định kỳ mapping tài khoản và dimension.
- Theo dõi feedback của người dùng.
- Cập nhật dashboard và report catalogue.
- Định kỳ kiểm tra quyền truy cập.
- Theo dõi thời gian lập báo cáo và tỷ lệ lỗi.

Không tự động phát hành báo cáo bắt buộc chỉ vì scheduled job thành công. Cần giữ bước phê duyệt và xác nhận theo nghĩa vụ áp dụng.

## 19. Ví dụ minh họa báo cáo kết quả kinh doanh đầu tiên

Công ty giả lập An Phú lập báo cáo quản trị tháng đầu tiên. Số liệu minh họa tính bằng triệu đồng, không đại diện cho biểu mẫu pháp định.

| Chỉ tiêu | Giá trị |
|---|---:|
| Doanh thu gộp | 1.250 |
| Giảm trừ doanh thu | (50) |
| Doanh thu thuần | 1.200 |
| Giá vốn | (720) |
| Lợi nhuận gộp | 480 |
| Chi phí bán hàng | (120) |
| Chi phí quản lý | (180) |
| Lợi nhuận hoạt động | 180 |
| Chi phí tài chính | (20) |
| Lợi nhuận trước thuế | 160 |
| Thuế thu nhập theo giả định minh họa | (32) |
| Lợi nhuận sau thuế | 128 |

Kiểm tra:
- Doanh thu thuần = 1.250 − 50 = 1.200.
- Lợi nhuận gộp = 1.200 − 720 = 480.
- Lợi nhuận hoạt động = 480 − 120 − 180 = 180.
- Lợi nhuận trước thuế = 180 − 20 = 160.
- Lợi nhuận sau thuế = 160 − 32 = 128.

Trước khi phát hành cần xác nhận doanh thu và giảm trừ khớp billing/GL, giá vốn khớp inventory/COGS, chi phí khớp journal, kỳ và pháp nhân đúng. Thuế 32 chỉ là giả định số học trong ví dụ, không phải hướng dẫn áp dụng thuế suất.

### 19.1. Ghi chú về kỳ đầu

Nếu không có số liệu kỳ trước trên ERP:
- Hiển thị kỳ hiện tại và ngày bắt đầu vận hành.
- Đánh dấu cột so sánh là chưa có cơ sở hoặc dùng baseline được duyệt.
- Không tự tạo số kỳ trước từ dữ liệu thiếu.
- Nếu có số liệu lịch sử được migrate, ghi rõ nguồn và cách chuẩn hóa.

## 20. Bộ test case cho báo cáo đầu tiên

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| RPT-01 | Report Owner tạo danh mục báo cáo | Có ID, mục đích, owner, scope và lịch |
| RPT-02 | Báo cáo bắt buộc chưa xác nhận nghĩa vụ | Không phát hành như báo cáo pháp định |
| RPT-03 | Chọn sai pháp nhân/kỳ | Validation fail hoặc bị chặn |
| RPT-04 | Snapshot dữ liệu thay đổi sau lần chạy | Tạo run/version mới và giải thích variance |
| RPT-05 | Tài khoản GL chưa mapping | Báo ngoại lệ, không âm thầm bỏ qua |
| RPT-06 | Hai tài khoản cùng mapping vào một chỉ tiêu trái rule | Mapping validation fail |
| RPT-07 | AR open item sai partner nhưng tổng AR cân | Reconciliation fail theo partner |
| RPT-08 | Invoice đến muộn sau cut-off | Có exception và quyết định kỳ ghi nhận |
| RPT-09 | Duplicate transaction trong data mart | Duplicate check phát hiện |
| RPT-10 | Inventory report thiếu lot/location | Data quality fail theo scope |
| RPT-11 | Fixed asset chỉ có NBV nhưng thiếu gross/accumulated | Báo cáo không đạt kiểm soát tài sản |
| RPT-12 | Bank ACK nhưng chưa có statement result | Không trình bày là đã thanh toán |
| RPT-13 | KPI DSO thiếu quy tắc mẫu số | Không phát hành KPI trước khi định nghĩa |
| RPT-14 | Kỳ đầu không có comparative data | Hiển thị N/A/baseline được duyệt |
| RPT-15 | User không có quyền export dữ liệu nhạy cảm | Deny và audit |
| RPT-16 | Report job thành công nhưng thiếu record | Control total phát hiện, không ký |
| RPT-17 | Report formula được thay đổi | Version và regression test bắt buộc |
| RPT-18 | Reviewer phát hiện variance trước phát hành | Hold, sửa, chạy lại và sign-off |
| RPT-19 | Phát hiện sai sau phát hành | Giữ bản cũ, phát hành lại có liên kết |
| RPT-20 | Scheduled report chạy nhưng chưa được duyệt | Không tự gửi bản cuối nếu cần approval |

## 21. Checklist nghiệm thu báo cáo đầu tiên

### Phạm vi và governance
- [ ] Có report inventory và Report ID.
- [ ] Xác định loại báo cáo và mục đích.
- [ ] Xác định pháp nhân, đơn vị, kỳ và người nhận.
- [ ] Có Data Owner, Report Owner, Reviewer, Approver và Publisher.
- [ ] Có report calendar, cut-off và escalation.

### Dữ liệu và công thức
- [ ] Snapshot, source, mapping và transformation version được lưu.
- [ ] Data lineage từ chỉ tiêu đến giao dịch có thể truy vết.
- [ ] KPI có công thức, đơn vị, filter và owner.
- [ ] AR/AP/Inventory/Asset/Bank đối soát theo khóa và số tiền.
- [ ] Subledger và GL khớp control accounts.
- [ ] Trial Balance cân và không double count.
- [ ] Giao dịch đến muộn, pending và Unknown có disposition.
- [ ] Kỳ đầu không có comparative data được trình bày minh bạch.

### Kiểm tra và phê duyệt
- [ ] Functional, reconciliation và access test đạt.
- [ ] Báo cáo bắt buộc có căn cứ nghĩa vụ và biểu mẫu đã xác nhận.
- [ ] Người lập và người duyệt đáp ứng yêu cầu độc lập.
- [ ] Variance có owner và phê duyệt.
- [ ] Không còn blocker trọng yếu chưa xử lý.
- [ ] Sign-off ghi đúng phạm vi và version.

### Phát hành và lưu trữ
- [ ] Đúng file, định dạng, người nhận và kênh.
- [ ] Quyền xem/export được kiểm soát.
- [ ] Có thời điểm phát hành và bằng chứng gửi/nộp.
- [ ] Lưu report, snapshot, log, mapping và reconciliation.
- [ ] Có quy trình phát hành lại/restatement.
- [ ] Có lịch và owner cho kỳ tiếp theo.

**Ghi nhớ:** Báo cáo đầu tiên chỉ đáng tin khi số liệu có nguồn gốc, công thức rõ, kỳ và cut-off đúng, sổ phụ đối chiếu với sổ cái, quyền truy cập được kiểm soát và người có thẩm quyền đã ký. Báo cáo quản trị phục vụ quyết định nội bộ; báo cáo bắt buộc cần được xác định theo nghĩa vụ thực tế của pháp nhân. Sau phát hành, phải giữ phiên bản và bằng chứng để giải thích, điều chỉnh và tái lập số liệu.
