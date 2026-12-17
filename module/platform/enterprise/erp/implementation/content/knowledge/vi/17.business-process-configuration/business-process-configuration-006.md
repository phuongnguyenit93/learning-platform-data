# Luồng sản xuất, định mức và ghi nhận sản phẩm dở dang khi áp dụng

## 1. Mục tiêu và bối cảnh cấu hình nghiệp vụ sản xuất

ERP sản xuất phải kết nối kế hoạch nhu cầu với nguyên vật liệu, năng lực máy móc, nhân công, chất lượng, kho và kế toán. Một lệnh sản xuất chỉ có ý nghĩa khi doanh nghiệp biết cần làm gì, dùng phiên bản định mức nào, tiêu hao bao nhiêu, công đoạn đang ở đâu, sản phẩm hoàn thành được nhập kho thế nào và chi phí còn nằm trong sản phẩm dở dang (Work in Process – WIP) bao nhiêu tại thời điểm chốt kỳ.

**Luồng sản xuất** mô tả các bước từ lập kế hoạch, tạo lệnh, cấp phát nguyên liệu, thực hiện công đoạn, ghi nhận sản lượng và phế phẩm đến nhập kho thành phẩm. **Định mức sản xuất** xác định vật tư, công đoạn, thời gian, nguồn lực và tỷ lệ hao hụt dự kiến để tạo ra một sản phẩm hoặc một mẻ. **Sản phẩm dở dang (WIP)** là sản phẩm đã bắt đầu quá trình sản xuất nhưng chưa hoàn tất theo tiêu chí hoàn thành đã xác định; chi phí liên quan được tập hợp và đánh giá theo chính sách kế toán, phương pháp tính giá thành và dữ liệu thực tế.

Bài học thuộc chương **Cấu hình nghiệp vụ** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, cấu hình sản xuất phải liên kết với MRP, BOM/recipe, routing, kho, lot/serial, chất lượng, bảo trì, MES, giá thành, GL, phân quyền và quy trình đóng kỳ.

Sau bài học, người học có thể:

- Phân biệt sản xuất rời rạc (discrete), sản xuất theo quy trình/mẻ (process/batch) và các mô hình lai.
- Thiết kế luồng production order, routing, work center, BOM/recipe, cấp phát và ghi nhận sản lượng.
- Quản lý phiên bản định mức, ngày hiệu lực, đơn vị tính, yield, scrap và thay thế vật tư.
- Phân biệt tiêu hao thực tế, backflush, hoàn trả vật tư, phế phẩm và sản phẩm làm lại.
- Xác định thời điểm, dữ liệu và phương pháp đánh giá WIP theo công đoạn hoặc mức độ hoàn thành.
- Đối chiếu chi phí nguyên liệu, nhân công, overhead, thành phẩm và WIP; phân tích sai lệch định mức.
- Chuyển quy trình thành cấu hình ERP, mapping, quyền, test case SIT/UAT và checklist đóng kỳ.

**Phạm vi:** ví dụ số trong bài là giả định phục vụ học tập. Phương pháp định giá WIP, vốn hóa chi phí sản xuất, xử lý phế phẩm, chi phí bất thường và bút toán cụ thể phải được kế toán/finance owner xác nhận theo chính sách doanh nghiệp và chuẩn mực áp dụng. Mỗi ERP có thể dùng tên trạng thái, phương pháp costing và cơ chế settlement khác nhau.

## 2. Các mô hình sản xuất và hệ quả đối với ERP

### 2.1. Sản xuất rời rạc (discrete manufacturing)

Sản phẩm được tạo từ các bộ phận, cụm lắp ráp và thao tác có thể nhận diện. Ví dụ: máy móc, thiết bị điện, đồ nội thất, linh kiện. ERP thường quản lý:
- BOM nhiều cấp, số lượng linh kiện cho một đơn vị thành phẩm.
- Routing gồm các công đoạn và thứ tự thực hiện.
- Work center/máy, nhân công, thời gian setup và run time.
- Production order hoặc shop order theo sản phẩm/số lượng.
- Cấp phát vật tư, xác nhận công đoạn, sản lượng tốt, phế phẩm và nhập thành phẩm.
- Theo dõi serial/lot và genealogy khi cần truy xuất.

Mỗi lệnh thường có thể truy ra thành phẩm, linh kiện, công đoạn và chi phí đã ghi nhận.

### 2.2. Sản xuất theo quy trình hoặc mẻ (process/batch manufacturing)

Nguyên liệu được phối trộn, phản ứng, xử lý hoặc chuyển hóa theo công thức/recipe. Ví dụ: thực phẩm, hóa chất, dược phẩm, đồ uống. ERP/MES có thể cần:
- Formula/recipe, phiên bản và khoảng quy mô mẻ.
- Tỷ lệ thành phần, potency/concentration, đơn vị đo và quy tắc quy đổi.
- Batch size, yield, by-product/co-product và giới hạn chất lượng.
- Lot nguyên liệu, ngày hết hạn, điều kiện bảo quản và truy xuất.
- Ghi nhận lượng nạp, lượng tiêu hao, lượng thu hồi và kết quả kiểm nghiệm.
- Kiểm soát thay thế nguyên liệu, sai số cân đong và xử lý mẻ không đạt.

Trong mô hình này, sản lượng thực tế có thể thay đổi theo yield, độ ẩm, nồng độ, hao hụt hoặc chất lượng đầu vào. Không nên áp một BOM cố định của sản xuất rời rạc mà không có quy tắc công thức và hiệu chỉnh phù hợp.

### 2.3. Sản xuất lặp lại và mô hình lai

**Repetitive manufacturing** phù hợp với dòng sản phẩm ổn định, sản lượng lớn, có thể ghi nhận theo line/rate và kỳ. **Engineer-to-order/project manufacturing** cần gắn vật tư, giờ công và chi phí với đơn hàng/dự án riêng. Một nhà máy có thể kết hợp nhiều mô hình: lắp ráp rời rạc, sơn theo mẻ, gia công thuê ngoài và kiểm tra chất lượng cuối.

| Mô hình | Đối tượng điều hành | Dữ liệu định mức trọng yếu | Cách ghi nhận điển hình |
|---|---|---|---|
| Discrete | Production order | BOM, routing, work center | Issue/return, operation confirmation, completion |
| Process/batch | Process order/batch | Formula/recipe, yield, batch parameters | Batch consumption, process confirmation, co/by-product |
| Repetitive | Production line/period | Rate, line capacity, standard usage | Backflush hoặc reporting theo kỳ |
| Engineer-to-order | Project/order | Project BOM, routing, estimate | Actual cost theo project/order và settlement |
| Subcontract | Purchase/subcontract order gắn lệnh | Vật tư gửi gia công, dịch vụ, định mức hao hụt | Issue to subcontractor, receipt, reconcile material |

Chọn mô hình theo cách nhà máy thực sự lập kế hoạch, sản xuất và kiểm soát. Nếu một sản phẩm có nhiều công đoạn nhưng doanh nghiệp không ghi nhận theo từng operation, có thể chỉ cần lệnh tổng; nếu cần theo dõi WIP, năng lực và bottleneck theo công đoạn, routing/confirmation chi tiết hơn có giá trị.

## 3. Luồng đầu-cuối từ kế hoạch đến thành phẩm

Một luồng tham khảo:

~~~text
Demand / Forecast / Sales Order
              |
              v
      MPS / MRP / Capacity
              |
              v
   Planned Production Order
              |
      BOM + Routing + Version
              |
              v
     Release Production Order
              |
     Reservation / Material Pick
              |
              v
       Material Issue to WIP
              |
              v
  Operation 10 -> 20 -> 30 -> QC
       |             |
       |             +--> Scrap / Rework / Hold
       v
 Labor / Machine / Yield Confirmation
              |
              v
     Partial / Final Completion
              |
              v
      Finished Goods Receipt
              |
              v
       Costing / Settlement
              |
              v
       Inventory / GL / Reports
