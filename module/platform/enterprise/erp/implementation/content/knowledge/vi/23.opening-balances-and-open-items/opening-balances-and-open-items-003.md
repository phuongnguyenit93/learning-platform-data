# Đơn mua, đơn bán cùng giao hoặc nhận hàng chưa hoàn tất

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt số dư đầu kỳ, khoản mục công nợ còn mở và đơn mua/đơn bán còn nghĩa vụ giao hoặc nhận hàng.
2. Xác định phạm vi và trạng thái của PO/SO tại thời điểm cut-off, kể cả các dòng đã thực hiện một phần.
3. Tính chính xác số lượng còn phải giao, nhận, lập hóa đơn hoặc xử lý; giữ quan hệ giữa chứng từ nguồn và chứng từ ERP đích.
4. Xử lý các tình huống nhận hàng chưa có hóa đơn, đã có hóa đơn nhưng chưa nhận hàng, giao hàng chưa lập hóa đơn và hóa đơn đã lập nhưng khách chưa thanh toán.
5. Thiết kế quy tắc chuyển, đóng, hủy hoặc lưu trữ chứng từ; tránh ghi nhận trùng số lượng, doanh thu, chi phí, công nợ và cam kết mua/bán.
6. Xây dựng đối soát, test case, tiêu chí nghiệm thu và phân công owner cho từng nhóm open items trong quá trình chuyển đổi ERP.

Bài thuộc chương **Dữ liệu chuyển kỳ** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm khảo sát, chuẩn hóa dữ liệu, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Đơn mua (Purchase Order – PO) và đơn bán (Sales Order – SO) có thể đã được duyệt nhưng mới nhận/giao một phần; một số lượng đã nhận có thể chưa có hóa đơn nhà cung cấp; hàng đã giao có thể chưa được lập hóa đơn bán. Nếu chỉ chuyển số dư tài chính mà bỏ trạng thái vận hành, kho và mua bán không biết phải nhận/giao phần nào. Nếu chuyển cả chứng từ cũ lẫn số dư đã ghi nhận mà không phân định, doanh nghiệp có thể ghi nhận trùng công nợ, tồn kho, doanh thu hoặc nghĩa vụ.

## 1. Phân biệt số dư đầu kỳ và giao dịch còn mở

### 1.1. Ba nhóm dữ liệu cần tách

| Nhóm | Nội dung | Ví dụ | Mục đích khi chuyển |
|---|---|---|---|
| **Số dư đầu kỳ (opening balances)** | Giá trị tổng hợp tại ngày chuyển đổi | Số dư GL, tồn kho theo giá trị, số dư AR/AP | Thiết lập vị thế tài chính ban đầu của hệ thống mới |
| **Khoản mục còn mở (open items)** | Chứng từ đã ghi nhận nhưng chưa được tất toán hoàn toàn | Hóa đơn phải thu chưa thu đủ, hóa đơn phải trả chưa thanh toán | Tiếp tục theo dõi thu/chi, tuổi nợ và đối soát |
| **Giao dịch vận hành còn mở (open operational documents)** | Chứng từ có nghĩa vụ hoặc bước xử lý chưa hoàn tất | PO chưa nhận đủ, SO chưa giao đủ, hàng đã nhận chưa có hóa đơn | Tiếp tục mua, nhận, xuất, giao và lập hóa đơn |

Ba nhóm có liên hệ nhưng không đồng nghĩa. Một PO còn 40 chiếc chưa giao là cam kết vận hành; bản thân 40 chiếc đó không mặc nhiên là khoản phải trả đã ghi nhận. Một hóa đơn nhà cung cấp đã ghi sổ nhưng chưa thanh toán là open AP item. Một lô hàng đã nhận nhưng chưa có hóa đơn có thể tạo khoản dồn tích/GR-IR theo chính sách kế toán, dù hóa đơn AP chưa xuất hiện.

### 1.2. Chuỗi chứng từ mua hàng

**Yêu cầu mua → PO → nhận hàng (GR) → hóa đơn nhà cung cấp → AP → thanh toán.**

Các trạng thái có thể tồn tại đồng thời:

- PO đã duyệt, chưa nhận hàng.
- PO đã nhận một phần, còn số lượng phải nhận.
- Hàng đã nhận và chấp nhận, hóa đơn chưa nhận.
- Hóa đơn đã nhận trước hàng hoặc hóa đơn ứng trước.
- Hóa đơn đã ghi sổ, còn phải thanh toán.
- Hàng nhận bị từ chối, trả nhà cung cấp hoặc chờ xử lý chất lượng.

### 1.3. Chuỗi chứng từ bán hàng

**Báo giá → SO → giữ hàng/soạn hàng → giao hàng (Delivery/GI) → hóa đơn bán → AR → thu tiền.**

Các trạng thái có thể tồn tại đồng thời:

- SO đã xác nhận, chưa giao.
- SO đã giao một phần, còn số lượng phải giao.
- Đã giao hàng nhưng chưa lập hóa đơn.
- Đã lập hóa đơn nhưng chưa giao đủ, nếu quy trình/hợp đồng cho phép lập hóa đơn trước.
- Hóa đơn đã ghi sổ, khách chưa thanh toán hoặc mới thanh toán một phần.
- Hàng bị khách trả lại, giao thất bại hoặc đơn bị hủy một phần.

### 1.4. Không đồng nhất trạng thái chứng từ với trạng thái thanh toán

PO có thể đóng về nhận hàng nhưng hóa đơn AP vẫn chưa thanh toán. SO có thể giao và lập hóa đơn đủ nhưng AR vẫn còn dư nợ. Vì vậy, mỗi chứng từ cần theo dõi riêng ít nhất các trục:

