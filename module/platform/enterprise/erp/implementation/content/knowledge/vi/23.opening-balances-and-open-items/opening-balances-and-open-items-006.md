# Sản phẩm dở dang hoặc lệnh sản xuất đang mở khi có trong phạm vi

## 1. Mục tiêu và bối cảnh dữ liệu chuyển kỳ

Khi chuyển sang ERP mới, doanh nghiệp thường phải chuyển số dư tài khoản, tồn kho, công nợ và các giao dịch còn mở tại thời điểm cutover. Với nhà máy sản xuất, một phần quan trọng của dữ liệu chuyển kỳ là **sản phẩm dở dang (Work in Process – WIP)** và **lệnh sản xuất đang mở (open production orders)**. Đây là các đối tượng vừa có trạng thái vật lý tại xưởng, vừa mang chi phí đã phát sinh nhưng chưa được kết chuyển hết sang thành phẩm hoặc đối tượng nhận chi phí.

Nếu chỉ chuyển số dư tài khoản WIP mà không biết lệnh nào đang tạo ra số dư, nhà máy có thể mất khả năng tiếp tục sản xuất, truy xuất lot, đối chiếu vật tư và giải thích giá thành. Ngược lại, nếu vừa nạp lại chi phí WIP vào lệnh sản xuất mới vừa ghi số dư WIP vào sổ cái, hệ thống có thể ghi nhận trùng tài sản và trùng chi phí. Chuyển lệnh đang mở do đó đòi hỏi quyết định rõ về phạm vi, thời điểm chốt, dữ liệu vật lý, chi phí và cách đối soát.

Bài học thuộc chương **Dữ liệu chuyển kỳ** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong bối cảnh này, WIP/open production order phải được phối hợp giữa Production, Warehouse, Quality, Cost Accounting, Finance, Data Migration và Integration.

Sau bài học, người học có thể:

- Phân biệt số dư WIP trên sổ cái, WIP subledger, sản phẩm đang nằm trên dây chuyền và lệnh sản xuất còn mở.
- Quyết định khi nào cần chuyển lệnh sản xuất, khi nào chỉ chuyển số dư WIP hoặc hoàn tất lệnh trên hệ thống cũ.
- Xác định dữ liệu lệnh, công đoạn, vật tư, lot/serial, sản lượng, chất lượng và chi phí phải chốt tại cutover.
- Định giá WIP theo phương pháp costing phù hợp và tách chi phí theo component.
- Thiết kế opening balance và opening production order để tránh ghi nhận trùng.
- Lập kế hoạch freeze, extract, transform, load, reconciliation và tiếp tục sản xuất trên ERP mới.
- Xây dựng SIT/UAT, xử lý ngoại lệ và checklist nghiệm thu dữ liệu chuyển kỳ.

**Phạm vi:** bài tập trung vào WIP và lệnh sản xuất đang mở khi doanh nghiệp quyết định đưa chúng vào phạm vi migration. Không phải mọi dự án đều cần chuyển từng lệnh. Finance/Cost Accounting phải xác nhận phương pháp định giá, cách ghi nhận, tài khoản và chính sách áp dụng; Production/Quality xác nhận trạng thái vật lý; đội ERP xác nhận cơ chế load và settlement của sản phẩm cụ thể.

## 2. Phân biệt WIP, open order và opening balance

Các khái niệm liên quan nhưng không thể thay thế nhau.

| Khái niệm | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| **Open production order** | Lệnh sản xuất đã tạo nhưng chưa hoàn tất/đóng theo quy trình | Lệnh nào tiếp tục thực hiện sau cutover? |
| **Physical WIP** | Sản phẩm/vật tư thực tế đang nằm trong quá trình sản xuất | Vật gì đang ở công đoạn nào, số lượng bao nhiêu? |
| **WIP cost** | Chi phí đã tập hợp cho sản phẩm/lệnh chưa hoàn tất | Đã ghi nhận bao nhiêu material, labor, machine và overhead? |
| **WIP subledger** | Chi tiết WIP theo lệnh, sản phẩm, cost component hoặc đối tượng | Số dư được cấu thành từ những lệnh nào? |
| **WIP GL balance** | Tổng số dư tài khoản WIP trên sổ cái | Tổng WIP có khớp với sổ chi tiết không? |
| **Opening balance** | Số dư đầu kỳ tại hệ thống mới theo cutover | Tài khoản và đối tượng nhận số dư là gì? |
| **Open commitment/reservation** | Nhu cầu hoặc lượng vật tư được giữ cho lệnh | Vật tư nào đã giữ, đã pick, đã issue hoặc thực sự tiêu hao? |

Một lệnh có thể còn mở nhưng không còn WIP có giá trị, ví dụ lệnh đã hoàn tất vật lý nhưng chưa đóng kỹ thuật hoặc đang chờ xác nhận. Một số dư WIP có thể tồn tại mà không cần chuyển nguyên lệnh chi tiết nếu doanh nghiệp chọn phương án hoàn tất sản xuất trên hệ thống cũ và chỉ chuyển giá trị còn lại theo một cơ chế được kiểm soát. Cũng có thể có WIP vật lý nhưng chi phí chưa được ghi đầy đủ do cut-off hoặc interface chưa chạy.

Do đó, không suy ra số lượng WIP từ trạng thái lệnh và không suy ra trạng thái lệnh từ số dư tài khoản. Phải đối chiếu ba góc nhìn: vật lý, vận hành và kế toán.

## 3. Quyết định phạm vi: có chuyển WIP và lệnh đang mở không?

### 3.1. Các phương án cutover

| Phương án | Cách thực hiện | Phù hợp khi | Điểm cần kiểm soát |
|---|---|---|---|
| **A. Hoàn tất trên hệ thống cũ** | Dừng tạo lệnh mới, tiếp tục hoàn thành lệnh hiện hữu trên legacy; chuyển thành phẩm/tồn kho và số dư sau khi đóng | Có thể hoàn tất trong cửa sổ chuyển đổi hoặc thời gian hỗ trợ | Freeze, cut-off, đối soát và không phát sinh giao dịch kép |
| **B. Chuyển open production order và WIP chi tiết** | Tạo lệnh tương ứng trên ERP mới, chuyển trạng thái/công đoạn, số lượng còn lại và chi phí WIP | Cần tiếp tục sản xuất trên ERP mới, cần traceability/costing theo lệnh | Mapping ID, BOM/routing version, issue history, WIP cost và trạng thái |
| **C. Chỉ chuyển WIP balance theo đối tượng tổng hợp** | Chuyển số dư WIP theo tài khoản, site, cost center hoặc nhóm sản phẩm; vận hành lệnh theo cơ chế khác | Không cần tiếp tục điều hành từng lệnh cũ trên ERP mới hoặc có giải pháp thay thế | Mất/giảm khả năng truy vết theo order; phải có phương án xử lý sản lượng còn lại |
| **D. Hủy và tạo lại lệnh** | Đóng/hủy lệnh cũ theo quy trình, tạo lệnh mới với remaining quantity và chi phí/đầu vào đã được xử lý | Chỉ khi quy trình và ERP hỗ trợ rõ, có thể tái lập trạng thái | Tránh lặp issue/consumption, bảo toàn genealogy và cost history |