~~~

Luồng thực tế có thể cho phép cấp phát đồng thời, ghi nhận từng operation, nhập kho bán thành phẩm hoặc đưa QC vào giữa các công đoạn. Mỗi bước cần có:
- Trigger: điều kiện bắt đầu hoặc chuyển trạng thái.
- Owner: vai trò thực hiện và phê duyệt.
- Input: lệnh, vật tư, lot, công đoạn, thiết bị, thông số.
- Output: số lượng, trạng thái, thời gian, chi phí và chứng từ.
- Control: kiểm tra quyền, tồn kho, định mức, chất lượng và audit.
- Exception: thiếu vật tư, máy hỏng, sai yield, phế phẩm, rework, dừng lệnh.

### 3.1. Trạng thái production order

Tên trạng thái phụ thuộc sản phẩm, nhưng có thể mô hình hóa:

| Trạng thái | Ý nghĩa | Điều kiện/chốt kiểm soát |
|---|---|---|
| Planned | Nhu cầu sản xuất dự kiến | Chưa cho phép tiêu hao thực tế |
| Firmed/Created | Đã chuyển thành lệnh có kế hoạch | BOM, routing, ngày và số lượng được xác định |
| Released | Được phép thực hiện | Vật tư/năng lực/phiên bản và quyền đã kiểm tra |
| Partially confirmed | Đã ghi nhận một phần sản lượng/công đoạn | WIP và tiêu hao được cập nhật |
| On hold | Tạm dừng | Có lý do, owner và điều kiện mở lại |
| Technically completed | Không còn hoạt động sản xuất dự kiến | Cần rà vật tư, giờ công, phế phẩm và sản lượng |
| Closed/Settled | Đã quyết toán/đóng theo quy trình | Sai lệch, WIP và bút toán đã xử lý |

Không phải hệ thống nào cũng có tất cả trạng thái hoặc dùng cùng tên. Cần ánh xạ trạng thái ERP, MES, WMS và quy trình chất lượng; tránh để lệnh đã đóng nhưng còn giao dịch vật tư hoặc giờ công chưa ghi nhận.

### 3.2. Điểm kiểm soát tại các bước

- **Trước release:** đúng sản phẩm, site, BOM/recipe, routing, version, ngày hiệu lực, lot policy và năng lực.
- **Trước issue:** đúng lệnh, kho/vị trí, lot/serial, trạng thái chất lượng, đơn vị tính và số lượng.
- **Trong sản xuất:** xác nhận công đoạn, người/máy, thời gian, yield, scrap, rework và thông số cần thiết.
- **Trước receipt:** số lượng tốt, QC disposition, lot/serial thành phẩm, nhãn và vị trí nhập.
- **Trước close:** hoàn tất vật tư, giờ công, overhead, phế phẩm, sản lượng và xử lý sai lệch.
- **Cuối kỳ:** WIP còn mở phải có căn cứ, giá trị và owner; không để lệnh treo không rõ trạng thái.

## 4. BOM/định mức nguyên vật liệu

### 4.1. Cấu trúc BOM

Bill of Materials (BOM) mô tả thành phần và số lượng vật tư cần thiết để tạo một lượng sản phẩm xác định. Một BOM nhiều cấp có thể gồm:
- Thành phẩm.
- Cụm bán thành phẩm.
- Linh kiện/nguyên liệu.
- Vật tư phụ, bao bì và vật liệu tiêu hao.
- By-product hoặc co-product nếu quy trình có phát sinh.
- Vật tư thay thế và điều kiện thay thế.

Ví dụ, một bộ sản phẩm gồm 1 thân máy, 2 cụm bánh, 4 bu-lông và 1 bộ bao bì. Cụm bánh có thể có BOM riêng. Khi lập lệnh cho 100 bộ, ERP có thể bung nhu cầu nhiều cấp theo BOM version và tồn kho khả dụng.

### 4.2. BOM quantity và yield

Định mức lý thuyết phải được phân biệt với lượng đầu vào cần cấp để đạt sản lượng tốt. Nếu cần 100 sản phẩm tốt và yield dự kiến 98%, lượng cần bắt đầu có thể là:

\[
Q_{\text{start}}=\frac{Q_{\text{good target}}}{\text{Yield}}
=\frac{100}{0{,}98}\approx102{,}041
\]

Trong thực tế phải áp dụng quy tắc làm tròn, kích thước lô, đơn vị mua và chính sách hao hụt. Không tự động tăng BOM theo yield nếu BOM đã chứa hao hụt; nếu cộng cả hai sẽ tính trùng.

Các khái niệm cần tách:
- **Net quantity:** lượng vật tư lý thuyết gắn với sản phẩm tốt.
- **Scrap/yield factor:** hao hụt dự kiến theo công đoạn hoặc sản phẩm.
- **Fixed quantity:** lượng cố định mỗi lệnh, ví dụ chất tẩy/rửa máy không tỷ lệ tuyến tính theo sản lượng.
- **Variable quantity:** thay đổi theo số lượng sản xuất.
- **Phantom/subassembly:** cách bung hoặc quản lý cụm theo cấu hình sản phẩm.
- **Substitute component:** vật tư thay thế với điều kiện tương thích và phê duyệt.

### 4.3. Đơn vị tính và quy đổi

BOM phải xác định đơn vị tính gốc và cách quy đổi:
- Mua theo thùng, tồn kho theo kg, tiêu hao theo gram.
- Dung dịch mua theo lít nhưng công thức theo kg, cần tỷ trọng và nhiệt độ nếu liên quan.
- Vật tư cuộn theo mét nhưng cấp phát theo chiều dài/cắt khổ.
- Nguyên liệu có potency hoặc nồng độ thay đổi theo lot.

Quy đổi sai có thể gây chênh lệch tồn kho, chi phí và yield. Master data cần lưu conversion factor có owner, ngày hiệu lực và quy tắc xử lý khi đặc tính lô khác nhau.

### 4.4. Phiên bản và hiệu lực BOM

BOM cần quản lý:
- Mã sản phẩm/site.
- Version/revision và trạng thái phê duyệt.
- Ngày hiệu lực từ/đến.
- Lot size hoặc khoảng quy mô áp dụng.
- Thay đổi thành phần, số lượng, vật tư thay thế.
- Người phê duyệt, lý do và change ID.
- Liên kết ECN/engineering change nếu áp dụng.

Lệnh sản xuất phải lưu lại BOM version đã dùng. Không thay BOM hiện tại rồi làm cho lệnh cũ tự động đổi định mức nếu chưa có quyết định chuyển đổi và kiểm soát vật tư đã cấp.

## 5. Routing, work center và năng lực

### 5.1. Routing là gì?

Routing xác định thứ tự công đoạn và nguồn lực cần thiết để sản xuất. Một routing có thể gồm:
- Operation number và mô tả.
- Work center/máy/dây chuyền.
- Setup time và run time.
- Labor time và machine time.
- Số lượng chuyển tiếp/overlap giữa công đoạn.
- Queue, wait và move time nếu cần lập lịch chi tiết.
- Kỹ năng, dụng cụ, khuôn hoặc điều kiện vận hành.
- Kiểm tra chất lượng và tiêu chí hoàn thành.

Ví dụ lắp ráp: cắt → gia công → lắp → kiểm tra → đóng gói. Mỗi operation có thể có định mức thời gian và work center khác nhau.

### 5.2. Work center và capacity

Work center mô tả nơi hoặc nhóm nguồn lực thực hiện công việc. Thuộc tính có thể gồm:
- Lịch làm việc, ca và ngày nghỉ.
- Công suất theo máy/người/line.
- Hiệu suất, utilization hoặc tỷ lệ downtime kế hoạch.
- Chi phí giờ máy/giờ công.
- Setup group và giới hạn kỹ thuật.
- Owner, location và maintenance status.