- **Fulfillment:** đã nhận/giao bao nhiêu, còn bao nhiêu?
- **Invoicing:** đã lập/nhận hóa đơn bao nhiêu, còn bao nhiêu?
- **Settlement:** đã thanh toán/thu bao nhiêu, còn bao nhiêu?
- **Exception:** có hàng lỗi, tranh chấp, trả hàng, giữ chứng từ hoặc phê duyệt ngoại lệ không?

Không nên chỉ có một trường trạng thái OPEN/CLOSED để đại diện tất cả các trạng thái này.

## 2. Chốt cut-off và phạm vi chuyển

### 2.1. Xác định thời điểm chốt

Trước khi trích xuất PO/SO, dự án phải thống nhất:

- Ngày và giờ cut-off, múi giờ và pháp nhân/địa điểm áp dụng.
- Chứng từ nào được coi là đã hoàn tất trước cut-off.
- Chứng từ nào còn mở và phải tiếp tục ở ERP mới.
- Có cho phép giao dịch tiếp tục ở hệ thống cũ sau snapshot không?
- Nếu có, cách ghi nhận và chuyển delta insert/update/cancel.
- Ngày ghi sổ đầu kỳ và kỳ kế toán đầu tiên của ERP mới.
- Cách xử lý giao dịch đang ở trạng thái nháp, chờ duyệt, đang soạn hàng hoặc đang vận chuyển.

Ví dụ, cut-off được đặt lúc 23:59 ngày 30/06. Một phiếu nhận hàng được xác nhận lúc 23:50 thuộc dữ liệu trước cut-off; một phiếu nhận lúc 00:10 ngày 01/07 thuộc phát sinh sau cut-off và phải theo delta hoặc quy trình vận hành đã thống nhất. Không chỉ dùng ngày trên chứng từ nếu hệ thống còn lưu thời điểm ghi nhận, thời điểm duyệt hoặc thời điểm hạch toán khác nhau.

### 2.2. Phạm vi chứng từ được chuyển

Với mỗi loại PO/SO, xác định:

| Câu hỏi | Quyết định cần ghi |
|---|---|
| Chứng từ nào đủ điều kiện? | Đã duyệt/đã xác nhận, chưa hủy, còn nghĩa vụ tại cut-off |
| Có chuyển bản nháp không? | Thường không, trừ khi có mục đích và owner cụ thể |
| Chuyển toàn bộ lịch sử hay chỉ phần còn lại? | Quyết định cách tra cứu lịch sử và tiếp tục xử lý |
| Chuyển theo đầu chứng từ hay từng dòng? | Nên quản lý trạng thái và số lượng ở cấp dòng |
| Chuyển dòng đã hoàn tất không? | Chỉ khi cần truy vết/đối soát; không tạo lại nghĩa vụ giao/nhận |
| Dòng bị hủy hoặc đóng một phần? | Giữ trạng thái, lý do, số lượng và phê duyệt |
| Có hàng trả lại/đổi hàng? | Chuyển theo chứng từ riêng và quan hệ với giao dịch gốc |
| Có giữ chỗ/tồn kho phân bổ? | Chuyển hoặc tái tạo reservation theo quy tắc đích, tránh giữ hai lần |

### 2.3. Ba cách xử lý chứng từ cũ

| Cách xử lý | Khi phù hợp | Điều kiện |
|---|---|---|
| **Chuyển tiếp chứng từ đang mở** | Cần tiếp tục nhận/giao/lập hóa đơn trên ERP mới | Có mapping trạng thái, dòng, số lượng còn lại, giá, thuế và tham chiếu |
| **Đóng ở hệ thống cũ, tạo chứng từ mới ở ERP đích** | Hệ thống đích không hỗ trợ chuyển tiếp trạng thái cũ hoặc quy trình được thiết kế lại | Có liên kết chứng từ cũ–mới, kiểm soát phần đã hoàn thành và không tạo nghĩa vụ trùng |
| **Lưu trữ để tra cứu, không vận hành tiếp** | Chứng từ đã hoàn tất hoặc chỉ cần giữ lịch sử | Không được vô tình đưa vào danh sách nhận/giao hoặc lập hóa đơn mới |

Không chuyển một chứng từ đã hoàn tất thành chứng từ mở chỉ vì muốn giữ lịch sử. Cũng không đóng chứng từ đang còn nghĩa vụ thực tế mà không có quyết định owner về cách hoàn tất phần còn lại.

## 3. Tính số lượng còn lại theo từng dòng

### 3.1. Công thức cơ bản

Với PO:

**Số lượng còn phải nhận = Số lượng đặt − Số lượng đã nhận được chấp nhận − Số lượng đã đóng/hủy hợp lệ.**

Với SO:

**Số lượng còn phải giao = Số lượng xác nhận − Số lượng đã giao hợp lệ − Số lượng đã đóng/hủy hợp lệ.**

Các công thức này là khung cơ bản. Tùy hệ thống, số lượng đã nhận/giao phải tính theo đơn vị cơ sở và cần xử lý hàng trả lại, tolerance, hàng bị từ chối và điều chỉnh. Không được trừ hàng trả lại khỏi số lượng đã nhận/giao một cách tự động nếu nghiệp vụ yêu cầu một chứng từ trả hàng riêng hoặc hàng trả không làm mở lại đơn gốc.

### 3.2. Phân biệt các đại lượng

| Đại lượng | Ý nghĩa |
|---|---|
| Ordered/Confirmed quantity | Số lượng PO/SO đã được duyệt/xác nhận |
| Received/Delivered quantity | Số lượng đã nhận/giao theo chứng từ hợp lệ |
| Accepted quantity | Số lượng đã qua kiểm tra và được chấp nhận |
| Rejected quantity | Số lượng nhận nhưng bị từ chối/chờ xử lý |
| Returned quantity | Số lượng đã trả lại theo chứng từ trả hàng |
| Cancelled/Closed quantity | Số lượng được đóng/hủy hợp lệ |
| Remaining open quantity | Phần nghĩa vụ còn phải nhận/giao theo quy tắc |
| Invoiced quantity | Số lượng đã được lập/nhận hóa đơn |
| Uninvoiced quantity | Phần đã giao/nhận nhưng chưa có hóa đơn tương ứng, theo quy tắc match |