Không có phương án mặc định cho mọi nhà máy. Quyết định cần dựa trên:
- Số lượng và giá trị lệnh còn mở.
- Thời gian còn lại để hoàn tất.
- Mức độ cần theo dõi công đoạn, lot/serial và truy xuất.
- Mức độ chi tiết của costing và settlement.
- Khả năng ERP mới nhận lệnh đang chạy.
- Khả năng duy trì legacy read-only hoặc chạy song song.
- Phụ thuộc MES/WMS/QMS và thiết bị.
- Cửa sổ cutover, năng lực đội hỗ trợ và rủi ro dừng chuyền.

### 3.2. Tiêu chí chọn lệnh trong scope

Nên lập danh sách lệnh và phân loại:
- Released/in progress, có sản lượng hoặc chi phí thực tế.
- Planned/firmed nhưng chưa bắt đầu.
- Partially confirmed theo công đoạn.
- Đã hoàn thành vật lý nhưng chưa technically complete.
- Chờ QC hoặc đang hold.
- Rework order hoặc subcontract operation.
- Lệnh pilot/test hoặc lệnh đã hủy.
- Lệnh cũ không còn nhu cầu nhưng chưa đóng.

Một lệnh chỉ nên được chuyển khi có mục đích vận hành rõ, dữ liệu đủ và owner xác nhận. Lệnh planned chưa bắt đầu có thể được tái tạo từ nhu cầu thay vì mang nguyên trạng thái legacy, tùy thiết kế MRP. Lệnh đã hoàn tất vật lý cần xem có nên chuyển thành thành phẩm và xử lý phần chờ hạch toán riêng hay không.

### 3.3. Ma trận quyết định minh họa

| Đặc điểm lệnh | Hướng xử lý có thể cân nhắc |
|---|---|
| Còn ít giờ, hoàn tất trước cutover | Hoàn tất ở legacy nếu lịch và đối soát cho phép |
| Còn nhiều công đoạn và cần theo dõi MES/ERP mới | Chuyển open order cùng operation status và WIP |
| Lệnh không cần tiếp tục, chỉ còn số dư cần xử lý | Xem xét settle/close hoặc chuyển WIP tổng hợp theo phê duyệt |
| Lệnh bị QC hold | Chuyển trạng thái hold, lot và bằng chứng; không tự coi là WIP khả dụng |
| Lệnh không còn nhu cầu hoặc đã hủy | Xử lý cancellation/variance trên legacy trước hoặc theo phương án được duyệt |
| Lệnh thiếu BOM/routing/lot hoặc cost detail | Exception; bổ sung và xác minh trước khi load |

## 4. Nguyên tắc cutover và thời điểm chốt

### 4.1. Chốt một mốc dữ liệu thống nhất

Cutover phải quy định rõ:
- Ngày và giờ cut-off theo múi giờ nhà máy.
- Kỳ kế toán và kỳ sản xuất.
- Thời điểm ngừng tạo/release lệnh trên legacy.
- Thời điểm ngừng issue, return, confirmation và receipt.
- Giao dịch nào được phép phát sinh trong freeze window.
- Cách xử lý ca sản xuất đang chạy qua thời điểm cutover.
- Thời điểm snapshot và lần delta cuối.
- Ai phê duyệt mở lại giao dịch trên ERP mới.

Nếu nhà máy có nhiều ca, cut-off nên được thiết kế theo ranh giới ca hoặc một thời điểm có thể kiểm soát. Không để cùng một operation confirmation được ghi vào cả hai hệ thống.

### 4.2. Freeze không đồng nghĩa ngừng mọi hoạt động vật lý

Có thể cần tiếp tục vận hành an toàn trong lúc hệ thống bị freeze. Khi đó cần:
- Biểu mẫu/nhật ký tạm thời được kiểm soát.
- Mã giao dịch tạm duy nhất.
- Người ghi nhận và người kiểm tra.
- Ghi lại vật tư issue/return, sản lượng, scrap và thời gian.
- Cách nhập lại vào ERP mới sau cutover.
- Reconciliation giữa log tạm và transaction ERP.

Không dùng file Excel tự do không có owner/version để ghi nhận giao dịch trong thời gian chuyển đổi. Mọi giao dịch tạm phải được đánh số, lưu bằng chứng và đối soát sau khi hệ thống hoạt động.

### 4.3. Xử lý giao dịch đến muộn

Một số event có thể đến sau snapshot: MES gửi confirmation muộn, WMS gửi receipt trễ, hoặc giờ công được phê duyệt sau ca. Cần xác định:
- Event thuộc thời điểm trước hay sau cut-off.
- Hệ thống nào có thẩm quyền ghi nhận.
- Có được post back vào legacy hay phải tạo adjustment trên ERP mới.
- Cách tránh event vừa được nạp từ delta vừa được nhập thủ công.
- Người duyệt và audit.

Không tự đổi timestamp để đưa giao dịch vào kỳ mong muốn. Nếu cần điều chỉnh cut-off, phải có quyết định Finance/Operations và lưu căn cứ.

## 5. Dữ liệu cần thu thập cho open production order

### 5.1. Thông tin định danh và tổ chức

Tối thiểu:
- Legacy production order ID và ERP target order ID.
- Source system và source site.
- Legal entity, plant/site, warehouse và work center.
- Product/material ID, description và UOM.
- Order type, priority và trạng thái.
- Customer, sales order, project hoặc demand reference nếu có.
- Planned/actual start date, expected finish date.
- Planner, supervisor và owner.

Mã lệnh mới không nhất thiết giống mã cũ. Phải có cross-reference legacy order ID → target order ID để truy xuất chứng từ, MES event, quality record và báo cáo lịch sử.

### 5.2. Số lượng và trạng thái sản xuất

Cần phân biệt:
- Original order quantity.
- Released quantity.
- Quantity started.
- Good quantity completed.
- Quantity transferred to next operation.
- Quantity received as finished/semi-finished goods.
- Scrap quantity.
- Rework quantity.
- Remaining quantity.
- Quantity on hold hoặc chờ QC.