Không nên coi capacity bằng số giờ lịch. Cần tính giờ khả dụng theo ca, bảo trì, nghỉ, setup và các ràng buộc. MRP/capacity planning có thể chỉ lập lịch sơ bộ; finite scheduling cần dữ liệu và chức năng sâu hơn.

### 5.3. Định mức thời gian và chi phí

Routing có thể cung cấp standard time:
- Setup time mỗi lệnh hoặc mỗi lần setup.
- Run time trên mỗi đơn vị.
- Labor hours theo số người/nhóm.
- Machine hours theo tốc độ hoặc chu kỳ.
- Thời gian kiểm tra, chờ và chuyển công đoạn.

Cần phân biệt thời gian tiêu chuẩn, thời gian thực tế và thời gian được chấp nhận cho costing. Nếu công đoạn chạy máy tự động, giờ máy và giờ lao động có thể không tỷ lệ một-một. Dùng sai driver overhead sẽ làm sai giá thành.

### 5.4. Phiên bản routing và thay đổi kỹ thuật

Khi đổi máy, thứ tự công đoạn, tốc độ, công cụ hoặc tiêu chuẩn chất lượng:
- Xác định sản phẩm/site và ngày hiệu lực.
- Đánh giá ảnh hưởng đến năng lực, lead time, chi phí và WIP.
- Cập nhật routing revision có phê duyệt.
- Kiểm tra lệnh đang chạy sẽ tiếp tục routing cũ hay chuyển sang mới.
- Test schedule, operation confirmation và costing.
- Lưu lịch sử để truy vết sản phẩm đã sản xuất theo quy trình nào.

## 6. Tạo lệnh sản xuất và lập kế hoạch vật tư

### 6.1. Nguồn tạo nhu cầu

Nhu cầu sản xuất có thể đến từ:
- Forecast hoặc kế hoạch bán hàng.
- Sales order/customer order.
- Replenishment theo mức tồn kho.
- Kế hoạch sản xuất chính (MPS).
- MRP đề xuất sau khi xét tồn, đơn mua, lead time và BOM.
- Project/order riêng.

MRP tạo planned order hoặc đề xuất mua tùy chính sách. Planned order không đồng nghĩa lệnh đã được phép sản xuất; cần firm/release theo thẩm quyền.

### 6.2. Dữ liệu đầu vào khi tạo lệnh

| Trường | Ý nghĩa |
|---|---|
| Production order ID | Mã lệnh duy nhất |
| Item/product and site | Sản phẩm, nhà máy/địa điểm |
| Quantity and UOM | Số lượng và đơn vị |
| Start/finish dates | Ngày bắt đầu/kết thúc kế hoạch |
| BOM/recipe version | Định mức vật tư áp dụng |
| Routing version | Công đoạn và nguồn lực |
| Order type | MTS, MTO, rework, pilot, subcontract... |
| Lot/serial policy | Quy tắc truy xuất |
| Costing method/version | Phương pháp và phiên bản giá thành |
| Reservation/warehouse | Nguồn vật tư và kho |
| Project/customer reference | Liên kết nhu cầu nếu có |

### 6.3. Kiểm tra trước khi release

- BOM/recipe và routing đã được phê duyệt, còn hiệu lực.
- Đủ vật tư hoặc có kế hoạch thiếu hụt được duyệt.
- Lot vật tư đáp ứng trạng thái chất lượng và hạn sử dụng.
- Work center đủ năng lực, lịch ca và máy sẵn sàng.
- Số lượng, UOM và yield hợp lệ.
- Chi phí/định mức có giá hoặc phương pháp định giá.
- Lệnh không trùng với nhu cầu đã được firm ở lệnh khác.
- Người dùng có quyền release đúng site và loại lệnh.

### 6.4. Reservation và picking

Reservation xác định nhu cầu vật tư được giữ cho lệnh; picking là thao tác lấy vật tư khỏi vị trí/kho theo quy trình. Không phải sản phẩm nào cũng tách reservation, pick và issue. Dù gộp hay tách, cần phân biệt:
- Số lượng kế hoạch.
- Số lượng đã giữ.
- Số lượng đã pick.
- Số lượng đã issue vào WIP.
- Số lượng thực tế tiêu hao.
- Số lượng trả lại kho.

Tồn khả dụng phải xét cả trạng thái quality hold, quarantine, blocked, expired và lot policy. Không được coi vật tư có số dư là đủ điều kiện sản xuất nếu đang bị hold.

## 7. Cấp phát, tiêu hao, hoàn trả và backflush

### 7.1. Issue material to production

Khi cấp vật tư cho lệnh, hệ thống ghi nhận:
- Production order và operation nếu theo dõi.
- Item, lot/serial, kho/vị trí.
- Số lượng và đơn vị tính.
- Thời điểm, người thực hiện và chứng từ.
- Giá trị xuất theo phương pháp định giá tồn kho.
- Lý do vượt định mức hoặc vật tư thay thế nếu có.

Cấp phát làm giảm tồn kho nguyên liệu và tăng chi phí tập hợp vào WIP hoặc đối tượng sản xuất theo cấu hình kế toán.

### 7.2. Backflush

**Backflush** tự động ghi nhận tiêu hao theo BOM/định mức khi xác nhận sản lượng hoặc hoàn thành công đoạn. Ưu điểm:
- Giảm thao tác ghi issue thủ công.
- Phù hợp dây chuyền ổn định, vật tư tiêu hao đều và dễ đo.
- Giảm độ trễ cập nhật khi dữ liệu sản xuất tin cậy.

Rủi ro:
- Hao hụt thực tế khác định mức.
- Vật tư thay thế/lot thực dùng không khớp.
- Sản lượng xác nhận sai tạo tiêu hao sai.
- Event MES đến trùng hoặc đến muộn.
- Vật tư bị hold/expired nhưng backflush không kiểm tra trạng thái.

Backflush chỉ phù hợp khi BOM, yield, routing và sản lượng được quản trị tốt. Vật tư giá trị cao, kiểm soát lot nghiêm ngặt hoặc tiêu hao biến động lớn thường cần ghi issue/scan thực tế hoặc cơ chế xác nhận bổ sung.

### 7.3. Hoàn trả vật tư (return)

Vật tư cấp thừa nhưng chưa tiêu hao có thể trả kho theo chứng từ return:
- Tham chiếu issue/lệnh ban đầu.
- Xác định lot/serial và tình trạng chất lượng.
- Ghi số lượng, UOM, kho/vị trí nhận.
- Kiểm tra vật tư có bị hư hỏng/ô nhiễm không.
- Đảo hoặc giảm chi phí WIP theo quy tắc định giá.
- Không xóa lịch sử issue.

Không dùng return để ghi giảm vật tư đã thực sự tiêu hao. Nếu tiêu hao thực tế thấp hơn định mức, ghi nhận consumption/scrap variance theo quy trình.

### 7.4. Vật tư thay thế và vượt định mức

Vật tư thay thế cần có:
- Danh sách tương đương hoặc quy tắc thay thế.
- Điều kiện kỹ thuật/chất lượng.
- Giới hạn số lượng và tỷ lệ.
- Người duyệt theo mức độ rủi ro.
- Mapping giá, UOM và lot traceability.
- Kiểm thử MRP, issue, costing và báo cáo.

Vượt định mức có thể do sai BOM, hao hụt, rework, chất lượng đầu vào, lỗi thao tác hoặc thay đổi thiết kế. Không tự động sửa BOM chuẩn chỉ để làm cho actual consumption khớp; cần xác định nguyên nhân và phê duyệt revision nếu định mức thực sự phải đổi.

## 8. Ghi nhận công đoạn, nhân công và máy

### 8.1. Operation confirmation

Xác nhận công đoạn ghi lại:
- Production order/operation.
- Số lượng bắt đầu, hoàn thành, chuyển tiếp.
- Số lượng tốt, scrap và rework.
- Giờ setup, labor, machine.
- Người/nhóm thực hiện, máy/work center.
- Thời gian bắt đầu/kết thúc.
- Thông số quy trình và kết quả kiểm tra cần lưu.
- Lot/serial liên quan.

