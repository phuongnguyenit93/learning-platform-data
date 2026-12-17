# Kiểm kê hoặc chốt tồn đầu tiên sau chuyển đổi

## 1. Mục tiêu của chu kỳ tồn kho đầu tiên

Sau khi chuyển dữ liệu tồn kho từ hệ thống cũ sang ERP, số dư mở đầu đã được nạp và đối chiếu ở mức nhất định. Tuy nhiên, việc tổng giá trị tồn kho khớp tại thời điểm chuyển đổi chưa chứng minh từng mã hàng, lô, vị trí, trạng thái chất lượng và quyền sở hữu đều chính xác. Sai lệch có thể chỉ xuất hiện khi kho thực hiện nhận, xuất, chuyển vị trí, kiểm kê hoặc chốt kỳ đầu tiên trên hệ thống mới.

**Kiểm kê đầu tiên sau chuyển đổi** là hoạt động xác nhận số lượng và tình trạng hàng thực tế so với số liệu ERP tại một thời điểm kiểm soát. **Chốt tồn đầu tiên** là quy trình tổng hợp giao dịch, xử lý chênh lệch đã được duyệt, định giá tồn kho, đối chiếu sổ kho với sổ cái và xác nhận báo cáo cuối kỳ đầu tiên.

Hai hoạt động liên quan nhưng không đồng nhất. Kiểm kê tạo bằng chứng về số lượng thực tế. Chốt tồn xác nhận số liệu kế toán và vận hành sau khi đã xử lý giao dịch trong kỳ. Một kỳ chốt tốt phải có số đếm đáng tin cậy, cutoff rõ, giao dịch được ghi nhận đầy đủ, chênh lệch có nguyên nhân và bút toán có phê duyệt.

Trong phạm vi ERP_IMPLEMENTATION — lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống — chu kỳ tồn đầu tiên là phép kiểm tra thực tế xem dữ liệu mở, quy trình kho, tích hợp và kiểm soát tài chính có vận hành cùng nhau hay không.

### Kết quả học tập

Sau bài này, người học có thể:

1. Lập kế hoạch kiểm kê đầu tiên sau migration theo kho, vị trí, mã hàng và trạng thái tồn.
2. Xác nhận số dư mở và khóa đối chiếu từ hệ thống nguồn sang ERP.
3. Thiết lập cutoff, freeze, snapshot và kiểm soát giao dịch trong thời gian đếm.
4. Phân biệt số đếm thực tế, số hệ thống và giao dịch phát sinh giữa hai thời điểm.
5. Tổ chức đếm độc lập, đếm lại và xác minh ngoại lệ.
6. Phân loại chênh lệch do migration, mapping, timing, UoM, trạng thái, quyền sở hữu hoặc thất thoát.
7. Phê duyệt và ghi nhận điều chỉnh đúng kỳ, đúng tài khoản và có audit trail.
8. Định giá tồn kho và đối chiếu subledger với GL.
9. Thực hiện chốt tồn đầu tiên và bàn giao quy trình kiểm kê định kỳ.

## 2. Kiểm kê đầu tiên và chốt tồn đầu tiên khác nhau thế nào?

| Hoạt động | Mục tiêu | Đầu ra chính |
|---|---|---|
| Xác nhận số dư mở | Kiểm tra dữ liệu nạp từ nguồn | Báo cáo source-to-target |
| Kiểm kê vật lý | Xác nhận hàng thực tế tại kho | Count sheet, kết quả đếm và đếm lại |
| Đối soát giao dịch | Giải thích biến động từ snapshot tới lúc đếm | Movement bridge |
| Xử lý chênh lệch | Xác định nguyên nhân và quyết định điều chỉnh | Variance log, approval, adjustment |
| Định giá tồn | Xác nhận giá trị theo phương pháp đã cấu hình | Inventory valuation report |
| Chốt tồn | Xác nhận số lượng, giá trị và tài khoản cuối kỳ | Stock close pack, GL reconciliation |
| Kiểm kê chu kỳ | Duy trì độ chính xác sau kỳ đầu | ABC count plan, cycle count results |

Không dùng kết quả tổng giá trị để thay cho kiểm kê chi tiết. Một kho có thể có tổng giá trị đúng nhưng hàng nằm sai vị trí, sai mã, sai lô hoặc sai trạng thái chất lượng. Ngược lại, số lượng thực tế có thể đúng nhưng giá trị sai do đơn giá, đơn vị tính hoặc mapping tài khoản không chính xác.

## 3. Phạm vi kiểm kê và nguyên tắc xác định tồn

Trước khi lập lịch, process owner và warehouse owner phải chốt phạm vi kiểm kê. Phạm vi tối thiểu gồm:
- Pháp nhân và plant.
- Warehouse và storage location.
- Bin hoặc vị trí lưu trữ.
- Material/SKU và đơn vị tính.
- Batch/lot, serial number hoặc hạn sử dụng nếu áp dụng.
- Stock type và trạng thái chất lượng.
- Quyền sở hữu hàng.
- Hàng đang đi đường, hàng ký gửi và hàng tại bên thứ ba.
- WIP, staging và hàng chờ xử lý nếu nằm trong phạm vi.
- Thời điểm snapshot và thời điểm đếm.

### 3.1. Các loại tồn cần phân biệt