Các số lượng phải cùng UOM hoặc có conversion được xác minh. Không tính remaining quantity bằng phép trừ đơn giản nếu có co-product, by-product, partial yield, rework hoặc split order; cần đối chiếu theo logic của ERP/MES và quy trình thực tế.

### 5.3. BOM, recipe và routing

Chuyển hoặc tham chiếu:
- BOM/recipe ID và version.
- Routing ID và version.
- Operation sequence và operation hiện tại.
- Work center/máy và lịch ca.
- Ngày hiệu lực và engineering change.
- Alternate/substitute material đã được duyệt.
- Yield/scrap factor và quy tắc làm tròn.
- Operation đã hoàn thành, đang chạy và chưa bắt đầu.

Điểm quan trọng là giữ đúng version mà lệnh đã dùng. Nếu BOM hiện tại đã thay đổi sau khi lệnh được tạo, không được tự gán version mới cho lệnh đang chạy mà không có quyết định kỹ thuật và đánh giá costing.

### 5.4. Vật tư và lot/serial

Với từng component:
- Planned quantity.
- Reserved quantity.
- Picked quantity.
- Issued quantity.
- Actual consumed quantity nếu được ghi riêng.
- Returned quantity.
- Scrap/loss quantity.
- Remaining requirement.
- Material ID và UOM.
- Lot/serial, kho/vị trí và trạng thái quality.
- Chứng từ issue/return và timestamp.

Phải phân biệt reserved, picked, issued và consumed. Vật tư đã reservation chưa chắc đã ra khỏi kho; vật tư đã issue chưa chắc đã tiêu hao hết; vật tư còn ở line có thể cần kiểm kê hoặc return. Không nạp cùng một lượng vừa như tồn kho nguyên liệu vừa như chi phí WIP nếu bản chất đã được ghi nhận vào WIP.

### 5.5. Chi phí đã tập hợp

Tùy costing design, cần chi tiết:
- Direct material.
- Direct labor.
- Machine cost.
- Variable overhead.
- Fixed overhead được phân bổ theo policy.
- Subcontracting/service cost.
- Scrap/rework variance.
- Other approved cost component.
- Currency, cost version và valuation date.
- Actual/standard/estimated status.

Cần xác định giá trị nào đã được post, giá trị nào mới là estimate/accrual và giá trị nào chưa đủ điều kiện ghi nhận. Không chuyển reservation hoặc planned cost thành actual WIP chỉ vì chúng xuất hiện trong order estimate.

## 6. Dữ liệu cần thu thập cho WIP balance

### 6.1. Chi tiết vật lý và giá trị

WIP balance cần tối thiểu:
- Snapshot date/time.
- Entity/site/plant.
- Production order hoặc đối tượng tập hợp chi phí.
- Product/semi-finished item.
- Quantity và UOM.
- Operation/current status.
- Lot/serial và quality disposition nếu áp dụng.
- Cost component và currency.
- WIP amount và valuation method.
- Costing version/period.
- Source account/subledger reference.
- Exception/hold flag.
- Owner và approval.

Nếu chỉ chuyển tổng số dư theo cost center, phải ghi rõ vì sao không cần order-level detail và cách đội vận hành tiếp tục theo dõi sản phẩm thực tế.

### 6.2. Phân biệt physical progress và cost completion

Một lệnh có thể hoàn thành 80% về số công đoạn nhưng mới phát sinh 50% chi phí, hoặc ngược lại. Nguyên liệu có thể được nạp ngay từ đầu, còn conversion cost phát sinh đều; máy móc có thể tập trung chi phí ở một operation; sản phẩm chờ QC có thể đã hoàn thành vật lý nhưng chưa được phép nhập kho khả dụng.

Vì vậy, không dùng một tỷ lệ hoàn thành chung để định giá mọi cost component nếu phương pháp costing yêu cầu tách riêng. Cần lưu basis của completion percentage và nguồn xác nhận.

### 6.3. WIP đầu kỳ và WIP phát sinh sau cutover

Tách rõ:
- Chi phí WIP đã phát sinh trước cutover và được chuyển vào ERP mới.
- Chi phí phát sinh sau cutover từ operation/issue/time confirmation mới.
- Điều chỉnh cut-off hoặc late-arriving transaction.
- Chi phí chưa đủ điều kiện vốn hóa hoặc được xử lý theo policy khác.
- Giá trị đã chuyển thành thành phẩm trước cutover.

Nếu không tách, kỳ đầu tiên trên ERP mới có thể ghi nhận lại chi phí cũ hoặc bỏ sót chi phí mới.

## 7. Định giá WIP trước khi chuyển

### 7.1. Chọn phương pháp theo loại hình sản xuất

| Phương pháp | Cách tập hợp/đánh giá | Dữ liệu cần |
|---|---|---|
| Job/order costing | Chi phí theo từng lệnh | Actual issue, labor, machine, overhead, settlement |
| Process costing | Chi phí theo quy trình/kỳ và equivalent units | Output, WIP quantity, completion theo cost component |
| Standard costing | Dùng cost chuẩn và phân tích variance | Standard cost version, actual quantity, variance |
| Actual costing | Dùng chi phí thực tế theo quy tắc | Actual cost, valuation, allocation và cut-off |
| Hybrid | Kết hợp standard trong vận hành và actual/periodic adjustment | Rule chuyển đổi giữa các lớp cost |

ERP mới có thể dùng phương pháp costing khác legacy. Khi đó cần thống nhất cách định giá opening WIP, cách mang variance và cách tính chi phí sau cutover. Không đơn giản sao chép số tổng nếu cấu trúc cost component và cách phân bổ khác nhau.

### 7.2. Job/order costing

Với lệnh rời rạc, giá trị WIP thường được xác định từ chi phí hợp lệ đã tập hợp cho lệnh, trừ phần đã chuyển sang thành phẩm hoặc đối tượng nhận chi phí, cộng/trừ các điều chỉnh được duyệt. Phải kiểm tra:
- Vật tư đã issue và được ghi nhận vào lệnh.
- Vật tư return đã được ghi giảm đúng.
- Labor/machine confirmation đã được duyệt.
- Overhead rate/driver đúng phiên bản.
- Scrap/rework được phân loại đúng.
- Chi phí gia công ngoài và invoice liên quan.
- Settlement hoặc transfer đã chạy đến cut-off.

Không lấy planned order cost làm WIP thực tế nếu chưa phát sinh và đủ điều kiện ghi nhận.

### 7.3. Process costing và equivalent units

Trong sản xuất liên tục, WIP có thể được định giá bằng equivalent units. Mức hoàn thành được tính riêng theo nguyên liệu và conversion cost nếu thời điểm đưa vật tư vào quy trình khác nhau.