Không mặc nhiên lấy số lượng đặt trừ số lượng đã lập hóa đơn để tính số lượng còn phải nhận/giao. Hóa đơn có thể đến trước hoặc sau giao hàng; số lượng fulfillment và invoicing là hai trạng thái riêng.

### 3.3. Ví dụ PO nhận một phần

Giả định PO-1001 có **100 chiếc**:

| Sự kiện trước cut-off | Số lượng |
|---|---:|
| Số lượng đặt đã duyệt | 100 |
| Đã nhận và chấp nhận | 60 |
| Đã đóng/hủy hợp lệ | 0 |
| Còn phải nhận | 100 − 60 − 0 = **40** |

Trong 60 chiếc đã nhận, nhà cung cấp mới xuất hóa đơn cho 50 chiếc:

- Đã nhận/chấp nhận: 60 chiếc.
- Đã match hóa đơn: 50 chiếc.
- Nhận hàng chưa có hóa đơn = 60 − 50 = **10 chiếc**.
- Còn phải nhận theo PO: **40 chiếc**.

Hai số 10 và 40 mô tả hai nghĩa vụ khác nhau: 10 chiếc đã vào kho nhưng còn chờ hóa đơn; 40 chiếc chưa được nhận. Không cộng chúng thành 50 chiếc “còn phải nhận”.

### 3.4. Ví dụ SO giao một phần

Giả định SO-2001 có **80 chiếc**:

| Sự kiện trước cut-off | Số lượng |
|---|---:|
| Số lượng đơn đã xác nhận | 80 |
| Đã giao hợp lệ | 50 |
| Đã đóng/hủy hợp lệ | 0 |
| Còn phải giao | 80 − 50 − 0 = **30** |

Trong 50 chiếc đã giao, mới lập hóa đơn 45 chiếc:

- Đã giao: 50 chiếc.
- Đã lập hóa đơn: 45 chiếc.
- Giao hàng chưa lập hóa đơn = 50 − 45 = **5 chiếc**.
- Còn phải giao theo SO: **30 chiếc**.

Không dùng số lượng đã lập hóa đơn để tính phần còn phải giao. Năm chiếc đã giao nhưng chưa lập hóa đơn cần được xử lý theo quy trình billing; 30 chiếc còn lại cần tiếp tục giao.

## 4. Xử lý các trạng thái đặc biệt

### 4.1. Nhận hàng chưa có hóa đơn (Received Not Invoiced)

Hàng đã được nhận và chấp nhận nhưng nhà cung cấp chưa gửi hóa đơn hoặc hóa đơn chưa được ghi nhận:

- Giữ tham chiếu PO, dòng PO, phiếu nhận, kho, lô/serial và số lượng.
- Đối chiếu hàng nhận với hóa đơn khi hóa đơn đến.
- Xác định có ghi nhận dồn tích/GR-IR tại cut-off hay không theo chính sách kế toán.
- Chuyển số dư tài khoản tạm/GR-IR nếu thiết kế kế toán yêu cầu; không tạo một hóa đơn AP giả để thay thế.
- Khi hóa đơn đến, match với receipt/PO và xử lý chênh lệch giá, số lượng, thuế theo quy trình.

**Ví dụ:** PO đặt 100 chiếc, đã nhận chấp nhận 60, hóa đơn đã match 50. Mười chiếc nhận chưa hóa đơn phải được theo dõi riêng; 40 chiếc còn phải nhận tiếp tục là open PO quantity.

### 4.2. Hóa đơn đến trước hàng (Invoiced Not Received)

Nhà cung cấp đã gửi hóa đơn trước khi hàng được nhận, hoặc hóa đơn ứng trước:

- Xác định đó là hóa đơn hợp lệ theo hợp đồng/quy trình hay chỉ là yêu cầu thanh toán trước.
- Giữ tham chiếu PO, invoice, điều khoản, số lượng/giá trị và điều kiện thanh toán.
- Không tự tăng tồn kho khi chưa có receipt hợp lệ.
- Xử lý khoản ứng trước, hàng mua đang đi đường hoặc tài khoản trung gian theo chính sách kế toán được duyệt.
- Khi hàng đến, match receipt với PO/invoice và giải quyết phần chênh.

Không mặc nhiên coi hóa đơn đã nhận là bằng chứng hàng đã nhập kho. Không ghi AP hoặc khoản ứng trước trùng khi chuyển cả invoice open item và giá trị trung gian từ sổ cái.

### 4.3. Giao hàng chưa lập hóa đơn (Delivered Not Invoiced)

Hàng đã giao hợp lệ nhưng hóa đơn bán chưa được lập:

- Giữ delivery/GI, khách hàng, dòng SO, địa điểm, số lượng, ngày giao và bằng chứng giao nhận.
- Xác định điều kiện ghi nhận doanh thu và lập hóa đơn theo chính sách kế toán/hợp đồng.
- Chuyển số lượng đã giao nhưng chưa bill để tiếp tục billing hoặc đối soát.
- Không đưa số lượng này vào phần còn phải giao.
- Nếu đã có bút toán doanh thu dồn tích hoặc tài khoản trung gian, chuyển/đối soát theo thiết kế kế toán.

### 4.4. Hóa đơn đã lập nhưng chưa giao đủ

Có thể phát sinh theo hợp đồng hoặc mô hình bán hàng cho phép lập hóa đơn trước khi giao đủ:

- Lưu số lượng đã lập hóa đơn và số lượng còn giao.
- Xác định hàng đã xuất kho hay chưa; không tự giảm tồn kho chỉ dựa trên hóa đơn nếu chưa có giao dịch kho.
- Theo dõi nghĩa vụ giao hàng còn lại và khoản phải trả/đã thu.
- Kiểm tra quy tắc doanh thu, nghĩa vụ thực hiện và tài khoản phù hợp với chính sách đã duyệt.

Không tự tạo thêm hóa đơn cho phần còn giao nếu phần đó đã được lập hóa đơn trước.

### 4.5. Hàng bị từ chối, trả lại hoặc giao thất bại

Phải phân biệt:

- **Received but rejected:** hàng đến nhưng chưa được chấp nhận; có thể ở khu vực kiểm tra/chờ trả.
- **Return to vendor:** đã nhận trước đó rồi mới trả lại nhà cung cấp.
- **Customer return:** khách trả hàng đã giao; cần chứng từ trả hàng/credit note theo quy trình.
- **Delivery failed:** giao không thành công; hàng có thể quay về kho hoặc tiếp tục vận chuyển.
- **Cancelled balance:** phần số lượng còn lại được hủy hợp lệ, không còn nghĩa vụ giao/nhận.

Các sự kiện này có thể tác động khác nhau đến tồn kho, công nợ, doanh thu và open quantity. Cần chuyển chứng từ gốc và chứng từ điều chỉnh liên quan; không gộp tất cả vào một con số “đã trả”.

### 4.6. Over-delivery, under-delivery và dung sai

Nếu hợp đồng cho phép nhận/giao vượt hoặc thiếu trong một ngưỡng:

- Ghi dung sai theo dòng/đơn vị/đối tượng và ngày hiệu lực.
- Phân biệt số lượng thực tế với số lượng được chấp nhận.
- Kiểm tra có cần phê duyệt khi vượt dung sai không.
- Không tự tăng số lượng PO/SO để khớp receipt/delivery.
- Đối soát phần chênh với owner và lưu lý do.

Ví dụ PO 100 chiếc cho phép over-delivery tối đa 2%. Nhận 101 chiếc có thể nằm trong dung sai nếu hợp đồng và cấu hình cho phép; nhận 103 chiếc cần xử lý ngoại lệ. Dung sai chỉ là quy tắc kiểm soát, không thay thế phê duyệt thương mại hoặc chứng từ điều chỉnh.

## 5. Thiết kế dữ liệu chuyển cho PO/SO còn mở

### 5.1. Thông tin cấp đầu chứng từ

Tối thiểu xem xét:

- Mã chứng từ nguồn và mã chứng từ đích.
- Loại chứng từ, pháp nhân, đơn vị mua/bán và tổ chức chịu trách nhiệm.
- Nhà cung cấp/khách hàng và địa điểm liên quan.
- Ngày chứng từ, ngày xác nhận, ngày hiệu lực, ngày giao/nhận dự kiến.
- Tiền tệ, tỷ giá đã khóa, điều khoản thanh toán và điều kiện giao hàng.
- Trạng thái nguồn tại cut-off và trạng thái đích sau chuyển.
- Người tạo, người duyệt, tham chiếu hợp đồng/dự án và lý do giữ.
- Phiên bản mapping, batch ID, snapshot và nguồn dữ liệu.

### 5.2. Thông tin cấp dòng

Mỗi dòng nên giữ:

- Mã dòng nguồn, mã hàng/dịch vụ và mô tả.
- Đơn vị tính nguồn, đơn vị cơ sở, hệ số quy đổi.
- Số lượng đặt/xác nhận.
- Số lượng đã nhận/giao, được chấp nhận, bị từ chối, trả lại và đã đóng.
- Số lượng còn phải nhận/giao.
- Số lượng đã lập/nhận hóa đơn và số lượng chưa hóa đơn.
- Đơn giá, chiết khấu, thuế/phí và giá trị còn lại theo quy tắc.
- Kho/địa điểm, lô/serial, lịch giao/nhận và tài khoản phân bổ nếu có.
- Trạng thái dòng, lý do đóng/giữ và tham chiếu các chứng từ liên quan.

Không chỉ chuyển số lượng còn lại mà bỏ mất số lượng đã thực hiện. ERP đích cần biết phần nào đã hoàn tất để không nhận/giao hoặc lập hóa đơn lại.

### 5.3. Quan hệ chứng từ

Giữ các liên kết:

**PO line → Goods Receipt line → Supplier Invoice line → AP open item → Payment.**

**SO line → Delivery/GI line → Sales Invoice line → AR open item → Receipt.**

Nếu hệ thống mới không thể giữ nguyên mã chứng từ cũ, tạo bảng cross-reference với:

- Mã hệ thống nguồn, loại chứng từ và dòng.
- Mã hệ thống đích và dòng.
- Migration batch/run ID.
- Trạng thái chuyển đổi và thời điểm.
- Tham chiếu tới chứng từ receipt/delivery/invoice đã chuyển.

Liên kết phải cho phép người dùng truy vết từ ERP mới về chứng từ cũ và ngược lại, đồng thời ngăn một chứng từ nguồn được nạp hai lần.

### 5.4. Đơn vị tính và giá trị

Trước khi chuyển số lượng:

- Xác định đơn vị gốc và đơn vị đích.
- Kiểm tra hệ số quy đổi và độ chính xác.
- Không làm tròn từng dòng theo cách khiến tổng số lượng lệch.
- Giữ giá/tiền tệ/tỷ giá theo hợp đồng và ngày chốt.
- Tách giá trị hàng chưa nhận, hàng đã nhận chưa hóa đơn, invoice đã ghi nhận và số tiền đã thanh toán.
- Xác định phần thuế/phí nào thuộc chứng từ, phần nào thuộc bút toán kế toán.

Nếu PO ghi 10 thùng, mỗi thùng 12 chiếc, ERP đích quản lý theo chiếc thì số lượng còn lại phải quy đổi nhất quán; không chuyển 10 thùng thành 10 chiếc.