| Loại tồn | Cách xử lý khi kiểm kê |
|---|---|
| Unrestricted/available | Đếm và đối chiếu như hàng sẵn sàng sử dụng |
| Quality inspection | Đếm riêng, giữ trạng thái chờ kiểm tra |
| Blocked/quarantine | Đếm riêng, không cộng vào hàng khả dụng |
| Damaged/obsolete | Ghi nhận tình trạng và bằng chứng riêng |
| Returns | Tách hàng khách trả và hàng chờ quyết định |
| In-transit | Đối chiếu chứng từ vận chuyển và quyền sở hữu; không đếm trùng tại hai điểm |
| Consignment/vendor-owned | Xác định chủ sở hữu, không tự đưa vào tài sản của doanh nghiệp |
| Customer-owned | Tách hàng thuộc khách hàng đang lưu tại kho |
| WIP/staging | Xác định ranh giới giữa kho và sản xuất |
| Subcontractor/third-party stock | Xác nhận bằng chứng với bên giữ hàng và đối chiếu ownership |

Không cộng mọi hàng nhìn thấy trong kho thành tồn thuộc doanh nghiệp. Vật lý hiện diện và quyền sở hữu là hai thuộc tính khác nhau.

### 3.2. Định nghĩa một dòng tồn có thể kiểm soát

Một khóa tồn thường bao gồm tổ hợp các trường như:

- Company/plant.
- Warehouse/storage location/bin.
- Material.
- Batch/lot hoặc serial.
- Stock type.
- Special stock/owner.
- Unit of measure.
- Valuation area hoặc valuation type nếu áp dụng.

Nếu một trường thuộc khóa tồn bị bỏ qua, nhiều dòng khác nhau có thể bị gộp. Ví dụ cùng một mã hàng nhưng khác batch hoặc khác trạng thái chất lượng không nhất thiết được phép cộng thành một dòng duy nhất.

## 4. Xác nhận số dư mở sau migration

Kiểm kê vật lý chỉ có ý nghĩa khi biết số liệu ERP đang đại diện cho thời điểm nào và được nạp từ đâu. Trước khi đếm, phải xác nhận số dư mở đã được chuyển đổi và kiểm soát.

### 4.1. Kiểm tra source-to-target

Đối chiếu tối thiểu:
- Khóa nguồn và khóa đích.
- Material và mô tả.
- Plant, storage location và bin.
- Batch/serial.
- Stock type và trạng thái.
- Số lượng và UoM.
- Giá trị và currency.
- Giá đơn vị hoặc price unit.
- Valuation class và tài khoản GL.
- Owner/special stock.
- Run ID, mapping version và trạng thái nạp.

### 4.2. Các tổng kiểm soát

Báo cáo đối chiếu cần có nhiều cấp:

1. Số dòng và số khóa nguồn.
2. Số lượng theo material.
3. Số lượng theo plant/storage/bin.
4. Số lượng theo batch/serial và stock type.
5. Giá trị theo material/valuation area.
6. Tổng giá trị theo tài khoản tồn kho.
7. Reject, duplicate và bản ghi chưa xử lý.
8. Chênh lệch giữa subledger tồn kho và GL.

Không chỉ kiểm tra tổng số dòng hoặc tổng giá trị. Một dòng có thể được gán sai kho nhưng tổng lượng vẫn không đổi.

### 4.3. Không nạp trùng số dư và giao dịch mở

Phải xác định rõ mô hình chuyển đổi:
- Nạp số dư tồn kho tổng hợp theo thiết kế; hoặc
- Nạp chi tiết theo material, plant, bin, batch và trạng thái.

Nếu chi tiết tồn kho đã tạo số dư tài khoản kiểm soát thì không nạp thêm số dư tổng tương ứng lần nữa. Tương tự, hàng đang đi đường hoặc receipt chưa hoàn tất phải theo đúng thiết kế: không vừa đưa vào tồn kho mở vừa để giao dịch nguồn tạo thêm receipt ở kỳ mới.

Giữ lại báo cáo nguồn, mapping, load log và biên bản phê duyệt số dư mở. Không sửa trực tiếp số mở để ép khớp kết quả đếm mà chưa xác định nguyên nhân.

## 5. Lập kế hoạch và tổ chức kiểm kê

### 5.1. Xác định phương pháp

- **Wall-to-wall count:** kiểm kê toàn bộ phạm vi tại một thời điểm hoặc trong một cửa sổ được kiểm soát. Phù hợp khi cần xác nhận baseline rộng sau chuyển đổi.
- **Cycle count:** kiểm kê luân phiên theo nhóm hàng hoặc vị trí trong kỳ. Phù hợp để duy trì độ chính xác sau khi baseline đã được xác nhận.
- **ABC count:** ưu tiên tần suất theo giá trị, mức độ quan trọng hoặc rủi ro; không thay thế việc kiểm tra đầy đủ các nhóm bắt buộc.
- **Targeted recount:** đếm lại các dòng vượt ngưỡng chênh lệch hoặc có dấu hiệu rủi ro.

Sau chuyển đổi, doanh nghiệp có thể kết hợp kiểm kê rộng cho nhóm trọng yếu và cycle count theo ABC cho các kỳ tiếp theo. Phương pháp cuối cùng phải theo chính sách kiểm kê, đặc điểm hàng và khả năng vận hành của kho.