Ví dụ:
- 700 đơn vị đã hoàn thành.
- 300 đơn vị còn WIP.
- Nguyên liệu được đưa vào từ đầu quy trình.
- WIP hoàn thành 70% về conversion.

Equivalent units:
- Material = 700 + 300 = 1.000.
- Conversion = 700 + 300 × 70% = 910.

Nếu chi phí material là 120 triệu và conversion là 50 triệu:
- Material cost per equivalent unit = 120 triệu / 1.000 = 120.000 đồng.
- Conversion cost per equivalent unit = 50 triệu / 910 ≈ 54.945,05 đồng.
- WIP material = 300 × 120.000 = 36 triệu.
- WIP conversion = 210 × 54.945,05 ≈ 11,538 triệu.
- WIP ending ≈ **47,538 triệu đồng**.

Ví dụ giả định không có WIP đầu kỳ, scrap, by-product hoặc variance; sử dụng phương pháp weighted-average đơn giản. Nếu có WIP đầu kỳ, FIFO, phế phẩm, vật tư đưa vào giữa quy trình hoặc nhiều component, phép tính phải điều chỉnh theo chính sách costing.

### 7.4. Kiểm tra tính hợp lệ của WIP

- WIP có quantity vật lý hoặc căn cứ trạng thái sản xuất.
- Chi phí thuộc kỳ và đối tượng đúng.
- Không bao gồm planned/reserved cost chưa phát sinh.
- Không bao gồm chi phí đã chuyển sang thành phẩm.
- Không ghi nhận trùng vật tư còn trong kho.
- Overhead và conversion basis có thể giải thích.
- Lệnh không bị cancel/close mà vẫn còn WIP chưa xử lý.
- WIP âm hoặc giá trị bất thường có exception và owner.

Finance/Cost Accounting phải xác nhận treatment cho chi phí bất thường, hao hụt, rework, idle capacity, QC hold và các khoản không đủ điều kiện vốn hóa theo policy/chuẩn mực áp dụng.

## 8. Ví dụ tổng hợp: chuyển lệnh process order đang dở dang

### 8.1. Dữ kiện tại cutover

Một lệnh process order sản xuất 1.000 đơn vị:
- 700 đơn vị đã hoàn thành và được chuyển sang thành phẩm.
- 300 đơn vị còn WIP cuối kỳ.
- Nguyên liệu chính được nạp toàn bộ ở đầu quy trình.
- WIP cuối kỳ hoàn thành 70% về conversion cost.
- Material cost đã tập hợp: 120.000.000 đồng.
- Conversion cost đã tập hợp: 50.000.000 đồng.
- Không có WIP đầu kỳ, scrap, rework, by-product hoặc variance.
- Phương pháp minh họa: weighted-average.

### 8.2. Tính phân bổ

Equivalent units:
- Material: 700 + 300 = 1.000.
- Conversion: 700 + 300 × 70% = 910.

Unit cost:
- Material: 120.000.000 / 1.000 = 120.000 đồng.
- Conversion: 50.000.000 / 910 ≈ 54.945,05 đồng.

| Thành phần | 700 đơn vị hoàn thành | 300 đơn vị WIP | Tổng |
|---|---:|---:|---:|
| Material | 84.000.000 | 36.000.000 | 120.000.000 |
| Conversion | 38.461.538 | 11.538.462 | 50.000.000 |
| **Tổng** | **122.461.538** | **47.538.462** | **170.000.000** |

Đối chiếu: 122.461.538 + 47.538.462 = 170.000.000 đồng, bằng tổng chi phí đã tập hợp. Giá trị thành phẩm và WIP là hai phần khác nhau của cùng chi phí, không được chuyển cả 170 triệu vào WIP rồi cộng thêm thành phẩm 122,462 triệu.

### 8.3. Nạp vào ERP mới

Nếu doanh nghiệp chuyển lệnh còn mở cho 300 đơn vị:
- Tạo target order và lưu legacy order ID.
- Ghi nhận 700 đơn vị đã hoàn thành/đã chuyển.
- Ghi nhận 300 đơn vị còn dở dang và operation status.
- Chuyển đúng lot/quality status và vật tư liên quan.
- Mang WIP opening cost 47,538 triệu theo component.
- Thành phẩm 122,462 triệu được chuyển vào finished goods inventory.
- Reconcile tổng inventory/WIP với GL và subledger.

Không đưa lại toàn bộ material 120 triệu và conversion 50 triệu như chi phí mới phát sinh sau cutover. Chỉ các hoạt động thực tế sau cutover mới tạo thêm chi phí kỳ mới.

### 8.4. Minh họa số dư mở đầu

Giả sử trong thiết kế migration, thành phẩm và WIP được nạp theo giá trị đã duyệt và có tài khoản clearing chuyển đổi:

| Tài khoản minh họa | Nợ | Có |
|---|---:|---:|
| Finished goods inventory | 122.461.538 | |
| WIP inventory/control | 47.538.462 | |
| Migration clearing | | 170.000.000 |
| **Tổng** | **170.000.000** | **170.000.000** |

Đây chỉ là minh họa cơ chế cân bằng migration. Tài khoản thực tế, thời điểm ghi nhận, cách tạo subledger và bút toán đối ứng phải theo chart of accounts, migration design và Finance approval. Nếu ERP tự tạo bút toán từ order/WIP subledger, không được post thêm một journal độc lập cho cùng giá trị.

## 9. Chuyển open production order: mapping và trạng thái

### 9.1. Mapping order ID

Cần cross-reference:
- Legacy order ID.
- Target order ID.
- Source system/site.
- Order type.
- Product/site.
- Original/released/remaining quantity.
- Legacy status và target status.
- Cutover batch ID.
- Load status và reconciliation result.

Không tái sử dụng ID cũ nếu ERP mới có quy tắc numbering khác. Mọi interface hoặc report tham chiếu lệnh cũ phải có cách tra target ID.

### 9.2. Mapping trạng thái

Tên trạng thái không giống nhau giữa các ERP. Cần lập bảng mapping và định nghĩa điều kiện:
- Planned/firmed.
- Released.
- In progress.
- Partially confirmed.
- On hold/quality hold.
- Technically completed.
- Closed/settled.
- Cancelled.

Không map mọi trạng thái legacy “Open” thành “Released” trên ERP mới. Lệnh có thể đang hold, thiếu vật tư hoặc chưa được phê duyệt release. Phải giữ đúng điều kiện cho phép thực hiện.

### 9.3. Operation progress