## 6. Tránh ghi nhận trùng với opening balances và open AP/AR

### 6.1. Nguyên tắc không ghi nhận hai lần

Một giao dịch có thể xuất hiện ở nhiều lớp:

- PO/SO còn mở để theo dõi nghĩa vụ.
- Receipt/delivery đã thực hiện một phần.
- AP/AR invoice đã ghi sổ.
- GL có số dư công nợ, GR/IR, hàng tồn kho, doanh thu hoặc tài khoản trung gian.

Khi chuyển, phải xác định hệ thống đích sẽ tiếp tục theo dõi ở lớp nào và số dư tài chính được tạo từ đâu. Không vừa nạp invoice open item, vừa nạp lại cùng số dư AP/AR như một bút toán tổng hợp không có clearing/mapping tương ứng.

### 6.2. Ma trận xử lý tham khảo

| Tình huống tại cut-off | Dữ liệu vận hành | Dữ liệu tài chính cần xem xét | Rủi ro double count |
|---|---|---|---|
| PO chưa nhận, chưa hóa đơn | Chuyển PO open quantity | Thường chưa có AP; cam kết mua có thể nằm trong báo cáo commitment | Ghi nhận AP/GR-IR như đã nhận hàng |
| Đã nhận hàng, chưa hóa đơn | Chuyển receipt và received-not-invoiced | Có thể có GR/IR/accrual theo chính sách | Nạp cả GR/IR opening balance và tạo receipt mới làm tăng tồn/GR-IR lần nữa |
| Hóa đơn đã ghi sổ, chưa thanh toán | Chuyển AP open item và tham chiếu invoice | AP opening/open item theo thiết kế sổ cái | Nạp AP item rồi cộng thêm cùng khoản vào GL lần thứ hai |
| SO chưa giao, chưa hóa đơn | Chuyển SO open quantity/reservation theo chính sách | Thường chưa có AR; commitment doanh thu không đồng nghĩa doanh thu đã ghi nhận | Tạo AR/doanh thu trước khi có căn cứ |
| Đã giao, chưa hóa đơn | Chuyển delivery và delivered-not-invoiced | Có thể có doanh thu dồn tích/tài khoản trung gian theo chính sách | Giao lại hàng hoặc ghi nhận doanh thu hai lần |
| Hóa đơn bán đã ghi sổ, chưa thu | Chuyển AR open item và invoice reference | AR opening/open item theo thiết kế | Nạp AR item và bút toán AR tổng trùng nhau |

“Thường” và “có thể” trong bảng phụ thuộc chính sách kế toán, mô hình ERP và thời điểm ghi nhận. Finance phải quyết định tài khoản, thời điểm và cách chuyển số dư; đội migration không tự suy luận bút toán chỉ từ trạng thái PO/SO.

### 6.3. PO commitment không phải AP

Giá trị PO chưa nhận thường là cam kết mua hàng, không tự động là khoản phải trả nhà cung cấp. Khi hàng đã nhận, doanh nghiệp có thể ghi nhận tồn kho/chi phí và khoản tạm tính chờ hóa đơn theo chính sách. Khi invoice được ghi nhận, AP phát sinh theo quy trình. Phải tách:

- Giá trị PO còn mở.
- Giá trị hàng đã nhận.
- Giá trị hàng nhận chưa hóa đơn.
- Giá trị invoice đã ghi nhận.
- AP còn phải trả.
- Tiền đã thanh toán/ứng trước.

Không cộng tổng giá trị PO vào AP chỉ vì PO chưa đóng.

### 6.4. SO commitment không phải doanh thu/AR

Giá trị SO chưa giao thường là cam kết bán, không tự động là doanh thu hoặc AR. Khi giao hàng hoặc hoàn thành nghĩa vụ theo điều kiện hợp đồng/chính sách, doanh thu và hóa đơn được xử lý theo quy định áp dụng. Phải tách:

- Giá trị SO còn mở.
- Giá trị hàng đã giao.
- Giá trị giao chưa hóa đơn.
- Giá trị invoice đã ghi nhận.
- AR còn phải thu.
- Tiền khách đã trả/đặt cọc.

Không tạo AR hoặc doanh thu cho phần SO chưa giao chỉ để làm cho số dư tổng bằng giá trị đơn.

## 7. Quy trình migration từng bước

### Bước 1 — Lập inventory và phân loại trạng thái

Trích danh sách PO/SO theo pháp nhân, nhà cung cấp/khách hàng, trạng thái, ngày, dòng và số lượng. Phân loại:

- Chưa thực hiện.
- Thực hiện một phần.
- Đã hoàn tất nhưng còn hóa đơn/thanh toán.
- Nhận/giao chưa hóa đơn.
- Hóa đơn trước nhận/giao.
- Bị giữ, tranh chấp, trả hàng hoặc chờ phê duyệt.
- Đã hủy/đóng.

### Bước 2 — Chốt nguồn và cut-off

Chọn snapshot, freeze hoặc watermark; xác định các giao dịch phát sinh sau thời điểm đó. Kiểm tra các batch chưa hoàn tất, receipt/delivery đang chờ xác nhận, invoice đang ở trạng thái nháp và giao dịch đang vận chuyển.

### Bước 3 — Làm sạch và mapping

Mapping mã nhà cung cấp/khách hàng, hàng hóa, kho, đơn vị tính, tiền tệ, thuế, điều khoản, trạng thái và mã chứng từ. Xử lý các trường hợp:

- Đối tượng nguồn không có master tương ứng ở đích.
- Mã hàng hoặc đơn vị không còn hoạt động.
- Dòng PO/SO bị trùng hoặc có tham chiếu sai.
- Số lượng đã nhận/giao vượt số lượng đặt/xác nhận.
- Hóa đơn không match được receipt/delivery.
- Dòng bị hủy nhưng còn reservation hoặc số dư.