### 5.2. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| Inventory controller | Sở hữu kế hoạch, phạm vi và tiêu chí chênh lệch |
| Warehouse manager | Tổ chức khu vực, nhân sự và cutoff |
| Counter | Đếm vật lý, ghi nhận kết quả độc lập |
| Recorder | Ghi kết quả, đơn vị tính và ghi chú |
| Recount team | Đếm lại dòng bất thường, độc lập với lần đếm đầu |
| Data/migration owner | Tra cứu khóa nguồn, mapping và log chuyển đổi |
| Inventory accountant | Xác định giá trị và tác động tài chính |
| Finance controller | Duyệt điều chỉnh theo thẩm quyền và đối chiếu GL |
| IT/ERP operations | Hỗ trợ thiết bị, khóa giao dịch, log và xử lý lỗi hệ thống |
| Internal control/audit | Quan sát kiểm soát và kiểm tra bằng chứng theo kế hoạch |

Người đếm không nên tự phê duyệt điều chỉnh do chính mình đề xuất. Người giữ hàng hoặc quản lý kho không được tự sửa số hệ thống để làm khớp phiếu đếm.

### 5.3. Chuẩn bị trước ngày đếm

- Chốt danh sách SKU, vị trí và trạng thái cần đếm.
- Xác định khu vực và tuyến đếm.
- Dọn và nhận diện hàng ở khu vực staging.
- Tách hàng hỏng, hàng trả, hàng ký gửi và hàng của bên thứ ba.
- Kiểm tra nhãn, barcode, batch và serial.
- Kiểm tra cân, thiết bị quét và dụng cụ đo.
- Chuẩn bị phiếu đếm hoặc thiết bị ghi nhận.
- Phân công nhóm đếm và nhóm đếm lại.
- Thông báo cutoff và quy trình xử lý giao dịch khẩn.
- Chốt snapshot và quyền truy cập dữ liệu đếm.

## 6. Cutoff và kiểm soát di chuyển trong thời gian đếm

Sai lệch kiểm kê thường do số liệu hệ thống và số vật lý được lấy ở hai thời điểm khác nhau. Vì vậy, phải xác định một thời điểm cutoff rõ ràng và quản lý mọi movement xảy ra sau thời điểm đó.

### 6.1. Phương án freeze

Nếu có thể dừng nhận, xuất và chuyển hàng trong cửa sổ đếm:
- Dừng hoặc giới hạn movement theo khu vực.
- Dừng interface/job tạo movement tự động nếu nằm trong kế hoạch.
- Ghi nhận chứng từ cuối trước cutoff.
- Chụp snapshot tồn.
- Chỉ mở lại khi khu vực được xác nhận đã đếm và đối chiếu theo quy trình.

### 6.2. Phương án vẫn có movement

Nếu hoạt động không thể dừng hoàn toàn:
- Dùng khu vực hoặc bin kiểm kê tách biệt.
- Ghi movement ticket với thời điểm, mã hàng, lượng, nguồn và đích.
- Xác nhận mọi receipt/issue/transfer trong cửa sổ.
- Không đếm một kiện hàng ở cả vị trí đi và vị trí đến.
- Điều chỉnh số liệu về cùng cutoff bằng movement bridge.
- Người kiểm soát độc lập rà soát giao dịch trong khoảng đếm.

### 6.3. Công thức đối chiếu cùng thời điểm

Nếu snapshot hệ thống tại thời điểm T0 có số lượng Q0, các movement được ghi nhận từ T0 tới T1 gồm nhận vào, chuyển vào, xuất ra và chuyển ra, thì số hệ thống kỳ vọng tại T1 là:

\[
Q_{expected,T1}=Q_0+Receipts+TransfersIn+ReturnsIn-Issues-TransfersOut-ReturnsOut-Scrap
\]

Variance tại T1:

\[
Variance=Q_{physical,T1}-Q_{expected,T1}
\]

Nếu có movement vật lý chưa được post, phải nhận diện riêng. Không tự coi đó là thất thoát hoặc tự cộng vào số đếm. Xác minh chứng từ, event time, posting status và thẩm quyền trước khi quyết định xử lý.

### 6.4. Nhật ký movement trong cửa sổ đếm

| Trường | Nội dung |
|---|---|
| Movement ID | Mã giao dịch |
| Material/lot/serial | Đối tượng bị ảnh hưởng |
| From/to location | Vị trí đi và đến |
| Quantity/UoM | Số lượng và đơn vị |
| Event time | Thời điểm hàng thực sự di chuyển |
| Posting time | Thời điểm ghi vào ERP |
| Document reference | Chứng từ nguồn |
| Owner/approver | Người thực hiện và phê duyệt |
| Count zone status | Khu vực đã đếm hay chưa |
| Reconciliation status | Đã đưa vào movement bridge chưa |

## 7. Quy trình đếm độc lập

### 7.1. Blind count

Phiếu đếm nên không hiển thị số lượng hệ thống cho người đếm đầu tiên nếu chính sách cho phép. Cách này giảm xu hướng ghi theo số ERP. Người đếm ghi số lượng thực tế, UoM, batch/serial, tình trạng và vị trí.

### 7.2. Quy tắc đếm

- Đếm đúng bin và đúng mã hàng.
- Xác minh đơn vị tính và quy đổi bao/thùng/chiếc.
- Ghi nhận hàng hỏng, hết hạn, chờ kiểm tra riêng.
- Quét serial hoặc batch theo yêu cầu truy xuất.
- Đánh dấu khu vực đã đếm để tránh bỏ sót hoặc đếm trùng.
- Không tự di chuyển hàng để làm gọn khu vực trong lúc đếm.
- Không gộp hàng thuộc chủ sở hữu khác.
- Ghi rõ bin rỗng nếu phương pháp yêu cầu xác nhận zero balance.
- Lưu ảnh hoặc bằng chứng bổ sung theo chính sách.