Nếu cần theo dõi từng công đoạn:
- Operation đã hoàn thành và accepted quantity.
- Operation đang chạy và quantity dở dang.
- Operation kế tiếp.
- Labor/machine time đã ghi.
- QC inspection/hold/release.
- Scrap/rework.
- Work center và ca.
- MES event reference.

Nếu ERP mới không hỗ trợ nhập lịch sử operation ở mức chi tiết, có thể lưu snapshot lịch sử và mở lệnh tại operation tiếp theo theo phương án được phê duyệt. Phải bảo toàn evidence và cost history để truy vết.

## 10. Xử lý vật tư đã issue, reservation và tồn tại xưởng

### 10.1. Bốn trạng thái cần phân biệt

| Trạng thái | Ý nghĩa | Xử lý chuyển kỳ |
|---|---|---|
| Reserved | Được giữ cho lệnh, chưa nhất thiết rời kho | Chuyển reservation hoặc tính lại theo ERP mới |
| Picked | Đã lấy khỏi vị trí nhưng có thể chưa issue | Kiểm kê/đối soát vị trí và chứng từ |
| Issued to order | Đã ghi xuất khỏi kho vào lệnh/WIP | Chuyển cost/consumption history, không issue lại |
| Consumed | Đã thực sự tiêu hao vào sản xuất | Giữ lịch sử tiêu hao và lot genealogy |

Vật tư đang nằm ở line có thể ở trạng thái issued nhưng chưa tiêu hao. Cần kiểm kê thực tế và xác định chính sách sở hữu/valuation. Nếu vật tư chưa tiêu hao được trả kho, phải tạo return hoặc opening line-side inventory theo thiết kế; không tự ghi là consumed.

### 10.2. Reconcile component

Với mỗi component, so sánh:
- Planned quantity.
- Issued quantity.
- Returned quantity.
- Actual consumed quantity.
- Quantity physically at line.
- Scrap/loss.
- Remaining requirement.
- Warehouse balance và lot balance.

Cân bằng vật tư cần phù hợp với cách ghi nhận của legacy. Ví dụ nếu ERP legacy ghi issue toàn bộ BOM vào WIP ngay khi release, nhưng thực tế một phần vẫn nằm trong kho line, phải xác định cách biểu diễn ở ERP mới để không tính vừa inventory vừa WIP cho cùng lượng.

### 10.3. Backflush và event trễ

Nếu legacy dùng backflush theo confirmation, cần xác định confirmation nào đã được post trước cutover và event nào còn pending. Không để MES gửi lại confirmation cũ khiến ERP mới backflush lần nữa. Dùng event ID, source timestamp, order mapping và idempotency/reconciliation.

## 11. Xử lý lot/serial, QC, scrap và rework

### 11.1. Lot/serial genealogy

Chuyển thông tin:
- Component lot/serial đã issue hoặc tiêu hao.
- Lot/serial thành phẩm/bán thành phẩm đã tạo.
- Quan hệ component-to-output.
- Ngày sản xuất và hạn dùng nếu có.
- Site, operation và equipment khi cần.
- Nguồn record và transaction reference.

Nếu không chuyển được toàn bộ genealogy vào ERP mới, phải giữ kho lưu trữ tra cứu được và mapping target ID để truy ngược lịch sử. Không tạo genealogy giả bằng cách gán một lot chung cho các vật tư không xác định.

### 11.2. Quality status

Phân biệt:
- Accepted/released.
- Inspection pending.
- Quality hold.
- Rejected.
- Rework pending.
- Scrap/disposal.

Một sản phẩm đã hoàn thành công đoạn cuối nhưng đang chờ QC không nhất thiết được xem là finished goods available. Chuyển đúng trạng thái hold và inspection reference. Không bỏ qua hold chỉ vì ERP mới chưa có cùng mã trạng thái; cần mapping tương đương hoặc exception được phê duyệt.

### 11.3. Scrap và rework

- Chuyển scrap quantity, reason code và cost treatment đã ghi nhận.
- Chuyển rework order/reference và liên kết với order gốc.
- Không đưa scrap trở lại good output.
- Không tính chi phí rework hai lần.
- Xác định lệnh rework đang mở có được chuyển riêng hay được gắn vào order gốc.
- Reconcile số lượng và giá trị với Quality/Cost Accounting.

## 12. Quy trình cutover cho WIP và open order

### 12.1. Trước freeze

1. Chốt scope lệnh và phương án A/B/C/D.
2. Làm sạch master item, BOM, routing, work center, UOM và cost component.
3. Mapping plant/site/warehouse/work center.
4. Chốt order status mapping và target numbering.
5. Xác định WIP valuation method và cost version.
6. Chốt cut-off, freeze window và xử lý ca sản xuất.
7. Chuẩn bị template, validation, exception register và reconciliation report.
8. Diễn tập mock migration và production continuation.

### 12.2. Tại freeze và snapshot

1. Dừng tạo/release hoặc thay đổi lệnh theo lịch.
2. Chốt issue/return/backflush và operation confirmation.
3. Đồng bộ MES/WMS/QMS và xử lý queue.
4. Kiểm kê line-side material, WIP quantity, semi-finished và finished goods.
5. Chốt lot/serial, QC hold, scrap/rework.
6. Chạy costing/settlement theo cut-off đã phê duyệt.
7. Trích order, operation, material, quantity và cost snapshot.
8. Lưu batch ID, timestamp, source extract và control totals.

Nếu còn giao dịch đến muộn, lập delta batch hoặc adjustment theo quy trình. Không sửa snapshot gốc để che chênh lệch.

### 12.3. Load vào ERP mới

Thứ tự phụ thuộc hệ thống nhưng thường:
1. Organization/site/warehouse và reference data.
2. Item, BOM/recipe, routing, work center và cost setup.
3. Lot/serial và quality master/status.
4. Opening inventory/line-side inventory theo thiết kế.
5. Open production order và operation progress.
6. WIP cost component/opening cost.
7. Các reference MES/WMS và integration crosswalk.
8. GL opening balance và subledger theo cơ chế đã thiết kế.

Nếu ERP tự tạo WIP subledger và GL từ lệnh, cần tránh nạp thêm tổng WIP qua journal độc lập. Nếu phải nạp GL riêng, phải có đối soát để tổng subledger sau load khớp số dư tài khoản.

### 12.4. Sau load và trước khi mở chuyền

- Reconcile order count/status/remaining quantity.
- Reconcile WIP by order/cost component với GL.
- Reconcile inventory/line-side material và lot.
- Kiểm tra BOM/routing version và operation tiếp theo.
- Test issue/return/confirmation/receipt trên lệnh migrated.
- Xác nhận MES/WMS gửi event đúng target order ID.
- Kiểm tra user role, approval và quyền close/settle.
- Production, Finance, Warehouse và Quality ký go/no-go.
- Mở giao dịch theo thứ tự và giám sát các lệnh đầu tiên.