### Bước 4 — Tính lại open quantity và open value

Tính theo dòng, theo đơn vị cơ sở và theo quy tắc trạng thái đã duyệt. Lưu các đại lượng thành phần để có thể giải thích kết quả; không chỉ lưu một số còn lại do script tính.

### Bước 5 — Chuyển chứng từ và tham chiếu

Nạp master/reference data trước; sau đó nạp PO/SO và chứng từ đã thực hiện một phần theo thứ tự dependency. Tạo cross-reference và kiểm tra batch ID/idempotency. Tùy thiết kế, receipt/delivery lịch sử có thể được chuyển dưới dạng tham chiếu lịch sử, còn phần nghĩa vụ mở được chuyển thành dòng tiếp tục thực hiện.

### Bước 6 — Chuyển open AP/AR và số dư liên quan

Finance xác định cách chuyển invoice chưa thanh toán, receipt-not-invoiced, delivered-not-invoiced, khoản ứng trước, GR/IR và các tài khoản trung gian. Đối chiếu với GL opening balances để mỗi giá trị chỉ được ghi nhận một lần.

### Bước 7 — Đối soát và test quy trình

So sánh số lượng, giá trị, trạng thái, quan hệ và tổng open items giữa nguồn và đích. Chạy thử các bước tiếp theo: nhận hàng phần còn lại, giao hàng phần còn lại, lập hóa đơn phần chưa bill, thanh toán/thu tiền và đóng đơn.

### Bước 8 — Owner sign-off và mở vận hành

Owner mua hàng/bán hàng xác nhận nghĩa vụ còn lại; warehouse xác nhận tồn/receipt/delivery; finance xác nhận AP/AR/GR-IR/GL; IT xác nhận tích hợp, quyền và log. Chỉ mở quy trình khi các tiêu chí bắt buộc đạt hoặc ngoại lệ đã được cấp có thẩm quyền chấp nhận.

## 8. Ví dụ tổng hợp PO và SO tại cut-off

### 8.1. Purchase Order

Giả định PO-1001 có 100 chiếc, đơn giá **200.000 đồng/chiếc**:

| Thành phần | Số lượng | Giá trị tham khảo |
|---|---:|---:|
| PO đã duyệt | 100 | 20.000.000 đồng |
| Đã nhận và chấp nhận | 60 | 12.000.000 đồng |
| Trong đó đã match hóa đơn | 50 | 10.000.000 đồng |
| Nhận chưa hóa đơn | 10 | 2.000.000 đồng |
| Còn phải nhận | 40 | 8.000.000 đồng |

Kiểm tra:

- 60 đã nhận + 40 còn phải nhận = 100 đã duyệt.
- 50 đã match hóa đơn + 10 nhận chưa hóa đơn = 60 đã nhận.
- Giá trị 8.000.000 đồng của 40 chiếc chưa nhận là giá trị PO còn mở, không mặc nhiên là AP.
- Giá trị 2.000.000 đồng của 10 chiếc nhận chưa hóa đơn cần được Finance xem xét với GR/IR/accrual; không tạo thêm receipt ở ERP mới nếu receipt đã được chuyển.

### 8.2. Sales Order

Giả định SO-2001 có 80 chiếc, đơn giá **300.000 đồng/chiếc**:

| Thành phần | Số lượng | Giá trị tham khảo |
|---|---:|---:|
| SO đã xác nhận | 80 | 24.000.000 đồng |
| Đã giao hợp lệ | 50 | 15.000.000 đồng |
| Trong đó đã lập hóa đơn | 45 | 13.500.000 đồng |
| Giao chưa hóa đơn | 5 | 1.500.000 đồng |
| Còn phải giao | 30 | 9.000.000 đồng |

Kiểm tra:

- 50 đã giao + 30 còn phải giao = 80 đã xác nhận.
- 45 đã lập hóa đơn + 5 giao chưa hóa đơn = 50 đã giao.
- Giá trị 9.000.000 đồng của 30 chiếc chưa giao là giá trị SO còn mở, không mặc nhiên là doanh thu/AR.
- Giá trị 1.500.000 đồng của 5 chiếc giao chưa hóa đơn cần được xử lý billing và kế toán theo chính sách; không giao hàng lại.

Các giá trị trên chỉ là số học minh họa, chưa xét thuế, chiết khấu, phí, trả hàng hoặc tỷ giá. Khi triển khai, phải đối chiếu với số tiền thực tế của từng chứng từ.

## 9. Kiểm thử và tiêu chí nghiệm thu

### 9.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **OI-01** | PO chưa nhận hàng | Chuyển đúng số lượng open; không tạo AP |
| **OI-02** | PO nhận một phần | Đã nhận + còn nhận + đóng/hủy = số lượng đặt theo quy tắc |
| **OI-03** | Nhận hàng chưa hóa đơn | Giữ receipt và trạng thái uninvoiced; xử lý GR/IR theo Finance |
| **OI-04** | Hóa đơn đến trước hàng | Không tăng tồn kho; giữ invoice/advance state đúng |
| **OI-05** | SO chưa giao | Chuyển đúng open quantity; không tạo doanh thu/AR chỉ từ SO |
| **OI-06** | SO giao một phần | Đã giao + còn giao + đóng/hủy = số lượng xác nhận |
| **OI-07** | Giao chưa hóa đơn | Giữ delivery và billable quantity; không giao lại |
| **OI-08** | Hóa đơn trước giao | Không tạo delivery/GI giả; theo dõi nghĩa vụ giao |
| **OI-09** | Hàng bị từ chối | Phân biệt rejected với accepted và open quantity |
| **OI-10** | Trả hàng sau nhận/giao | Có chứng từ trả và xử lý tồn/công nợ riêng |
| **OI-11** | Dòng hủy một phần | Phần hủy có lý do/duyệt; không còn open quantity sai |
| **OI-12** | Vượt dung sai nhận/giao | Chặn hoặc chuyển phê duyệt theo policy |
| **OI-13** | Quy đổi thùng sang chiếc | Số lượng cơ sở và open quantity không lệch |
| **OI-14** | PO/SO có nhiều lịch giao | Chuyển đúng schedule và ngày dự kiến còn lại |
| **OI-15** | Nạp lại cùng batch | Không tạo chứng từ/receipt/delivery trùng |
| **OI-16** | Invoice open item cùng GL opening | AP/AR và GL không bị ghi nhận hai lần |
| **OI-17** | Chứng từ nguồn đã hoàn tất | Chỉ lưu lịch sử; không tái mở nghĩa vụ |
| **OI-18** | Chứng từ bị giữ/tranh chấp | Giữ trạng thái và owner xử lý, không tự release |
| **OI-19** | Delta có thay đổi số lượng sau snapshot | Cập nhật đúng version, không ghi đè bản mới bằng dữ liệu cũ |
| **OI-20** | Tiếp tục nhận/giao trên ERP mới | Quy trình tiếp tục đúng phần còn lại và kết thúc đúng trạng thái |