Xác nhận có thể từng công đoạn, theo ca, theo mẻ hoặc tổng lệnh. Độ chi tiết phải tương xứng với nhu cầu kiểm soát, truy xuất và costing.

### 8.2. Labor và machine time

Có thể ghi nhận theo:
- Clock-in/clock-out hoặc timesheet.
- MES tự gửi thời gian máy.
- Số lượng hoàn thành nhân với standard time.
- Xác nhận thủ công bởi tổ trưởng.
- Phân bổ thời gian chung theo quy tắc đã duyệt.

Nếu dùng standard time thay actual time, báo cáo phải phân biệt rõ và có cơ chế phân tích variance. Không ghi cùng một giờ công từ cả timesheet và MES nếu không có kiểm soát chống trùng.

### 8.3. Dừng máy và thời gian không tạo giá trị

Phân loại downtime:
- Bảo trì kế hoạch.
- Hỏng hóc.
- Chờ vật tư.
- Chờ QC.
- Chờ lệnh/đổi mã.
- Thiếu nhân công.
- Setup/changeover.
- Sự cố chất lượng.

Downtime có thể ảnh hưởng capacity, efficiency, overhead absorption và lead time. Cần định nghĩa mã nguyên nhân, owner, cách ghi nhận và việc có đưa vào giá thành hay báo cáo riêng theo chính sách.

## 9. Phế phẩm, rework, yield và sản phẩm phụ

### 9.1. Phân biệt scrap và rework

- **Scrap:** sản phẩm/vật tư bị loại bỏ, không thể hoặc không được phép tiếp tục dùng theo quy trình.
- **Rework:** sản phẩm chưa đạt nhưng có thể xử lý lại theo hướng dẫn được duyệt.
- **By-product:** sản phẩm phụ phát sinh cùng quá trình chính.
- **Co-product:** nhiều sản phẩm chính cùng phát sinh từ một quá trình.
- **Yield loss:** chênh lệch giữa lượng đầu vào và lượng sản phẩm tốt/thu hồi theo quy trình.

Scrap và rework không nên ghi chung một mã nếu cần phân tích nguyên nhân và chi phí. Rework có thể cần lệnh riêng hoặc operation bổ sung; phải giữ liên kết với lệnh gốc và lot/serial.

### 9.2. Kiểm soát phế phẩm

Khi ghi scrap:
- Xác định sản phẩm/công đoạn/lệnh/lot.
- Số lượng và đơn vị.
- Lý do, lỗi chất lượng và người xác nhận.
- Có thể thu hồi hay phải hủy.
- Giá trị vật tư/chi phí liên quan.
- Quy trình phê duyệt hủy, bán phế liệu hoặc tái chế.
- Ảnh hưởng đến yield, cost variance và báo cáo chất lượng.

Không để người vận hành tự ghi giảm số lượng thành phẩm tốt để che giấu phế phẩm. Cần đối chiếu quantity started, good output, scrap, rework, by-product và WIP.

### 9.3. Yield và reconciliation vật lý

Một cân bằng sản lượng đơn giản:

\[
\text{Input} = \text{Good output}+\text{Scrap}+\text{By-product}+\text{WIP change}+\text{Process loss}
\]

Cách áp dụng phụ thuộc quy trình và đơn vị đo; trong sản xuất hóa chất/thực phẩm có thể cần cân bằng khối lượng, độ ẩm hoặc potency. Không dùng phương trình đơn giản này thay thế cân bằng vật chất kỹ thuật nếu có chuyển đổi hóa học hoặc nhiều dòng phụ.

## 10. Sản phẩm dở dang (WIP) và thời điểm ghi nhận

### 10.1. WIP là gì?

WIP là sản phẩm đã đưa vào quá trình sản xuất nhưng chưa đạt điều kiện hoàn thành để chuyển thành thành phẩm. WIP có thể gồm:
- Nguyên vật liệu đã issue cho lệnh nhưng chưa chuyển hóa hết.
- Bán thành phẩm đang ở giữa các công đoạn.
- Chi phí nhân công và máy đã phát sinh.
- Overhead sản xuất được phân bổ.
- Sản phẩm đang chờ QC hoặc xử lý rework, tùy trạng thái và khả năng thu hồi.

WIP không đồng nghĩa toàn bộ vật tư đã pick hoặc reservation. Vật tư chỉ được giữ cho lệnh nhưng chưa issue có thể vẫn là tồn kho nguyên liệu theo cách ghi nhận của hệ thống/chính sách. Cần phân biệt **reserved**, **picked**, **issued/consumed** và **physically in process**.

### 10.2. Thời điểm ghi nhận WIP

WIP phát sinh khi chi phí sản xuất được ghi nhận cho lệnh/quá trình trước khi sản phẩm hoàn thành. Ví dụ:
- Nguyên liệu được issue vào lệnh.
- Nhân công ghi giờ cho công đoạn.
- Máy ghi nhận thời gian vận hành.
- Overhead được áp dụng theo driver.
- Sản phẩm hoàn thành một phần nhưng chưa đủ điều kiện nhập kho thành phẩm.

Tại ngày chốt kỳ, cần xác định lệnh nào đang mở, vật tư/giờ công nào đã ghi, số lượng đã hoàn thành, số lượng dở dang và mức độ hoàn thành theo từng yếu tố chi phí.

### 10.3. Không phải mọi WIP đều có cùng mức độ hoàn thành

Một sản phẩm có thể:
- Đã đưa toàn bộ nguyên liệu chính vào đầu quy trình nhưng chưa qua gia công.
- Đã hoàn thành 3/5 công đoạn.
- Đã lắp xong nhưng đang chờ kiểm tra cuối.
- Đã hoàn tất vật lý nhưng chưa có xác nhận/receipt.
- Bị hold chất lượng hoặc đang rework.

Do đó, tỷ lệ hoàn thành chung 50% có thể không phù hợp nếu nguyên liệu được nạp ở đầu quy trình còn conversion cost phát sinh đều theo thời gian. Cần đánh giá riêng mức độ hoàn thành theo **material, labor, machine và overhead** khi phương pháp tính giá thành yêu cầu.

### 10.4. Trạng thái WIP và quality hold

Sản phẩm đang chờ QC có thể vẫn là WIP hoặc có thể đã hoàn thành về mặt sản xuất nhưng chưa được phép nhập kho khả dụng. Phải phân biệt:
- Production complete.
- Quality inspection pending.
- Quality accepted/released.
- Quality hold/rejected.
- Rework pending.
- Scrap/disposal.

Không ghi thành phẩm khả dụng cho bán hàng khi QC chưa release nếu policy yêu cầu hold. WIP valuation và inventory availability là hai câu hỏi khác nhau.

## 11. Phương pháp tính giá thành WIP

Phương pháp cụ thể phụ thuộc loại hình sản xuất, hệ thống costing và chính sách kế toán.

### 11.1. Job/order costing

Chi phí được tập hợp theo production order/job:
- Vật tư thực tế issue.
- Giờ công và máy xác nhận.
- Overhead áp dụng theo rate/driver.
- Chi phí gia công ngoài.
- Điều chỉnh scrap/rework và các khoản khác theo policy.

WIP cuối kỳ là chi phí đã tập hợp cho lệnh chưa hoàn tất/settle hết. Khi hoàn thành, chi phí được chuyển sang thành phẩm hoặc đối tượng nhận theo quy tắc.

### 11.2. Process costing và equivalent units

Trong sản xuất liên tục, sản phẩm dở dang được quy đổi thành **đơn vị tương đương (equivalent units)** để phân bổ chi phí. Nguyên liệu có thể được đưa vào đầu quy trình, còn conversion cost (nhân công và overhead) phát sinh đều theo mức hoàn thành.