## 13. Reconciliation: từ vật lý đến subledger và GL

### 13.1. Ba lớp đối soát

**Đối soát vật lý**
- Số lượng đang ở từng công đoạn.
- Vật tư trong kho và tại line.
- Good output, scrap, rework, QC hold.
- Lot/serial và vị trí.

**Đối soát vận hành**
- Lệnh và trạng thái.
- Operation confirmations.
- Remaining quantity.
- Reservation/issue/return/backflush.
- MES/WMS/QMS event và queue.

**Đối soát tài chính**
- WIP theo order và cost component.
- Finished goods và semi-finished inventory.
- Variance/settlement.
- Tài khoản GL và migration clearing.
- Costing period và opening trial balance.

### 13.2. Công thức kiểm soát tổng quát

Theo phạm vi và phương pháp đo, có thể dùng các phép kiểm tra:
- Opening WIP subledger total = opening WIP GL balance.
- Opening finished goods subledger = finished goods GL balance.
- Tổng chi phí đã tập hợp trước cutover = phần đã chuyển thành phẩm + WIP còn lại + phần được xử lý/điều chỉnh theo policy.
- Remaining order quantity = quantity theo lệnh trừ output/scrap/rework theo quy tắc nghiệp vụ.
- Component balance = opening/receipt/issue/return/consumption theo cách ghi nhận của hệ thống.
- Số event nguồn đã xử lý = số event target đã ghi nhận + exception có giải thích.

Các công thức phải dùng cùng đơn vị, phạm vi, thời điểm và quy ước. Không cộng lẫn reservation với consumption hoặc finished quantity với WIP quantity nếu chúng biểu diễn các trạng thái khác nhau.

### 13.3. Ngưỡng chấp nhận và sai lệch

Không đặt tolerance tùy tiện. Từng nhóm cần có:
- Sai lệch bằng 0 cho khóa định danh, transaction duplicate và unauthorized load.
- Tolerance được Finance phê duyệt cho rounding/currency/valuation nếu có.
- Ngưỡng lấy mẫu và cách xử lý sai lệch.
- Exception owner, due date và bằng chứng.
- Quyết định go/no-go cho critical/high issue.

Một chênh lệch nhỏ về giá trị có thể là rounding, nhưng chênh lệch số lượng lot hoặc sai trạng thái QC có thể gây rủi ro vận hành lớn. Phân loại theo bản chất thay vì chỉ theo giá trị tiền.

## 14. Ngăn ghi nhận trùng và sai lệch cut-off

Các tình huống double count thường gặp:
- Vật tư đã issue ở legacy nhưng lại issue lần nữa ở ERP mới.
- Chi phí WIP đã có trong opening GL nhưng được cộng lại từ opening production order.
- Thành phẩm đã nhập kho ở legacy nhưng lệnh vẫn được chuyển như chưa hoàn thành.
- MES confirmation đã được nạp từ snapshot rồi event cũ lại được gửi lại.
- Return vật tư được ghi trên legacy sau snapshot nhưng không có delta.
- WIP value đã settle sang finished goods nhưng vẫn còn trong WIP subledger.

Biện pháp:
1. Mỗi lệnh, event và batch có ID/cross-reference.
2. Chốt source snapshot và cut-off.
3. Ghi transaction watermark/event sequence.
4. Dùng idempotency key và status lookup trước retry.
5. Tách opening cost khỏi actual cost phát sinh sau cutover.
6. Đối soát order-level và GL-level.
7. Có quy trình reverse/compensation, không xóa audit.
8. Cấm chạy đồng thời hai hệ thống ghi cùng một giao dịch nếu chưa có cơ chế phân vùng rõ.

## 15. Phân quyền và trách nhiệm phê duyệt

| Vai trò | Trách nhiệm trong chuyển WIP/open order |
|---|---|
| Production Planner/Supervisor | Xác nhận lệnh, số lượng, công đoạn và nhu cầu tiếp tục |
| Warehouse | Xác nhận vật tư, lot, line-side stock, issue/return |
| Quality | Xác nhận hold/release, scrap, rework và genealogy |
| Cost Accountant/Controller | Định giá WIP, cost component, variance và settlement |
| Finance Controller | Phê duyệt số dư, tài khoản và reconciliation với GL |
| Data Migration Lead | Extract, mapping, load, batch control và evidence |
| ERP/MES/WMS Integration Owner | Cross-reference, event, retry và reconciliation |
| Security/ERP Admin | Role, service account, SoD và quyền migration |
| Cutover Manager | Điều phối freeze, go/no-go, issue và quyết định escalation |

Cần tách người chuẩn bị dữ liệu, người phê duyệt giá trị và người thực hiện load khi mức rủi ro yêu cầu. Quyền migration production nên có thời hạn, audit và thu hồi sau cutover. Không dùng tài khoản dùng chung không truy được actor.

## 16. Xử lý ngoại lệ và lệnh không đủ điều kiện chuyển

### 16.1. Các ngoại lệ thường gặp

- Lệnh thiếu BOM/routing version.
- Item hoặc UOM không tồn tại ở ERP mới.
- Lot/serial không rõ hoặc sai trạng thái.
- WIP cost không khớp subledger/GL.
- Lệnh âm quantity hoặc WIP âm.
- Lệnh đã complete nhưng chưa close.
- Lệnh có event MES/WMS pending.
- Lệnh hold QC hoặc rework không có owner.
- Lệnh dùng work center đã retire.
- Order ID trùng hoặc không có cross-reference.
- Chi phí estimate lẫn với actual.
- Số lượng vật tư issue không khớp kiểm kê line-side.

### 16.2. Exception register

Mỗi exception cần:
- Exception ID và source order.
- Loại lỗi, domain và mức độ ảnh hưởng.
- Quantity/cost/lot bị ảnh hưởng.
- Source evidence và snapshot timestamp.
- Owner và nhóm xử lý.
- Workaround được phê duyệt.
- Target status và kế hoạch xử lý.
- Due date/SLA.
- Kết quả kiểm tra lại và approver đóng.

### 16.3. Quyết định hold, exclude hoặc manual conversion

- **Hold:** chưa load cho đến khi dữ liệu bắt buộc được xác minh.
- **Exclude:** không chuyển vì đã hoàn tất/hủy/không còn giá trị, có bằng chứng và phê duyệt.
- **Manual conversion:** xử lý riêng bằng quy trình được kiểm soát, có maker-checker và reconciliation.
- **Balance-only:** chỉ chuyển giá trị tổng hợp khi có phương án vận hành thay thế và được owner/Finance chấp thuận.