### 9.2. Tiêu chí nghiệm thu định lượng

Ví dụ các tiêu chí có thể dùng:

- 100% PO/SO trong phạm vi có mã nguồn, mã đích và trạng thái chuyển đổi.
- 100% dòng open có số lượng đặt/xác nhận, đã nhận/giao, đóng/hủy và còn lại được giải thích.
- Không có open quantity âm hoặc vượt số lượng hợp lệ ngoài ngoại lệ đã duyệt.
- 100% receipt/delivery đã thực hiện có liên kết tới PO/SO hoặc exception được phê duyệt.
- Tổng số lượng và giá trị theo chứng từ/pháp nhân/tiền tệ đối chiếu với nguồn tại cùng cut-off.
- 100% invoice open items được liên kết đúng AP/AR và không bị nạp trùng với GL.
- Các trường hợp nhận/giao chưa hóa đơn có owner, số lượng/giá trị và cách xử lý kế toán được duyệt.
- Các giao dịch còn mở chạy được bước tiếp theo trên ERP mới trong SIT/UAT.

Các tỷ lệ và ngưỡng phải được owner phê duyệt theo rủi ro. Với dữ liệu tài chính hoặc giao dịch ngày đầu, có thể yêu cầu không có sai lệch chưa xử lý; không áp dụng một tỷ lệ dung sai chung cho mọi miền.

### 9.3. Bằng chứng nghiệm thu

Hồ sơ nên gồm:

- Snapshot/cut-off ID, migration run ID và phiên bản mapping/script.
- Danh sách PO/SO và dòng được chuyển, loại trừ, đóng hoặc lưu trữ.
- Báo cáo số lượng đặt/xác nhận, đã nhận/giao, invoiced, canceled và open.
- Báo cáo received-not-invoiced và delivered-not-invoiced.
- Bảng liên kết chứng từ nguồn–đích.
- Báo cáo AP/AR, GR/IR và GL reconciliation.
- Exception register, owner, quyết định và hạn xử lý.
- Kết quả test tiếp tục nhận/giao/lập hóa đơn/thanh toán.
- Chữ ký của process owner, warehouse và finance theo phạm vi.

## 10. Phân công trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| **Procurement Owner** | Xác nhận PO còn mở, số lượng nhận, phần hủy, điều khoản và nghĩa vụ mua |
| **Sales Owner** | Xác nhận SO còn mở, số lượng giao, phần hủy và nghĩa vụ bán |
| **Warehouse/Inventory Owner** | Xác nhận receipt, delivery, lot/serial, tồn và trạng thái hàng |
| **AP/AR Owner** | Xác nhận hóa đơn, khoản thu/chi, open items và đối chiếu công nợ |
| **Finance Controller/Chief Accountant** | Phê duyệt số dư đầu kỳ, GR/IR, accrual, doanh thu/cost treatment và GL reconciliation |
| **Data Steward** | Làm sạch, mapping, duplicate/exception và chất lượng dữ liệu |
| **Migration Lead/ETL** | Lập lịch, chạy extract/transform/load, log, batch và báo cáo |
| **IT/Integration** | Mapping trạng thái, API, quyền, idempotency và đối soát hệ thống |
| **Cutover Manager/PM** | Điều phối freeze, delta, checkpoint, go/no-go và truyền thông |

Người chạy job không tự quyết định một dòng PO/SO có còn nghĩa vụ hay không. Owner nghiệp vụ phải xác nhận trạng thái; Finance quyết định cách xử lý giá trị kế toán; kỹ thuật thực thi theo mapping đã duyệt.

## 11. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ chuyển số dư GL, bỏ PO/SO còn mở | Kho/mua/bán không biết phần cần nhận/giao | Chuyển open operational documents theo dòng |
| Chuyển toàn bộ PO/SO cũ thành open | Nhận/giao lại phần đã hoàn tất | Tính open quantity theo receipt/delivery và đóng/hủy |
| Lấy ordered quantity trừ invoiced quantity | Sai phần còn phải nhận/giao khi invoice lệch thời điểm fulfillment | Theo dõi fulfillment và invoicing riêng |
| Coi PO còn mở là AP | Tăng công nợ phải trả sai | Phân biệt commitment, GR/IR và invoice AP |
| Coi SO còn mở là doanh thu/AR | Ghi nhận doanh thu hoặc phải thu trước căn cứ | Phân biệt commitment bán, delivery, invoice và AR |
| Chuyển receipt/delivery rồi nạp lại cùng chứng từ | Tăng tồn kho hoặc xuất kho hai lần | Cross-reference, batch ID và idempotency |
| Không chuyển lịch giao/nhận | Mất cam kết ngày và số lượng theo đợt | Chuyển schedule và remaining schedule |
| Gộp hàng lỗi vào hàng đã nhận | Sai tồn khả dụng và công nợ | Tách accepted, rejected, returned và quarantine |
| Nạp invoice open item và GL balance trùng nhau | AP/AR hoặc GR/IR bị nhân đôi | Finance xác định nguồn số dư và clearing mapping |
| Không quản lý delta sau snapshot | Bỏ sót thay đổi/hủy hoặc tạo trùng | Watermark, version, insert/update/tombstone |