### 7.3. Kiểm soát phiếu đếm

Phiếu hoặc record đếm phải có:
- Count ID và run ID.
- Khu vực/bin.
- Material và mô tả.
- Batch/serial.
- Stock type/owner.
- UoM.
- Số lượng đếm.
- Tình trạng hàng.
- Người đếm và người ghi.
- Thời điểm.
- Ghi chú và evidence reference.

Phiếu đếm bị hủy hoặc sửa phải có lịch sử. Không xóa kết quả đếm đầu để thay bằng kết quả đếm lại.

## 8. Đếm lại và xác minh chênh lệch

Không phải mọi sai lệch đều cần đếm lại toàn bộ kho, nhưng mọi sai lệch vượt ngưỡng hoặc có rủi ro phải được kiểm tra theo chính sách.

### 8.1. Khi nào cần recount?

- Chênh lệch vượt ngưỡng số lượng hoặc giá trị.
- SKU giá trị cao hoặc critical.
- Batch/serial không khớp.
- Vị trí có dấu hiệu đếm trùng hoặc bỏ sót.
- Đơn vị tính không rõ.
- Hàng đang di chuyển trong cửa sổ đếm.
- Chênh lệch lặp lại qua nhiều kỳ.
- Số lượng âm hoặc tồn hệ thống bất thường.
- Hàng thuộc chủ sở hữu khác hoặc đang bị giữ.

### 8.2. Nguyên tắc recount

- Nhóm đếm lại độc lập với nhóm đếm đầu khi có thể.
- Không cho xem kết quả cũ trước khi hoàn tất đếm lại nếu chính sách blind recount áp dụng.
- Đếm đúng cùng cutoff hoặc ghi lại movement phát sinh giữa hai lần.
- Ghi cả kết quả đầu và kết quả recount.
- Nếu kết quả không thống nhất, mở điều tra thay vì lấy trung bình.
- Người có thẩm quyền quyết định số lượng cuối sau khi xem bằng chứng.

### 8.3. Ngưỡng chênh lệch

Ngưỡng có thể dựa trên số lượng, giá trị, tỷ lệ phần trăm, mức độ critical hoặc quy định pháp lý/nội bộ. Không áp dụng một ngưỡng duy nhất cho mọi mặt hàng. Hàng serial-controlled, hàng giá trị cao hoặc vật tư ảnh hưởng an toàn có thể cần xác minh từng đơn vị dù giá trị chênh nhỏ.

## 9. Phân loại nguyên nhân chênh lệch

Trước khi điều chỉnh, phải xác định sai lệch thuộc nhóm nào.

| Nhóm nguyên nhân | Dấu hiệu | Cách kiểm tra |
|---|---|---|
| Migration mapping | Sai material, plant, bin, batch hoặc owner | Source key, target key, mapping version |
| Missing/duplicate load | Thiếu hoặc nạp lặp dòng mở | Load log, source-target count |
| Cutoff/timing | Event và posting ở thời điểm khác nhau | Movement bridge, timestamp |
| Unposted transaction | Hàng đã di chuyển nhưng chứng từ chờ | Delivery/receipt/transfer reference |
| UoM conversion | Quy đổi thùng/chiếc/kg sai | UoM master, conversion factor |
| Wrong location | Hàng nằm ở bin khác | Recount khu vực liên quan |
| Wrong stock type | Unrestricted/blocked/quality bị phân loại sai | Quality status và movement type |
| Ownership | Hàng ký gửi hoặc của khách bị cộng nhầm | Hợp đồng, owner code |
| Batch/serial | Sai lô, thiếu serial hoặc trùng serial | Traceability record |
| Process error | Xuất/nhận không theo quy trình | Chứng từ, approval và log |
| Damage/shrinkage | Hỏng, mất hoặc hao hụt thực tế | Biên bản, ảnh, kiểm tra hiện trường |
| Interface/job failure | Message hoặc batch chưa hoàn tất | Interface monitor, batch log |

### 9.1. Thứ tự điều tra

1. Xác nhận count key và cutoff.
2. Recount nếu cần.
3. Kiểm tra movement sau snapshot.
4. Kiểm tra chứng từ đang chờ post.
5. Kiểm tra mapping và load log.
6. Kiểm tra UoM, batch, bin, stock type và ownership.
7. Kiểm tra interface/job và duplicate.
8. Xác định nguyên nhân vật lý hoặc quy trình.
9. Đánh giá tác động số lượng, giá trị và GL.
10. Đề xuất xử lý và xin phê duyệt.

Không tạo inventory adjustment chỉ để làm variance report về 0 trước khi hoàn tất điều tra.

## 10. Xử lý hàng hỏng, hết hạn và hàng chờ kiểm tra

Số lượng đúng không có nghĩa giá trị hoặc trạng thái đúng. Hàng hỏng, hết hạn, lỗi chất lượng hoặc chờ quyết định phải được ghi nhận riêng.

- Tách unrestricted khỏi quality inspection và blocked stock.
- Ghi nhận số lượng hỏng và bằng chứng.
- Không tự chuyển trạng thái chất lượng nếu chưa có quyết định của quality owner.
- Xác định có cần impairment, write-down hoặc disposal theo chính sách.
- Không ghi nhận tiêu hủy nếu chưa có phê duyệt và chứng từ.
- Theo dõi hàng trả, hàng thu hồi và hàng chờ nhà cung cấp.
- Kiểm tra hạn sử dụng và batch theo yêu cầu ngành.