Ví dụ, 300 đơn vị WIP hoàn thành 70% về conversion tương đương 210 equivalent units conversion. Nếu nguyên liệu được nạp toàn bộ từ đầu, 300 WIP có thể tương đương 300 đơn vị vật liệu.

Phương pháp weighted-average và FIFO có cách tính khác nhau:
- **Weighted-average:** gộp chi phí WIP đầu kỳ với chi phí phát sinh kỳ này, chia cho equivalent units theo phương pháp.
- **FIFO:** tách công việc cần hoàn thành cho WIP đầu kỳ, phần bắt đầu và hoàn thành trong kỳ, cùng WIP cuối kỳ.

Không trộn chi phí kỳ trước/kỳ này khi chọn phương pháp. ERP cần được cấu hình đúng phương pháp và kỳ, có dữ liệu completion percentage theo cost component.

### 11.3. Standard costing và actual costing

- **Standard costing:** dùng định mức/giá chuẩn để ghi nhận hoặc đánh giá, sau đó phân tích variance.
- **Actual costing:** sử dụng chi phí thực tế phát sinh để tính giá thành theo quy tắc.
- **Hybrid:** có thể dùng standard trong vận hành và actual/periodic revaluation để phân tích hoặc điều chỉnh theo chính sách.

Không mặc định standard cost bằng actual cost. Chênh lệch vật tư, nhân công, năng suất, overhead và yield cần được phân tích và settlement theo quy tắc.

### 11.4. Thành phần chi phí sản xuất

Thông thường cần xem xét:
- Direct materials.
- Direct labor.
- Variable production overhead.
- Fixed production overhead được phân bổ có hệ thống theo công suất bình thường/chính sách.
- Chi phí gia công ngoài trực tiếp nếu thuộc cấu thành giá thành.
- Các khoản điều chỉnh hợp lệ khác theo chính sách.

Các chi phí bán hàng, quản lý chung không liên quan trực tiếp đến đưa hàng về trạng thái/địa điểm hiện tại thường không được tự động đưa vào WIP chỉ vì phát sinh trong kỳ. Hao hụt bất thường và chi phí bất thường phải được xem xét riêng theo chuẩn mực/chính sách áp dụng. Finance owner cần xác nhận ranh giới vốn hóa.

## 12. Ví dụ định lượng: WIP theo equivalent units

### 12.1. Dữ kiện giả định

Một lệnh process manufacturing có:
- 1.000 đơn vị bắt đầu sản xuất trong kỳ.
- 700 đơn vị hoàn thành và chuyển sang thành phẩm.
- 300 đơn vị còn dở dang cuối kỳ.
- Nguyên liệu chính được đưa vào ngay từ đầu quy trình.
- WIP cuối kỳ hoàn thành 70% về conversion cost.
- Chi phí nguyên liệu đã đưa vào quy trình: **120 triệu đồng**.
- Chi phí conversion (nhân công + overhead sản xuất): **50 triệu đồng**.
- Không có WIP đầu kỳ, scrap, by-product hoặc variance trong ví dụ.
- Dùng phương pháp weighted-average đơn giản để minh họa.

### 12.2. Tính equivalent units

**Material:** nguyên liệu được nạp đầu quy trình nên toàn bộ 1.000 đơn vị (700 hoàn thành + 300 WIP) được tính 100%:
- Equivalent units material = 700 + 300 = **1.000**.

**Conversion:** 700 đơn vị hoàn thành 100%; 300 WIP hoàn thành 70%:
- Equivalent units conversion = 700 + 300 × 70% = 700 + 210 = **910**.

### 12.3. Tính chi phí trên đơn vị tương đương

- Cost per equivalent unit material = 120.000.000 / 1.000 = **120.000 đồng**.
- Cost per equivalent unit conversion = 50.000.000 / 910 ≈ **54.945,05 đồng**.

Chi phí tổng hợp cho một đơn vị hoàn thành trong ví dụ:
- 120.000 + 54.945,05 ≈ **174.945,05 đồng**.

### 12.4. Phân bổ cho thành phẩm và WIP cuối kỳ

| Thành phần | Thành phẩm 700 đơn vị | WIP cuối kỳ 300 đơn vị | Tổng |
|---|---:|---:|---:|
| Material | 700 × 120.000 = 84.000.000 | 300 × 120.000 = 36.000.000 | 120.000.000 |
| Conversion | 700 × 54.945,05 ≈ 38.461.538 | 210 × 54.945,05 ≈ 11.538.462 | 50.000.000 |
| **Tổng chi phí** | **122.461.538** | **47.538.462** | **170.000.000** |

Đối chiếu:
- Thành phẩm: khoảng **122,462 triệu đồng**.
- WIP cuối kỳ: khoảng **47,538 triệu đồng**.
- Tổng: 122,462 + 47,538 = **170 triệu đồng**, bằng tổng chi phí đã tập hợp.

Kết quả phụ thuộc giả định nguyên liệu vào đầu quy trình và conversion phát sinh đều. Nếu nguyên liệu được nạp theo từng công đoạn hoặc QC loại bỏ sản phẩm, equivalent units phải tính lại theo từng component và phương pháp được phê duyệt.

### 12.5. Bút toán minh họa

Nếu hệ thống dùng tài khoản WIP để tập hợp:
- Nợ WIP / Có tồn kho nguyên vật liệu: 120 triệu.
- Nợ WIP / Có lương phải trả hoặc tài khoản chi phí nhân công chờ phân bổ: 30 triệu.
- Nợ WIP / Có overhead sản xuất phân bổ: 20 triệu.
- Khi chuyển thành phẩm: Nợ thành phẩm 122,462 triệu / Có WIP 122,462 triệu.

WIP còn lại trên tài khoản là khoảng **47,538 triệu đồng**. Tên tài khoản và thời điểm ghi nhận phụ thuộc chart of accounts, costing configuration và chính sách doanh nghiệp. Ví dụ không thay thế hướng dẫn hạch toán pháp định.

## 13. Phân tích sai lệch định mức và quyết toán lệnh

### 13.1. Actual so với standard

Một lệnh sản xuất có thể phát sinh chênh lệch:
- **Material price variance:** giá mua/giá xuất khác giá chuẩn.
- **Material usage variance:** lượng tiêu hao khác BOM chuẩn.
- **Substitution/mix variance:** dùng vật tư thay thế hoặc cơ cấu khác.
- **Labor rate variance:** đơn giá nhân công khác chuẩn.
- **Labor efficiency variance:** giờ công thực tế khác định mức.
- **Machine efficiency/usage variance:** thời gian máy khác chuẩn.
- **Overhead spending variance:** chi phí overhead thực tế khác ngân sách/định mức.
- **Overhead volume/absorption variance:** mức hấp thụ overhead khác công suất chuẩn.
- **Yield/scrap variance:** sản lượng tốt hoặc phế phẩm khác kỳ vọng.
- **Rework variance:** chi phí phát sinh do làm lại.

### 13.2. Ví dụ variance vật tư đơn giản

Giả định BOM chuẩn cho 100 sản phẩm tốt cần 200 kg vật tư, giá chuẩn 50.000 đồng/kg:
- Standard quantity = 200 kg.
- Standard cost = 200 × 50.000 = **10 triệu đồng**.

Thực tế dùng 210 kg với giá xuất bình quân 52.000 đồng/kg:
- Actual cost = 210 × 52.000 = **10,92 triệu đồng**.
- Tổng chênh lệch bất lợi = 10,92 − 10 = **0,92 triệu đồng**.

Có thể tách:
- Price variance = 210 × (52.000 − 50.000) = **420.000 đồng bất lợi**.
- Usage variance = (210 − 200) × 50.000 = **500.000 đồng bất lợi**.
- Tổng = 420.000 + 500.000 = **920.000 đồng**.