Không đưa một lệnh lỗi vào ERP với trạng thái active chỉ để đạt mục tiêu số lượng load. Một lệnh bị hold đúng và có owner tốt hơn một lệnh sai có thể tạo giao dịch.

## 17. Kiểm thử SIT/UAT và diễn tập cutover

### 17.1. SIT theo luồng

- Legacy order extract → mapping → ERP order.
- BOM/routing version → operation sequence.
- Material issue/return → opening stock/WIP.
- MES confirmation → target order ID.
- QC hold/release → inventory availability.
- Costing/settlement → WIP/finished goods/GL.
- Event retry/late arrival → idempotency.
- Opening balances → trial balance/subledger reconciliation.

### 17.2. Bộ test case tham khảo

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| WIP-01 | Lệnh đang chạy, đủ master và cost | Tạo target order, giữ remaining quantity và WIP |
| WIP-02 | Lệnh planned chưa release | Không tự release khi load |
| WIP-03 | Lệnh đã complete vật lý nhưng chưa close | Xử lý theo phương án được duyệt, không tạo thêm WIP |
| WIP-04 | Lệnh QC hold | Giữ hold và inspection reference |
| WIP-05 | Lệnh rework đang mở | Giữ liên kết order gốc và cost treatment |
| WIP-06 | BOM version legacy đã hết hiệu lực hiện tại | Giữ version lịch sử của order hoặc mapping được duyệt |
| WIP-07 | UOM khác nhau giữa source và target | Conversion phải được xác minh trước load |
| WIP-08 | Vật tư đã issue trước cutover | Không issue lại trong ERP mới |
| WIP-09 | Vật tư reserved nhưng chưa issue | Chuyển reservation hoặc tính lại theo rule |
| WIP-10 | MES event cũ gửi lại sau load | Không ghi nhận sản lượng/consumption trùng |
| WIP-11 | WIP cost component không khớp GL | Reconciliation fail và tạo exception |
| WIP-12 | WIP opening cost đã được load qua subledger | Không post thêm journal cùng giá trị |
| WIP-13 | Lệnh có lot/serial genealogy | Truy xuất đúng source lot và target order |
| WIP-14 | Lệnh có scrap/rework | Số lượng và cost variance không bị mất/trùng |
| WIP-15 | Lệnh có quantity âm hoặc thiếu output | Chặn hoặc đưa manual review |
| WIP-16 | Load lại cùng batch | Idempotent, không tạo order/WIP trùng |
| WIP-17 | User không có quyền migration/approve | Deny và audit |
| WIP-18 | Giao dịch phát sinh đúng trong freeze window | Được xử lý theo cut-off/delta rule |
| WIP-19 | Lệnh đã bị cancel trên legacy | Không chuyển thành active target order |
| WIP-20 | Target order đã tạo nhưng MES chưa map ID | Hold execution cho đến khi interface mapping đạt |

### 17.3. UAT và diễn tập

Người dùng phải xác nhận:
- Lệnh mở có thể tiếp tục đúng operation.
- Vật tư và lot thực tế được sử dụng đúng.
- QC hold/release và rework đúng.
- WIP cost và thành phẩm hợp lý.
- MES/WMS không ghi trùng.
- Lệnh có thể close/settle trong kỳ đầu.
- Báo cáo order status, WIP aging và production cost đối chiếu được.

Diễn tập cutover cần đo thời gian extract/load/reconcile, số lượng exception, thời gian mở lại chuyền và khả năng khôi phục khi một batch lỗi. Chỉ đạt kỹ thuật load không đủ để nghiệm thu vận hành.

## 18. Đóng kỳ đầu tiên sau cutover

Kỳ đầu tiên trên ERP mới cần kiểm soát chặt:
1. Xác nhận opening WIP theo order và cost component.
2. Đối chiếu opening WIP với GL.
3. Kiểm tra mọi issue/return/confirmation sau cutover có timestamp và actor.
4. Kiểm tra không có event legacy bị post lại.
5. Đối chiếu finished goods receipt và WIP movement.
6. Chạy costing/overhead/settlement theo phiên bản được duyệt.
7. Rà lệnh không hoạt động, WIP aging và WIP âm.
8. Đối chiếu scrap/rework và QC hold.
9. So sánh actual cost kỳ đầu với opening cost và kế hoạch.
10. Lưu reconciliation, approval và exception disposition.

Không đóng lệnh chỉ để giảm backlog nếu còn vật tư, sản lượng hoặc chi phí chưa được đối soát. Lệnh không hoạt động cần owner và quyết định tiếp tục, hold, cancel hay close.

## 19. Báo cáo và chỉ số theo dõi sau migration

| Báo cáo/KPI | Nội dung cần theo dõi |
|---|---|
| Open order inventory | Số lệnh mở theo site, trạng thái, tuổi lệnh và owner |
| WIP aging | Giá trị và tuổi WIP theo lệnh/công đoạn |
| WIP-to-GL reconciliation | Chênh lệch subledger và GL |
| Remaining quantity | Số lượng còn lại và ngày dự kiến hoàn thành |
| Material reconciliation | Issue, return, consumption, line-side balance |
| Cost component variance | Material, labor, machine, overhead và variance |
| Migration exception backlog | Số lượng, severity, tuổi và due date |
| Interface event status | Pending, retry, duplicate, dead-letter và late event |
| QC/rework/scrap status | Hold, release, rework và scrap theo order |
| First-period settlement | Lệnh settle thành công, variance và WIP còn treo |

Theo dõi riêng lệnh có WIP giá trị lớn, lệnh lâu không có hoạt động, lệnh có chi phí nhưng không có quantity, và lệnh có quantity nhưng không có cost. Không chỉ dùng tổng WIP để kết luận chất lượng migration.

## 20. Tình huống thực hành: quyết định chuyển lệnh đang mở

### 20.1. Dữ kiện

Một nhà máy có ba lệnh tại cutover:

| Lệnh | Sản phẩm | Trạng thái | Quantity | Ghi chú |
|---|---|---|---:|---|
| MO-101 | P-100 | In progress | 1.000; đã hoàn thành 700 | Còn 300 WIP, cần tiếp tục ở ERP mới |
| MO-102 | P-200 | QC hold | 200 | Đã hoàn thành công đoạn, chờ kiểm nghiệm |
| MO-103 | P-300 | Planned, chưa release | 500 | Chưa issue vật tư, chưa phát sinh cost |

Với MO-101:
- Material cost đã tập hợp: 120 triệu đồng.
- Conversion cost đã tập hợp: 50 triệu đồng.
- Material được đưa vào đầu quy trình.
- 300 WIP hoàn thành 70% conversion.
- Không có WIP đầu kỳ, scrap, rework hoặc variance.