Nếu kiểm kê phát hiện hàng hỏng nhưng ERP đang để unrestricted, có thể cần reclassification thay vì điều chỉnh số lượng. Tác động giá trị phải được inventory accountant và finance controller xác định theo policy.

## 11. Xác định quyền sở hữu và hàng tại bên thứ ba

Kiểm kê vật lý không tự xác định hàng thuộc doanh nghiệp. Với hàng ký gửi, hàng khách gửi, hàng tại nhà gia công hoặc kho thuê ngoài:
- Xác định chủ sở hữu tại cutoff.
- Đối chiếu hợp đồng và chứng từ giao nhận.
- Yêu cầu xác nhận số lượng từ bên giữ hàng.
- Phân biệt hàng doanh nghiệp sở hữu nhưng nằm ngoài kho với hàng của bên khác nằm trong kho.
- Xác định hàng đang đi đường theo điều kiện chuyển quyền kiểm soát.
- Tránh đếm cùng hàng ở điểm gửi và điểm nhận.
- Lưu xác nhận độc lập và ngày giờ.

Chỉ đưa vào số dư tài sản tồn kho những lượng thuộc phạm vi ghi nhận theo chính sách kế toán và điều kiện hợp đồng.

## 12. Xử lý chênh lệch và phê duyệt điều chỉnh

### 12.1. Hồ sơ variance

Mỗi dòng chênh lệch cần có:
- Variance ID.
- Count ID/run ID.
- Material, plant, bin, batch/serial, stock type và owner.
- Số hệ thống tại cutoff.
- Movement bridge.
- Số đếm đầu và recount.
- Variance quantity và value.
- Nguyên nhân đã xác nhận hoặc còn điều tra.
- Đề xuất xử lý.
- Người đề xuất, reviewer và approver.
- Chứng từ điều chỉnh và posting reference.
- Trạng thái đối soát sau điều chỉnh.

### 12.2. Phân quyền

- Counter ghi nhận số thực tế.
- Warehouse supervisor xác minh hiện trường.
- Inventory controller kiểm tra variance.
- Inventory accountant xác định giá trị và tài khoản.
- Finance controller hoặc người được ủy quyền phê duyệt theo hạn mức.
- Người post điều chỉnh phải có role phù hợp và audit trail.

Người đếm không tự phê duyệt chênh lệch của mình. Người có quyền ghi sổ không được bỏ qua bước phê duyệt theo ma trận.

### 12.3. Điều chỉnh đúng kỳ

Điều chỉnh phải có posting date và lý do đúng chính sách. Nếu kỳ đã khóa, dùng workflow mở kỳ hoặc adjustment kỳ sau được phê duyệt; không backdate trái thẩm quyền. Không xóa chứng từ nguồn, không sửa số đếm gốc và không ghi đè lịch sử.

### 12.4. Phân biệt correction và write-off

- **Correction:** sửa lỗi dữ liệu hoặc ghi nhận sai do migration/mapping/timing.
- **Reclassification:** chuyển giữa bin, stock type hoặc trạng thái theo bằng chứng.
- **Write-off:** ghi giảm do thiếu hụt/hư hỏng đã được xác nhận và phê duyệt.
- **Receipt/issue posting:** ghi nhận movement thực tế còn thiếu.
- **Reversal:** đảo chứng từ sai theo tham chiếu và audit trail.

Không dùng write-off để xử lý lỗi migration nếu có thể khôi phục đúng dữ liệu nguồn và chứng từ.

## 13. Định giá tồn kho sau kiểm kê

Sau khi số lượng và trạng thái được xác nhận, kiểm tra giá trị theo phương pháp định giá đã cấu hình và chính sách kế toán áp dụng.

Các điểm cần rà soát:
- Valuation area và valuation class.
- Standard price, moving average hoặc phương pháp được cấu hình.
- Price unit và đơn vị tính.
- Currency và tỷ giá nếu có ngoại tệ.
- Batch valuation hoặc split valuation nếu áp dụng.
- Landed cost, freight và chi phí phân bổ.
- Hàng hỏng, obsolete hoặc cần write-down.
- Chênh lệch giá mua và variance account.
- Tài khoản tồn kho và tài khoản đối ứng.

Không tự lấy đơn giá hóa đơn gần nhất làm giá trị tồn cho mọi phương pháp. Dùng valuation report và cấu hình được phê duyệt.

### 13.1. Kiểm tra giá trị sau điều chỉnh

Nếu số lượng thay đổi, giá trị thay đổi theo phương pháp định giá. Nếu chỉ chuyển stock type mà tổng số lượng không đổi, giá trị tổng có thể không đổi nhưng tài khoản hoặc phân loại có thể khác theo cấu hình. Mọi chênh lệch giá trị phải có giải thích, không chỉ kiểm tra số lượng.

## 14. Đối chiếu sổ kho với GL

Đây là kiểm soát bắt buộc trước khi ký chốt tồn.

### 14.1. Cầu nối giá trị tồn

Tùy thiết kế, cầu nối tổng quát có thể thể hiện:

\[
Ending\ Inventory = Opening\ Inventory + Receipts + Production\ Receipts + TransfersIn - Issues - Production\ Consumption - TransfersOut \pm Adjustments
\]

Các luồng chuyển nội bộ giữa các vị trí trong cùng phạm vi không làm thay đổi tổng tồn toàn doanh nghiệp, dù có thể thay đổi số dư theo plant/bin hoặc valuation area. Cần tránh cộng cả bên đi và bên đến vào tổng toàn cục.

### 14.2. Đối chiếu ba cấp