Phép tách trên dùng quy ước giá chuẩn và lượng thực tế; ERP có thể dùng công thức/định nghĩa khác theo costing method. Phải nhất quán quy ước dấu và cách xử lý giá thực tế.

### 13.3. Khi nào đóng và settle lệnh?

Trước khi close/settle:
- Sản lượng tốt, scrap, rework, by-product và WIP đã ghi đủ.
- Vật tư issue/return/backflush đã đối soát.
- Labor/machine time và operation confirmation đã hoàn tất.
- QC disposition rõ; lệnh không còn trạng thái hold chưa xử lý.
- Chi phí overhead và gia công ngoài đã ghi nhận theo kỳ.
- Variance đã phân loại, có owner và cách xử lý.
- Giao dịch tích hợp/queue liên quan không còn treo ngoài quy trình.
- Thành phẩm và WIP đã đối chiếu với kho/GL.
- Người có thẩm quyền phê duyệt close/settlement.

Không đóng lệnh chỉ để làm sạch danh sách khi vẫn còn vật tư chưa trả, giờ công chưa ghi hoặc sản phẩm đang làm dở. Nếu lệnh bị hủy, cần xử lý chi phí và vật tư còn lại theo quy trình cancellation.

## 14. Tích hợp MES, WMS, QC và thiết bị

### 14.1. Vai trò từng hệ thống

| Hệ thống | Vai trò có thể có | Dữ liệu trao đổi |
|---|---|---|
| ERP | Kế hoạch, lệnh, định mức, costing, tồn kho và GL | Production order, BOM/routing version, reservation, cost |
| MES | Điều hành thực thi tại xưởng | Operation start/finish, labor/machine, yield, scrap, parameter |
| WMS | Kho và vị trí vật tư/thành phẩm | Pick, issue, return, lot, receipt, inventory status |
| QMS/LIMS | Kiểm tra chất lượng | Inspection lot, sample, result, hold/release, NCR |
| CMMS/EAM | Bảo trì thiết bị | Work order, downtime, equipment availability |
| PLC/SCADA/IoT | Dữ liệu máy/quy trình | Counter, weight, temperature, runtime, alarm |

Không phải doanh nghiệp cần tất cả hệ thống. ERP có thể tự quản lý một số công đoạn; MES có thể là nguồn chuẩn cho xác nhận vận hành. Cần xác định system of record cho từng loại dữ liệu và trách nhiệm sửa sai.

### 14.2. Interface contract

Mỗi sự kiện cần có:
- Production order ID và operation/batch ID.
- Item, site, lot/serial và phiên bản định mức.
- Event ID/correlation ID và timestamp/time zone.
- Số lượng, UOM, trạng thái, người/máy.
- Schema version và nguồn phát.
- Quy tắc retry/idempotency và xử lý event đến muộn.
- Trạng thái nhận/ghi nhận nghiệp vụ, không chỉ trạng thái truyền tải.

### 14.3. Chống trùng và đối soát

Ví dụ MES gửi operation confirmation hai lần do timeout. ERP phải nhận diện cùng event ID hoặc business key để không ghi trùng 100 sản phẩm tốt, 20 giờ máy và tiêu hao backflush hai lần. Nếu không thể chống trùng hoàn toàn, cần hàng đợi ngoại lệ, quy trình reverse/reprocess và reconciliation.

Đối soát định kỳ:
- Số lệnh mở/đóng giữa ERP và MES.
- Sản lượng tốt, scrap, rework theo operation.
- Vật tư issue/return và lot.
- Thành phẩm nhập kho.
- Event pending/retry/dead-letter.
- Chi phí giờ công/giờ máy và WIP.

## 15. Cấu hình nghiệp vụ sản xuất trong ERP

### 15.1. Danh mục cấu hình chính

| Nhóm | Cấu hình/dữ liệu cần thiết |
|---|---|
| Organization | Nhà máy, site, kho, work center, controlling scope |
| Item/product | Product master, UOM, lot/serial, shelf life, quality status |
| BOM/recipe | Thành phần, số lượng, yield, scrap factor, substitute, version/effectivity |
| Routing | Operation, sequence, work center, setup/run time, labor/machine |
| Planning | MPS/MRP, lot sizing, lead time, safety stock, capacity |
| Production order | Order type, numbering, status, release, reservation, close |
| Execution | Issue/return/backflush, confirmation, scrap, rework, partial completion |
| Quality | Inspection point, sampling, hold/release, NCR |
| Costing | Standard/actual, cost component, overhead rate, WIP valuation, settlement |
| Accounting | Inventory/WIP/variance/finished goods accounts, posting profile |
| Security | Role, SoD, quyền release, issue, confirm, adjust, close |
| Integration | MES/WMS/QMS contract, event mapping, retry, monitoring |

### 15.2. Quy tắc mặc định và kiểm soát ngoại lệ

- BOM/routing version được chọn theo ngày hiệu lực và site.
- Vật tư bị hold/expired không được issue nếu policy cấm.
- Không xác nhận sản lượng vượt số lượng lệnh nếu không có quyền/approval.
- Scrap/rework phải có reason code.
- Thay thế vật tư phải qua danh sách/approval.
- Không tự đóng lệnh khi còn giao dịch chưa hoàn tất.
- Allocation overhead phải có rate, driver, validity và source.
- Costing run phải có period, version và trạng thái chốt.
- Điều chỉnh WIP phải có chứng từ, lý do và người duyệt.

### 15.3. Tách cấu hình và master data

BOM/routing có thể là master data kỹ thuật hoặc production master tùy sản phẩm; order type, status profile, posting rule và costing method thường là cấu hình. Cần dùng phân loại thực tế của ERP để xác định owner, luồng duyệt, transport và migration. Không cho người dùng vận hành sửa BOM chuẩn trực tiếp để xử lý một lệnh bất thường nếu cần engineering change.

## 16. Phân quyền và kiểm soát nội bộ

### 16.1. Vai trò điển hình

| Vai trò | Trách nhiệm |
|---|---|
| Production planner | Lập kế hoạch, tạo/firm lệnh theo quyền |
| Production supervisor | Release, phân công, xác nhận và xử lý ngoại lệ theo thẩm quyền |
| Operator | Ghi nhận sản lượng, thời gian, tiêu hao và scrap được phép |
| Warehouse operator | Pick, issue, return, receipt và quản lý lot |
| Quality inspector | Kiểm tra, hold/release, NCR |
| Cost accountant/controller | Định mức chi phí, overhead, WIP, variance và settlement |
| Master data steward/engineer | BOM, routing, UOM, version và engineering change |
| ERP administrator | Cấu hình hệ thống, role và release theo phê duyệt |
| Internal control/security | Rà SoD, audit và quyền đặc biệt |

### 16.2. Những xung đột quyền cần xem xét

- Người tạo/sửa BOM tự phê duyệt BOM.
- Người tạo lệnh tự release trong trường hợp cần phê duyệt độc lập.
- Operator tự điều chỉnh scrap không cần reason/approval.
- Warehouse vừa issue vừa tự điều chỉnh tồn sau sai lệch mà không có kiểm soát.
- Người sửa costing rule tự chạy và duyệt settlement.
- Người có quyền mở kỳ kế toán đồng thời tự sửa bút toán sản xuất.
- Người dùng MES có quyền gửi confirmation thay đổi lot/quantity nhưng không có audit.

Phân tách quyền theo rủi ro và quy mô; nếu thiếu nhân sự để tách hoàn toàn, phải có kiểm soát bù như review độc lập, log và phê duyệt sau.

## 17. Di chuyển dữ liệu và chuẩn bị go-live

### 17.1. Dữ liệu cần chuyển

- Item/product master và UOM conversion.
- BOM/recipe và version được phép dùng.
- Routing/work center/capacity/calendar.
- Lot/serial, shelf life và quality status.
- Tồn kho nguyên liệu, bán thành phẩm, thành phẩm.
- Production orders đang mở.
- Vật tư đã issue và số lượng còn ở xưởng.
- Sản lượng đã xác nhận theo công đoạn.
- WIP quantity, mức hoàn thành và cost component.
- Standard cost/cost rollup hoặc dữ liệu giá thực tế cần chuyển.
- Allocation/overhead rate, costing version và mapping tài khoản.