### 20.2. Yêu cầu

1. Đề xuất phương án xử lý cho từng lệnh.
2. Tính WIP opening của MO-101 theo equivalent units.
3. Nêu dữ liệu cần chuyển cho MO-101 để tiếp tục operation.
4. Xác định cách xử lý MO-102 và MO-103.
5. Nêu các đối soát để không ghi nhận trùng chi phí hoặc sản lượng.
6. Đề xuất điều kiện go/no-go trước khi mở chuyền.

### 20.3. Gợi ý tự đối chiếu

**MO-101:** nếu tiếp tục trên ERP mới, chuyển open order với 700 completed/300 remaining, operation progress, BOM/routing version, material/lot status và WIP cost. Equivalent units material = 700 + 300 = 1.000; conversion = 700 + 300 × 70% = 910. Material unit cost = 120 triệu/1.000 = 120.000 đồng; conversion unit cost = 50 triệu/910 ≈ 54.945,05 đồng. WIP = 300 × 120.000 + 210 × 54.945,05 ≈ **47,538 triệu đồng**. Phần 700 hoàn thành có giá trị khoảng 122,462 triệu đồng nếu chuyển thành phẩm theo cùng giả định.

**MO-102:** giữ trạng thái QC hold và inspection reference; quyết định có chuyển order/hold detail hay xử lý theo phương án hoàn tất và tồn kho kiểm soát. Không đưa vào stock khả dụng khi chưa được release.

**MO-103:** vì chưa release, chưa issue và chưa có cost, có thể tái tạo từ nhu cầu/MRP hoặc chuyển planned order theo quyết định planner. Không ghi WIP opening bằng 0 như một chi phí đã phát sinh; cần tránh tạo hai đề xuất cho cùng nhu cầu.

**Đối soát:** order ID/crosswalk; quantity và operation; lot/serial/QC; material issue/return/line-side; WIP by cost component với GL; finished goods với inventory; MES event watermark; batch total và duplicate check. Chỉ mở execution khi role, routing, material, interface và reconciliation đạt.

## 21. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chuyển mọi lệnh có trạng thái Open | Lệnh đã hủy/hoàn tất hoặc không còn nhu cầu trở thành active | Lọc scope theo trạng thái, quantity, cost và owner |
| Chỉ chuyển tổng WIP GL | Mất liên kết lệnh, công đoạn và cost detail | Chọn rõ order-level hoặc balance-only và có phương án truy vết |
| Chuyển WIP cost nhưng không chuyển order state | Không thể tiếp tục/settle đúng lệnh | Mapping status, operation và remaining quantity |
| Chuyển order rồi issue lại vật tư cũ | Tồn kho và WIP bị ghi giảm/tăng sai | Phân biệt reserved/picked/issued/consumed |
| Nạp opening WIP hai lần | Tài sản và chi phí bị ghi trùng | Thiết kế một đường ghi nhận, reconcile subledger–GL |
| Dùng BOM/routing hiện tại cho lệnh cũ | Sai định mức và lịch sử kỹ thuật | Giữ version lệnh đã dùng hoặc migration decision có duyệt |
| Coi QC hold là thành phẩm khả dụng | Xuất dùng/bán sản phẩm chưa release | Chuyển đúng quality disposition |
| Không chuyển lot/serial | Mất traceability và khả năng recall | Crosswalk genealogy hoặc kho lịch sử tra cứu |
| Dùng một completion % cho mọi cost | Định giá WIP sai | Tách material/conversion theo phương pháp costing |
| Retry event MES sau timeout không tra trạng thái | Ghi trùng confirmation và backflush | Idempotency key, status lookup và reconciliation |
| Bỏ qua giao dịch đến muộn | Sai cut-off hoặc mất chi phí/sản lượng | Delta/adjustment có owner và timestamp |
| Đóng lệnh cũ mà không xử lý cost/stock | Mất số dư hoặc variance không giải thích | Settlement, return và reconciliation trước close |

## 22. Checklist nghiệm thu WIP và open production order

- [ ] Quyết định scope và phương án A/B/C/D được Production, Finance và Cutover Manager phê duyệt.
- [ ] Cut-off timestamp, freeze window và quy trình late-arriving event được xác định.
- [ ] Danh sách open order có owner, trạng thái, quantity và disposition.
- [ ] Legacy order ID được cross-reference với target order ID.
- [ ] Item, site, warehouse, work center và UOM đã mapping.
- [ ] BOM/recipe và routing version đúng với lệnh đang chạy.
- [ ] Operation progress, good output, scrap, rework và remaining quantity được xác nhận.
- [ ] Reserved, picked, issued, consumed và returned material được phân biệt.
- [ ] Lot/serial genealogy và quality status được chuyển hoặc có kho tra cứu lịch sử.
- [ ] WIP valuation method, cost component và cost version được Finance phê duyệt.
- [ ] WIP opening cost không gồm planned/reserved cost chưa phát sinh.
- [ ] Thành phẩm đã hoàn thành được tách khỏi WIP còn lại.
- [ ] Opening WIP subledger khớp WIP GL balance.
- [ ] Finished goods, line-side inventory và warehouse balance đối soát được.
- [ ] Không có double issue, double backflush, duplicate event hoặc duplicate journal.
- [ ] MES/WMS/QMS dùng đúng target order ID và event watermark.
- [ ] Lệnh hold/cancel/complete/planned được xử lý theo đúng trạng thái.
- [ ] Exception có severity, owner, due date, workaround và approval.
- [ ] SIT/UAT có partial, QC hold, rework, late event, retry và negative permission case.
- [ ] Quyền migration/approval được phân tách và thu hồi sau cutover.
- [ ] Production, Warehouse, Quality, Cost Accounting và Finance ký nghiệm thu.
- [ ] Kỳ đầu tiên có WIP-to-GL reconciliation và báo cáo aging/variance.

**Ghi nhớ:** WIP là giá trị chi phí còn nằm trong quá trình sản xuất; open production order là đối tượng vận hành để tiếp tục thực hiện công việc. Khi chuyển kỳ, phải quyết định có cần mang cả lệnh và WIP chi tiết sang ERP mới hay chỉ xử lý số dư theo phương án khác. Dù chọn cách nào, dữ liệu vật lý, trạng thái vận hành, chi phí và sổ cái phải cùng một mốc cut-off, có cross-reference, owner và reconciliation. Chuyển đúng giúp nhà máy tiếp tục sản xuất mà không mất traceability, không ghi nhận trùng và vẫn giải thích được số dư đầu kỳ.