1. **Chi tiết vật lý:** material, bin, batch, stock type và owner.
2. **Inventory subledger:** số lượng và giá trị theo valuation area.
3. **General ledger:** tài khoản tồn kho và tài khoản điều chỉnh liên quan.

Kiểm tra:
- Tổng số lượng theo khóa tồn.
- Tổng giá trị theo material/valuation area.
- Tài khoản GL tương ứng.
- Chứng từ chưa post và interface pending.
- Tài khoản clearing/suspense.
- Bút toán điều chỉnh và reversal.
- Kỳ ghi sổ và cutoff.
- Không có duplicate load hoặc double posting.

### 14.3. Không chỉ so tổng GL

Nếu tổng GL khớp nhưng SKU sai kho hoặc batch sai, vận hành vẫn bị ảnh hưởng. Nếu subledger đúng nhưng GL sai tài khoản, báo cáo tài chính vẫn sai. Cần đối chiếu cả chi tiết lẫn tổng hợp.

## 15. Quy trình chốt tồn đầu tiên

### Bước 1 — Readiness review

Xác nhận master data, số dư mở, mapping, quyền, thiết bị, người đếm và lịch cutoff.

### Bước 2 — Chốt snapshot

Ghi thời điểm, run ID, báo cáo số hệ thống, trạng thái job/interface và giao dịch cuối cùng trước cutoff.

### Bước 3 — Kiểm soát movement

Freeze hoặc ghi movement bridge cho mọi receipt, issue, transfer, return và scrap trong cửa sổ đếm.

### Bước 4 — Kiểm đếm độc lập

Đếm theo khu vực, material, bin, batch/serial, stock type và owner. Lưu count record.

### Bước 5 — Recount và xác minh

Đếm lại các dòng vượt ngưỡng hoặc có rủi ro; điều tra timing, mapping, UoM và ownership.

### Bước 6 — Duyệt variance

Inventory controller và finance xác nhận nguyên nhân, số lượng, giá trị và cách xử lý. Không post khi thiếu approval.

### Bước 7 — Ghi nhận adjustment/correction

Post receipt, issue, reclassification, correction hoặc write-off theo workflow và đúng kỳ.

### Bước 8 — Chạy valuation

Chạy quy trình định giá và kiểm tra báo cáo giá trị tồn sau adjustment.

### Bước 9 — Đối chiếu subledger/GL

Xác nhận tổng giá trị, tài khoản, clearing và các khoản chưa xử lý.

### Bước 10 — Ký chốt

Warehouse owner, inventory accountant, finance controller và operations ký phần thuộc trách nhiệm.

### Bước 11 — Mở lại movement và theo dõi

Mở giao dịch theo quyết định, giám sát movement đầu tiên và xử lý exception sau chốt.

## 16. Kịch bản thời gian mẫu cho lần kiểm kê đầu tiên

Lịch thực tế phải căn cứ số lượng kho, ca làm, đặc tính hàng và thời gian hệ thống. Một trình tự tham khảo:

| Mốc tương đối | Hoạt động | Owner | Evidence |
|---|---|---|---|
| T-5 ngày | Xác nhận phạm vi và nhóm hàng | Inventory controller | Count scope |
| T-3 ngày | Kiểm tra master, bin, label, thiết bị | Warehouse/IT | Readiness checklist |
| T-1 ngày | Thông báo cutoff và giao dịch mở | Warehouse manager | User acknowledgement |
| T0 trước cutoff | Hoàn tất giao dịch và chụp snapshot | Operations/Finance | Snapshot ID |
| T0 trong cửa sổ | Freeze/movement control và đếm | Warehouse | Count sheets |
| T0 sau đếm | Recount và lập variance | Inventory controller | Variance log |
| T+1 | Điều tra, approval và correction | Data/Finance/Warehouse | Approval pack |
| T+1/T+2 | Valuation và GL reconciliation | Inventory accountant | Reconciliation |
| T+2 | Sign-off và mở lại movement | Process owner/Operations | Close certificate |
| T+3 trở đi | Theo dõi lỗi và cycle count | Warehouse | Daily exception report |

Đây là lịch mẫu, không phải SLA cố định. Không mở lại movement trước khi có kiểm soát phù hợp nếu việc mở lại sẽ làm mất khả năng xác định cutoff.

## 17. Ví dụ tính movement bridge và variance

Giả sử tại snapshot T0, ERP ghi nhận 1.000 chiếc vật tư M-01 tại plant PL1, kho K01, bin B-01. Trong cửa sổ đếm:
- Receipt R-01: +30 chiếc, đã post.
- Issue I-01: -20 chiếc, đã post.
- Shipment I-02: -10 chiếc, hàng đã rời kho lúc 20:45 nhưng chứng từ còn pending, chưa post.
- Đếm vật lý tại T1: 1.000 chiếc.

Nếu chỉ tính các movement đã post, số hệ thống kỳ vọng tại T1 là:

\[
1.000 + 30 - 20 = 1.010
\]

Variance tạm thời:

\[
1.000 - 1.010 = -10
\]

Đội kiểm kê không lập write-off ngay. Họ tra cứu I-02, xác nhận hàng đã rời kho, chứng từ và phê duyệt hợp lệ, event time 20:45 thuộc cửa sổ sau snapshot. Khi I-02 được ghi nhận đúng theo cutoff workflow, số hệ thống kỳ vọng còn:

\[
1.000 + 30 - 20 - 10 = 1.000
\]