### 17.2. Chiến lược chuyển WIP

Với mỗi production order đang chạy, cần xác định:
- Giữ lệnh trên hệ thống cũ đến khi hoàn tất hay chuyển sang ERP mới.
- Nếu chuyển, số lượng đã hoàn thành, còn dở dang và công đoạn hiện tại.
- Vật tư đã issue, còn ở line, đã tiêu hao hay có thể trả.
- Chi phí đã tập hợp theo material/labor/overhead.
- Lot/serial, QC status và genealogy.
- Cách chuyển giá trị WIP và đối soát với GL.
- Cách xử lý lệnh đã gửi sang MES/WMS.

Không chuyển mỗi số lượng WIP mà thiếu chi phí và trạng thái công đoạn. Cũng không vừa để lệnh cũ tiếp tục ghi chi phí vừa tạo lại lệnh mới trong ERP cho cùng sản lượng nếu không có cut-off và phân tách trách nhiệm.

### 17.3. Mock migration và đối soát

Chạy ít nhất các vòng mock phù hợp phạm vi:
1. Trích xuất dữ liệu nguồn theo cut-off.
2. Làm sạch master và mapping.
3. Nạp BOM/routing, lot/serial và tồn.
4. Nạp production order mở và trạng thái operation.
5. Chuyển WIP quantity và cost component.
6. Đối chiếu số lượng, giá trị, lot, trạng thái và GL.
7. Chạy kịch bản tiếp tục sản xuất trên ERP mới.
8. Ghi lỗi, owner, sửa mapping và chạy lại.

## 18. Kiểm thử SIT/UAT và nghiệm thu

### 18.1. Bộ test case tham khảo

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| MFG-01 | Tạo lệnh từ nhu cầu và BOM version hợp lệ | Lệnh chọn đúng item, site, BOM, routing và quantity |
| MFG-02 | BOM hết hiệu lực tại ngày sản xuất | Không tự dùng version hết hạn; cảnh báo/chặn theo policy |
| MFG-03 | MRP bung nhu cầu nhiều cấp | Component demand, lead time và tồn khả dụng đúng |
| MFG-04 | Issue vật tư theo lot | Giảm đúng tồn, gắn đúng lệnh và lot genealogy |
| MFG-05 | Issue vật tư bị quality hold | Bị chặn hoặc đi qua exception được phê duyệt |
| MFG-06 | Backflush theo sản lượng xác nhận | Tiêu hao theo rule, chống ghi trùng event |
| MFG-07 | Return vật tư chưa dùng | Tồn tăng đúng lot, WIP giảm theo giá trị tương ứng |
| MFG-08 | Confirm operation có labor/machine time | Ghi đúng giờ, work center và chi phí |
| MFG-09 | Ghi scrap và rework | Có reason code, owner, cost và traceability |
| MFG-10 | Partial completion | Nhập thành phẩm một phần, phần còn lại vẫn là WIP |
| MFG-11 | QC hold sau sản xuất | Không đưa vào stock khả dụng khi chưa release |
| MFG-12 | Tính WIP cuối kỳ | Chi phí material/conversion được phân bổ theo phương pháp |
| MFG-13 | Chạy costing/settlement | WIP, finished goods và variance đối chiếu được |
| MFG-14 | Chạy lại event MES | Không tạo sản lượng, tiêu hao hoặc giờ công trùng |
| MFG-15 | Đóng lệnh còn vật tư/confirmation chưa xử lý | Bị chặn hoặc đưa ngoại lệ theo quy trình |
| MFG-16 | Báo cáo actual vs standard | Variance được phân loại và truy về nguồn |

### 18.2. SIT liên phòng ban

Kiểm thử toàn luồng:
- MRP → mua hàng → nhận nguyên liệu → QC release → cấp phát sản xuất.
- Production order → MES confirmation → WMS issue/receipt.
- Operation completion → QC inspection → finished goods.
- Cost collection → WIP valuation → settlement → GL.
- Scrap/rework → inventory adjustment/quality record → variance report.
- Thay BOM/routing version → lệnh mới và lệnh đang chạy.

### 18.3. UAT và tiêu chí nghiệm thu

Key user phải xác nhận:
- Đúng luồng thực tế và trách nhiệm vai trò.
- Định mức và quy đổi đơn vị đúng.
- Lot/serial và QC status được kiểm soát.
- Sản lượng, phế phẩm, rework và WIP phản ánh thực tế.
- Chi phí và variance có thể giải thích.
- Bút toán/GL và báo cáo đối chiếu được.
- Giao dịch ngoại lệ có owner và cách xử lý.
- Runbook, đào tạo và hỗ trợ sẵn sàng.

Không nghiệm thu chỉ vì lệnh tạo được hoặc thành phẩm nhập kho thành công. Cần chứng minh cả luồng vật chất, dữ liệu và giá trị kế toán.

## 19. Đóng kỳ sản xuất và báo cáo quản trị

### 19.1. Checklist cuối kỳ

1. Chốt cut-off giao dịch kho, issue/return và receipt.
2. Chốt operation confirmation, labor/machine time và sản lượng.
3. Đối soát ERP với MES/WMS/QMS.
4. Xác định production order còn mở và trạng thái thực tế.
5. Tính WIP theo method/cost component đã phê duyệt.
6. Kiểm tra scrap, rework, by-product và yield.
7. Chạy overhead allocation/cost rollup/costing theo lịch.
8. Phân tích material, labor, machine và overhead variance.
9. Đối chiếu WIP, thành phẩm và GL.
10. Phê duyệt settlement/close, lưu snapshot và báo cáo ngoại lệ.

### 19.2. Báo cáo cần có

| Báo cáo | Câu hỏi quản trị |
|---|---|
| Production order status | Lệnh nào trễ, thiếu vật tư, hold hoặc còn dở dang? |
| Material availability/shortage | Thiếu nguyên liệu nào và ảnh hưởng lệnh nào? |
| BOM usage variance | Tiêu hao thực tế khác định mức ở đâu? |
| Operation efficiency | Thời gian setup/run, downtime và năng suất ra sao? |
| Yield/scrap/rework | Sản lượng tốt, phế phẩm và làm lại theo line/ca/sản phẩm? |
| WIP aging and valuation | WIP bao nhiêu, tuổi lệnh và chi phí theo component thế nào? |
| Actual vs standard cost | Sai lệch giá, lượng, hiệu suất và overhead ở đâu? |
| Lot/serial genealogy | Thành phẩm dùng lot nguyên liệu nào và qua công đoạn nào? |
| Capacity utilization | Năng lực khả dụng, sử dụng và bottleneck ở đâu? |
| Production-to-GL reconciliation | Sản lượng, inventory, WIP và GL có khớp không? |

### 19.3. Dấu hiệu bất thường

- Lệnh mở lâu nhưng không có operation confirmation.
- WIP tăng qua nhiều kỳ không có sản lượng hoặc lý do.
- Backflush tiêu hao lớn hơn lượng có thể cấp.
- Scrap bằng 0 bất thường ở dây chuyền có lịch sử hao hụt.
- Sản lượng MES khác receipt WMS/ERP.
- Cost center sản xuất có giờ công nhưng không có lệnh tương ứng.
- Overhead absorption thay đổi mạnh do sai driver/capacity.
- Lệnh đã closed nhưng còn queue hoặc vật tư chưa đối soát.
- Thành phẩm quality hold vẫn xuất hiện trong tồn khả dụng.
- WIP âm hoặc chi phí được chuyển thành phẩm vượt tổng chi phí lệnh.

## 20. Bài tập thực hành và hướng dẫn tự đối chiếu

### 20.1. Đề bài