## 12. Bài tập thực hành và tự đối chiếu

### Bài 1 — Tính phần PO còn mở

PO đặt **200 chiếc**. Trước cut-off, đã nhận và chấp nhận 120 chiếc; 10 chiếc bị từ chối và đang chờ quyết định; 20 chiếc đã được hủy hợp lệ. Không có dung sai over-delivery.

**Yêu cầu:** Tính số lượng còn phải nhận và nêu cách xử lý 10 chiếc bị từ chối.

**Tự đối chiếu:** Nếu 10 chiếc bị từ chối chưa được chấp nhận và chưa có quyết định hủy/đóng, số lượng đã nhận được chấp nhận là 120, số lượng đóng/hủy hợp lệ là 20. Open quantity theo nghĩa vụ PO còn lại là 200 − 120 − 20 = **60 chiếc**. Mười chiếc bị từ chối phải được giữ ở trạng thái exception/quarantine và xử lý theo quyết định nhận lại, thay thế hoặc hủy; không tính chúng là hàng đã chấp nhận.

### Bài 2 — Phân biệt received-not-invoiced

PO có 100 chiếc, đã nhận 60 chiếc, nhà cung cấp đã xuất hóa đơn match 45 chiếc. Giá tham khảo 150.000 đồng/chiếc. Không có trả hàng.

**Yêu cầu:** Tính số lượng còn phải nhận, số lượng nhận chưa hóa đơn và giá trị tham khảo của từng phần.

**Tự đối chiếu:** Còn phải nhận = 100 − 60 = **40 chiếc**, giá trị tham khảo **6.000.000 đồng**. Nhận chưa hóa đơn = 60 − 45 = **15 chiếc**, giá trị tham khảo **2.250.000 đồng**. Hai phần có trạng thái khác nhau; Finance quyết định xử lý GR/IR/accrual cho 15 chiếc, không tạo receipt mới.

### Bài 3 — Phân biệt delivered-not-invoiced

SO có 120 chiếc, đã giao 75 chiếc, đã lập hóa đơn 70 chiếc. Giá bán tham khảo 250.000 đồng/chiếc. Không có trả hàng hoặc hủy.

**Yêu cầu:** Tính số lượng còn giao, số lượng giao chưa hóa đơn và giá trị tham khảo.

**Tự đối chiếu:** Còn giao = 120 − 75 = **45 chiếc**, giá trị tham khảo **11.250.000 đồng**. Giao chưa hóa đơn = 75 − 70 = **5 chiếc**, giá trị tham khảo **1.250.000 đồng**. Không giao lại 5 chiếc đã giao; xử lý billing và kế toán theo chính sách.

### Bài 4 — Tránh double count

Một hóa đơn nhà cung cấp chưa thanh toán có giá trị 18.000.000 đồng. Nhóm migration dự kiến nạp hóa đơn đó thành AP open item, đồng thời nạp thêm số dư AP tổng hợp từ trial balance có chứa chính hóa đơn này.

**Yêu cầu:** Rủi ro là gì và cần thống nhất cách chuyển nào?

**Tự đối chiếu:** Có nguy cơ ghi nhận AP hai lần. Finance phải chọn thiết kế: chuyển chi tiết open items và tạo/đối soát GL tương ứng theo cơ chế hệ thống; hoặc chuyển số dư tổng hợp cùng bảng chi tiết phục vụ theo dõi nhưng không tạo bút toán AP lần hai. Cần đối chiếu tổng AP subledger với GL và xác nhận từng invoice chỉ được ghi nhận một lần.

### Bài 5 — Delta sau cut-off

Snapshot PO cho thấy còn 40 chiếc phải nhận. Sau snapshot, hệ thống cũ ghi nhận thêm receipt 12 chiếc và hủy hợp lệ 3 chiếc trước khi đóng nguồn.

**Yêu cầu:** Số lượng còn phải nhận sau delta là bao nhiêu? Cần kiểm tra gì trước khi nạp?

**Tự đối chiếu:** Open quantity sau delta = 40 − 12 − 3 = **25 chiếc**. Cần xác minh receipt 12 chiếc đã được chấp nhận, hủy 3 chiếc có phê duyệt và không trùng batch, phiên bản PO không bị thay đổi ngoài phạm vi, chứng từ receipt/hủy được liên kết và ERP đích chưa nhận các sự kiện này trước đó.

## Ghi nhớ

Đơn mua và đơn bán còn mở phải được chuyển theo **nghĩa vụ còn lại ở cấp dòng**, đồng thời giữ lịch sử phần đã nhận/giao, hóa đơn, trả hàng, đóng/hủy và quan hệ chứng từ. Fulfillment, invoicing và settlement là ba trạng thái riêng. Nhận hàng chưa hóa đơn, hóa đơn trước hàng, giao hàng chưa hóa đơn và hóa đơn trước giao cần được phân loại rõ để tiếp tục đúng quy trình và xử lý kế toán theo quyết định Finance. PO/SO còn mở không tự động là AP/AR hoặc doanh thu; phải đối soát với opening balances và open invoice items để tránh ghi nhận hai lần. Mỗi dòng chuyển cần có owner, cut-off, mapping, open quantity, giá trị, exception, test và sign-off. **Chỉ mở vận hành khi ERP mới tiếp tục đúng phần nghĩa vụ còn lại và số dư tài chính đã được đối soát.**