Variance sau khi xử lý movement pending bằng 0. Đây là lỗi timing/posting, không phải thất thoát vật lý. Bằng chứng cần giữ gồm delivery reference, event time, posting time, approver và kết quả đối soát sau post.

Nếu I-02 không có bằng chứng hoặc không xác minh được, phải giữ variance ở trạng thái điều tra. Không tự ghi issue chỉ để khớp số đếm.

## 18. Tình huống thực hành: kiểm kê đầu tiên sau migration

### 18.1. Bối cảnh

Doanh nghiệp vừa chuyển dữ liệu tồn kho sang ERP. Một nhóm vật tư có số dư mở 1.000 chiếc tại PL1/K01/B-01. Snapshot được chụp lúc T0. Trong cửa sổ đếm có receipt R-01 +30 và issue I-01 -20 đã post; một shipment I-02 -10 đã rời kho nhưng còn pending. Số đếm vật lý tại T1 là 1.000 chiếc.

Một dòng khác có số hệ thống 200 chiếc nhưng phiếu đếm đầu là 190. Recount độc lập cũng là 190. Khi điều tra, phát hiện 10 chiếc nằm ở khu vực staging chưa được đưa vào tuyến đếm. Sau khi đếm bổ sung staging, tổng vật lý là 200. Không có bằng chứng mất hàng.

### 18.2. Nhiệm vụ

1. Tính số hệ thống kỳ vọng tại T1 trước khi xử lý I-02.
2. Xác định variance tạm thời và giải thích vì sao chưa được write-off.
3. Xác định số hệ thống kỳ vọng sau khi I-02 được xác minh và post.
4. Với dòng 200/190, giải thích tại sao recount độc lập vẫn chưa đủ để kết luận thiếu 10.
5. Nêu cách cập nhật count scope và bằng chứng cho khu vực staging.
6. Liệt kê các trường cần đối chiếu trước khi ký số lượng cuối.
7. Đề xuất cách xử lý nếu staging thuộc stock type hoặc owner khác.
8. Nêu những báo cáo cần đối chiếu giữa subledger và GL trước chốt.
9. Xác định vai trò nào được lập, review và phê duyệt adjustment.
10. Viết điều kiện mở lại movement sau khi kiểm kê.

### 18.3. Gợi ý tự đối chiếu

- Số hệ thống trước I-02: 1.000 + 30 - 20 = 1.010.
- Variance tạm: 1.000 - 1.010 = -10.
- I-02 là movement vật lý sau snapshot nhưng chưa post. Sau khi xác minh và post, số hệ thống kỳ vọng là 1.000; variance bằng 0.
- Dòng 200/190 phải được kiểm tra phạm vi. Recount cùng một tuyến vẫn có thể bỏ sót cùng khu vực staging. Đếm bổ sung staging cho thấy tổng thực tế 200.
- Ghi count bổ sung, vị trí, stock type, owner, người đếm và thời điểm; liên kết với Count ID.
- Nếu staging thuộc stock type hoặc owner khác, ghi riêng theo đúng khóa tồn, không cộng vào dòng unrestricted của doanh nghiệp.
- Đối chiếu chi tiết material/bin/batch/stock type, inventory subledger, valuation report, GL inventory accounts, movement pending và adjustment documents.
- Counter ghi nhận; warehouse supervisor xác minh; inventory controller review; inventory accountant xác định giá trị; finance controller hoặc approver theo hạn mức phê duyệt.
- Chỉ mở lại movement sau khi count zone được xác nhận, movement bridge hoàn tất, variance critical được xử lý hoặc có ngoại lệ được duyệt, snapshot/evidence được lưu và operations xác nhận.

## 19. Rủi ro và kiểm soát trong chu kỳ đầu

| Rủi ro | Tác động | Kiểm soát |
|---|---|---|
| Snapshot sai thời điểm | Variance giả | Đồng bộ cutoff và timestamp |
| Đếm trùng/thiếu khu vực | Sai số lượng | Count zone, tag và blind count |
| Bỏ sót staging | Sai số tồn | Đưa staging vào scope |
| Movement trong khi đếm | Không cùng thời điểm | Freeze hoặc movement bridge |
| Mapping sai bin/material | Hàng khó tìm hoặc xuất sai | Reconcile khóa chi tiết |
| Sai UoM | Sai số lượng quy đổi | Kiểm tra conversion master |
| Hàng ký gửi bị tính vào sở hữu | Sai tài sản | Ownership confirmation |
| Batch/serial trùng | Mất truy xuất | Validate uniqueness |
| Adjustment không duyệt | Sai sổ và gian lận | SoD và approval matrix |
| Double posting | Sai tồn và GL | Idempotency và document reference |
| Valuation sai | Sai giá trị tồn | Kiểm tra costing configuration |
| Subledger/GL lệch | Sai báo cáo tài chính | Reconciliation trước close |
| Mở movement quá sớm | Mất khả năng truy vết cutoff | Decision gate và sign-off |

## 20. Báo cáo và KPI sau chốt đầu tiên

Các báo cáo nên được lưu cùng close pack:
- Opening balance source-to-target.
- Count coverage theo warehouse/bin/material.
- Variance report theo số lượng và giá trị.
- Recount report.
- Movement bridge.
- Unposted/pending transaction list.
- Batch/serial exception.
- Ownership/consignment confirmation.
- Inventory valuation.
- Inventory subledger to GL reconciliation.
- Adjustment journal và approval.
- Stock aging/obsolete/damaged nếu có.
- Cycle count plan cho kỳ tiếp theo.