Một nhà máy lắp ráp mở lệnh sản xuất **500 bộ thiết bị**. BOM chuẩn cho mỗi bộ:
- 1 thân máy, giá chuẩn 400.000 đồng.
- 2 cụm bánh, giá chuẩn 120.000 đồng/cụm.
- 4 bu-lông, giá chuẩn 5.000 đồng/cái.
- 1 bộ bao bì, giá chuẩn 20.000 đồng.

Routing gồm:
- Operation 10: gia công thân máy, 0,10 giờ máy/bộ.
- Operation 20: lắp ráp, 0,25 giờ công/bộ.
- Operation 30: kiểm tra và đóng gói, 0,05 giờ công/bộ.

Trong kỳ:
- Đã issue 500 thân máy, 1.000 cụm bánh, 2.000 bu-lông và 500 bộ bao bì.
- Giá xuất thực tế đúng bằng giá chuẩn trong đề.
- Nhân công và overhead thực tế đã tập hợp tổng cộng 45 triệu đồng.
- Hoàn thành 400 bộ, còn 100 bộ WIP.
- Nguyên liệu đã được đưa vào toàn bộ từ đầu; conversion cost hoàn thành 60% đối với 100 bộ WIP.
- Không có scrap, rework, by-product hoặc WIP đầu kỳ.

**Yêu cầu:**
1. Tính tổng chi phí nguyên liệu đã issue.
2. Tính equivalent units cho material và conversion.
3. Phân bổ conversion cost 45 triệu giữa thành phẩm và WIP.
4. Tính tổng giá trị thành phẩm nhập kho và WIP cuối kỳ.
5. Nêu ba đối soát cần làm trước khi đóng lệnh/cuối kỳ.

### 20.2. Gợi ý đáp án

**1. Chi phí nguyên liệu:**
- Thân máy: 500 × 400.000 = 200 triệu.
- Cụm bánh: 1.000 × 120.000 = 120 triệu.
- Bu-lông: 2.000 × 5.000 = 10 triệu.
- Bao bì: 500 × 20.000 = 10 triệu.
- Tổng material = **340 triệu đồng**.

**2. Equivalent units:**
- Material: nguyên liệu đưa vào đầu quy trình → 400 + 100 = **500 equivalent units**.
- Conversion: 400 + 100 × 60% = **460 equivalent units**.

**3. Conversion rate:**
- 45.000.000 / 460 ≈ **97.826,09 đồng/equivalent unit**.

**4. Phân bổ:**
- Thành phẩm material = 400/500 × 340 = **272 triệu**.
- WIP material = 100/500 × 340 = **68 triệu**.
- Thành phẩm conversion = 400 × 97.826,09 ≈ **39,130 triệu**.
- WIP conversion = 60 × 97.826,09 ≈ **5,870 triệu**.
- Finished goods = 272 + 39,130 = **311,130 triệu đồng**.
- Ending WIP = 68 + 5,870 = **73,870 triệu đồng**.
- Đối chiếu: 311,130 + 73,870 = **385 triệu đồng**, bằng 340 + 45 triệu chi phí đã tập hợp.

**5. Đối soát:** (i) issue theo lệnh/lot với tồn kho và BOM; (ii) số lượng hoàn thành, WIP và confirmation theo công đoạn với MES/WMS; (iii) tổng chi phí material/conversion, finished goods và WIP với GL. Cần thêm xác nhận QC, trạng thái lệnh và event queue nếu có tích hợp.

Các kết quả giả định nguyên liệu nạp đầu quy trình, không có phế phẩm và dùng weighted-average đơn giản. Nếu nguyên liệu được đưa vào theo công đoạn, equivalent units và phân bổ phải thay đổi.

## 21. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Dùng BOM không có version/effectivity | Lệnh dùng nhầm định mức, không truy vết thay đổi kỹ thuật | Quản lý revision, ngày hiệu lực và BOM snapshot trên lệnh |
| Gộp mọi công đoạn vào một xác nhận | Không biết WIP, bottleneck và chi phí theo operation | Chọn độ chi tiết phù hợp và ghi nhận tại điểm kiểm soát |
| Backflush cho vật tư biến động cao | Tiêu hao và lot trace sai | Scan/issue thực tế hoặc kiểm soát bổ sung |
| Coi reservation là tiêu hao | WIP và tồn kho sai thời điểm | Phân biệt reserved, picked, issued và consumed |
| Không ghi scrap/rework | Yield và cost variance bị che giấu | Reason code, approval, cost treatment và traceability |
| Dùng một tỷ lệ hoàn thành cho mọi cost component | WIP bị định giá sai | Tính equivalent units riêng theo material/conversion khi cần |
| Chuyển toàn bộ chi phí vào thành phẩm | WIP cuối kỳ không phản ánh thực tế | Đánh giá lệnh mở và mức hoàn thành tại cut-off |
| Không xử lý giao dịch MES trùng | Tăng giả sản lượng, giờ công và tiêu hao | Event ID, idempotency và reconciliation |
| Đóng lệnh khi còn issue/confirmation treo | Mất khả năng giải thích chi phí và vật tư | Checklist close, open transaction report và exception owner |
| Coi WIP hold QC là thành phẩm khả dụng | Xuất hàng chưa được release | Tách production completion khỏi quality disposition |
| Sửa BOM để khớp tiêu hao thực tế ngay | Mất định mức chuẩn và che giấu nguyên nhân | Phân tích variance, engineering change và phê duyệt revision |
| Không đối chiếu WIP với GL | Báo cáo sản xuất và tài chính lệch | Costing run, settlement log và reconciliation cuối kỳ |

## 22. Checklist nghiệm thu cấu hình sản xuất và WIP

- [ ] Mô hình sản xuất discrete/process/repetitive/project đã được xác định theo thực tế nhà máy.
- [ ] Item, UOM, lot/serial, shelf life và quality status được quản lý đúng.
- [ ] BOM/recipe có version, ngày hiệu lực, yield, scrap factor và vật tư thay thế.
- [ ] Routing có operation, work center, setup/run time, labor/machine và capacity.
- [ ] Production order có loại, trạng thái, release, reservation, issue, confirmation và close.
- [ ] Vật tư issue/return/backflush có quy tắc, audit, lot traceability và chống ghi trùng.
- [ ] Scrap, rework, by-product, yield và process loss có reason code/owner.
- [ ] MES/WMS/QMS interface có contract, event ID, retry, monitoring và reconciliation.
- [ ] Phương pháp costing và WIP valuation được finance owner phê duyệt.
- [ ] Equivalent units/percentage completion được xác định theo từng cost component khi cần.
- [ ] Overhead driver, capacity và variance được kiểm thử.
- [ ] WIP, finished goods, inventory và GL đối chiếu được theo kỳ.
- [ ] Giao dịch đang mở và WIP migration có quantity, cost, status, lot và owner.
- [ ] SIT/UAT bao gồm happy path, negative, partial completion, scrap, rework và event retry.
- [ ] Phân quyền tách tạo/sửa định mức, release lệnh, issue, confirmation, scrap và settlement.
- [ ] Checklist đóng lệnh/đóng kỳ có đối soát, phê duyệt, log và snapshot.
- [ ] SOP, hướng dẫn vận hành, runbook, đào tạo và support L1–L3 được bàn giao.

**Ghi nhớ:** Luồng sản xuất cho biết **lệnh đi qua những bước nào**; BOM/recipe và routing xác định **cần vật tư, thời gian và nguồn lực gì**; ghi nhận thực tế cho biết **đã tiêu hao, hoàn thành, loại bỏ hoặc làm lại bao nhiêu**; WIP phản ánh **chi phí còn nằm trong sản phẩm chưa hoàn tất**. Khi bốn lớp này liên kết chặt với kho, chất lượng, MES và kế toán, ERP có thể cung cấp một bức tranh thống nhất về sản lượng, tồn kho, giá thành và hiệu quả sản xuất.