### 20.1. KPI gợi ý

| KPI | Cách đo | Mục đích |
|---|---|---|
| Count coverage | Số khóa tồn đã đếm / số khóa trong scope | Độ bao phủ |
| Inventory record accuracy | Số khóa khớp trong ngưỡng / số khóa đã kiểm | Độ chính xác |
| Absolute quantity variance | Tổng trị tuyệt đối variance theo UoM | Mức sai lệch |
| Value variance | Tổng trị tuyệt đối chênh lệch giá trị | Rủi ro tài chính |
| Recount rate | Số dòng cần đếm lại / số dòng đếm | Chất lượng lần đếm đầu |
| Unresolved variance aging | Tuổi variance chưa đóng | Khả năng xử lý |
| Movement cutoff exceptions | Số movement chưa đối chiếu | Chất lượng cutoff |
| Duplicate adjustment count | Số adjustment bị trùng | Hiệu quả kiểm soát |
| Subledger-GL difference | Chênh giá trị subledger và GL | Độ chính xác tài chính |
| Cycle count completion | Lượt cycle count hoàn thành / kế hoạch | Duy trì kiểm soát |

Không đặt target chung khi chưa hiểu đặc điểm kho và chính sách. Hãy phân tích theo ABC, nhóm vật tư, giá trị, rủi ro và lịch sử sai lệch.

## 21. Chuyển từ kiểm kê đầu tiên sang cycle count

Sau khi baseline đầu tiên được ký, chuyển sang cơ chế kiểm kê định kỳ:
- Nhóm A hoặc hàng critical được đếm thường xuyên hơn theo policy.
- Nhóm B có tần suất trung bình.
- Nhóm C có thể theo chu kỳ dài hơn nếu rủi ro cho phép.
- Hàng serial/batch, giá trị cao hoặc nhạy cảm có kiểm soát riêng.
- Khu vực có variance lặp lại cần tăng tần suất và điều tra root cause.
- Mọi điều chỉnh tiếp tục theo approval matrix và reconciliation.

Cycle count không chỉ để sửa số lượng. Dữ liệu variance cần được dùng để cải thiện receiving, picking, putaway, UoM, master data, đào tạo và thiết kế kho.

## 22. Bàn giao sau kỳ tồn đầu tiên

Bộ bàn giao cần có:
- Biên bản xác nhận snapshot và cutoff.
- Opening balance reconciliation.
- Count plan và danh sách người tham gia.
- Count sheets và recount evidence.
- Movement bridge.
- Variance log và root cause.
- Approval và adjustment document.
- Inventory valuation report.
- Subledger-to-GL reconciliation.
- Danh sách ngoại lệ còn mở, owner và deadline.
- Cycle count calendar.
- SOP, runbook và escalation path.
- Sign-off của warehouse, inventory accounting, finance và operations.

Không bàn giao chỉ một bảng Excel tổng hợp. Người vận hành sau dự án phải có thể truy từ số cuối kỳ tới dòng đếm, movement, chứng từ và phê duyệt.

## 23. Checklist nghiệm thu kiểm kê/chốt tồn đầu tiên

1. **Phạm vi rõ:** pháp nhân, plant, kho, bin, material và loại tồn.
2. **Ownership đúng:** hàng doanh nghiệp, hàng ký gửi, hàng khách và hàng bên thứ ba được tách.
3. **Opening balance đạt:** source key, target key, số lượng và giá trị đã đối chiếu.
4. **Không nạp trùng:** khoản mở không bị cộng thêm vào control account lần hai.
5. **Cutoff rõ:** snapshot, event time và posting time được ghi nhận.
6. **Movement kiểm soát:** freeze hoặc movement bridge đầy đủ.
7. **Đếm độc lập:** blind count và count zone có kiểm soát.
8. **UoM chính xác:** đơn vị và hệ số quy đổi đúng.
9. **Batch/serial đúng:** không thiếu hoặc trùng.
10. **Stock type đúng:** unrestricted, quality, blocked và damaged được phân biệt.
11. **Recount đạt:** dòng vượt ngưỡng được xác minh độc lập.
12. **Variance có nguyên nhân:** không write-off chỉ để ép khớp.
13. **Adjustment được duyệt:** đúng người, đúng hạn mức và đúng kỳ.
14. **Valuation đúng:** phương pháp và tài khoản theo cấu hình.
15. **Subledger/GL khớp:** tổng và chi tiết được kiểm tra.
16. **Pending movement rõ:** receipt/issue/interface chưa post có owner và kế hoạch.
17. **Báo cáo đầy đủ:** snapshot, count, variance, movement, valuation và reconciliation.
18. **Movement mở lại có điều kiện:** zone đã xác nhận và decision gate hoàn tất.
19. **Ngoại lệ có owner:** thời hạn và biện pháp xử lý được ghi.
20. **Cycle count tiếp theo:** lịch và nhóm ưu tiên đã được xác lập.
21. **Sign-off đầy đủ:** warehouse, inventory accountant, finance controller và operations.

Chu kỳ tồn kho đầu tiên đạt yêu cầu khi số đếm vật lý và số hệ thống được đưa về cùng một thời điểm, mọi movement trong cửa sổ được giải thích, chênh lệch có nguyên nhân và phê duyệt, giá trị tồn được định giá đúng, subledger khớp GL và owner vận hành ký xác nhận. Đây là baseline để doanh nghiệp duy trì cycle count và kiểm soát tồn kho sau khi dự án ERP chuyển sang vận hành thường xuyên.
