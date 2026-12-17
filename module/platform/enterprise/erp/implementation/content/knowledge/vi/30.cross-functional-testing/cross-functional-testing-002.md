# Nhu cầu mua đến nhận hàng, hóa đơn, thanh toán và đối chiếu

## 1. Mục tiêu và bối cảnh kiểm thử liên phòng ban

Quy trình Procure-to-Pay (P2P) bắt đầu khi một bộ phận phát sinh nhu cầu mua và kết thúc khi nghĩa vụ với nhà cung cấp được thanh toán, đối chiếu với sao kê ngân hàng và phản ánh đúng trên sổ cái. Trong ERP, đây không phải một chức năng đơn lẻ của phòng mua hàng. Một giao dịch có thể đi qua bộ phận yêu cầu, mua hàng, quản lý nhà cung cấp, kho, chất lượng, kế toán phải trả (AP), ngân quỹ (Treasury), ngân hàng, kế toán tổng hợp (GL) và bộ phận kiểm soát.

**Kiểm thử liên phòng ban (Cross-functional Testing)** xác minh dữ liệu và trạng thái được chuyển đúng qua các vai trò, module và hệ thống trong một quy trình end-to-end. Một PO được tạo thành công chưa chứng minh hàng đã nhận đúng; một GR được ghi nhận chưa chứng minh hóa đơn được đối chiếu; một invoice được duyệt chưa chứng minh ngân hàng đã ghi nợ; một ACK nhận tệp chưa chứng minh từng lệnh thanh toán thành công.

Bài học thuộc chương **Kiểm thử liên phòng ban** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, bài kiểm thử phải chứng minh được luồng nghiệp vụ, tích hợp, phân quyền, dữ liệu, hạch toán, ngoại lệ và khả năng đối soát trước khi nghiệm thu.

Sau bài học, người học có thể:
- Xác định phạm vi, vai trò và điểm bàn giao của quy trình P2P.
- Thiết kế dữ liệu và test case liên kết PR, PO, GR, invoice, payment, bank statement và GL.
- Kiểm tra các điều kiện master data, phê duyệt, nhận hàng, chất lượng, hóa đơn và thanh toán.
- Phân biệt khóa nhà cung cấp, khóa thanh toán và khóa riêng từng hóa đơn.
- Xử lý giao hàng từng phần, hóa đơn trùng, sai lệch số lượng, thay đổi thông tin ngân hàng và phản hồi ngân hàng không đầy đủ.
- Đối chiếu số lượng, giá trị, công nợ, dòng tiền và chi phí mua hàng.
- Kiểm tra idempotency, thứ tự thông điệp, retry và bằng chứng audit.
- Tổ chức SIT, end-to-end test, UAT và sign-off theo từng phòng ban.

**Phạm vi:** tình huống chính sử dụng nhánh mua hàng TM-08, công ty TM01, kho K01, tháng 06/2026, giờ Việt Nam, VND. Các mã và số liệu được dùng là dữ liệu mô phỏng. Các nhánh thử độc lập được ghi rõ; không cộng dồn chúng vào số liệu của luồng chính. Thuế, chiết khấu và chênh lệch tỷ giá của ca chính bằng 0.

## 2. Ranh giới quy trình P2P và các bên tham gia

### 2.1. Chuỗi nghiệp vụ

Một luồng P2P tham khảo:

~~~text
Nhu cầu mua
   |
   v
PR -> Kiểm tra ngân sách / phê duyệt
   |
   v
Supplier & Material validation
   |
   v
PO -> Gửi nhà cung cấp
   |
   v
Nhận hàng (GR) -> Kiểm đếm / Quality
   |
   v
Invoice nhận từ nhà cung cấp
   |
   v
Three-way match: PO - GR - Invoice
   |
   v
AP posting / Payment proposal
   |
   v
Maker-checker approval
   |
   v
Payment instruction -> Ngân hàng
   |
   v
Bank statement -> Match / AP clearing
   |
   v
GL reconciliation / Close
~~~

Mỗi bước có dữ liệu đầu vào, trạng thái, người chịu trách nhiệm và bằng chứng riêng. Các hệ thống tích hợp có thể gồm HR/identity, supplier portal, EDI/email/e-invoice, WMS, QMS, ngân hàng, DMS và nền tảng báo cáo.

### 2.2. Vai trò liên phòng ban

| Vai trò | Trách nhiệm | Bằng chứng cần có |
|---|---|---|
| Bộ phận yêu cầu | Nêu nhu cầu, số lượng, thời điểm, nơi nhận | PR và lý do mua |
| Trưởng bộ phận/người duyệt | Duyệt nhu cầu, ngân sách và thẩm quyền | Approval record |
| Mua hàng | Chọn supplier, tạo PO, theo dõi giao hàng | Supplier evaluation, PO, change history |
| Supplier master/data owner | Xác minh hồ sơ và thông tin thanh toán | Master approval, verification evidence |
| Kho | Nhận, đếm, ghi GR, quản lý vị trí/kiện | GR, HU, location, scan event |
| Chất lượng (QA/QC) | Kiểm tra và disposition hàng | Inspection lot, release/hold |
| Kế toán AP | Nhận invoice, match, ghi nhận công nợ | Invoice, match result, AP document |
| Treasury | Lập payment run, quản lý ngân hàng | Payment proposal, approval, instruction |
| Bank integration owner | Gửi lệnh, nhận phản hồi và sao kê | File/batch/line references, logs |
| Kế toán GL/Controller | Đối chiếu subledger, bank và GL | Reconciliation, journal, sign-off |
| Security/Internal Control | Kiểm soát quyền, SoD và thay đổi nhạy cảm | Access log, SoD result, audit |

### 2.3. Các điểm bàn giao dễ phát sinh lỗi

- PR được duyệt nhưng chưa có ngân sách hoặc supplier phù hợp.
- Supplier master đã đổi nhưng PO đang mở vẫn tham chiếu dữ liệu cũ.
- PO đã phát hành nhưng kho nhận hàng không đúng plant/location.
- GR đã ghi nhưng invoice chưa đến hoặc đến trước khi có receipt.
- Invoice khớp tổng tiền nhưng sai quantity, supplier hoặc reference.
- AP đã ghi nhận nhưng payment block chưa được gỡ đúng thẩm quyền.
- Payment file được nhận nhưng lệnh riêng chưa có kết quả.
- Sao kê đã ghi nợ nhưng chưa match đúng invoice.
- GL cân tổng thể nhưng subledger hoặc vendor balance sai.

Kiểm thử phải theo dõi cùng một business reference xuyên suốt các bước để xác định lỗi nằm ở nơi tạo dữ liệu, nơi chuyển dữ liệu hay nơi tiêu thụ dữ liệu.

## 3. Phân biệt các chứng từ và trạng thái chính

| Đối tượng | Ý nghĩa | Trạng thái/điểm kiểm tra |
|---|---|---|
| PR (Purchase Requisition) | Yêu cầu mua nội bộ | Draft, submitted, approved, rejected |
| PO (Purchase Order) | Cam kết mua với supplier | Draft, approved, sent, partially received, completed |
| GR (Goods Receipt) | Ghi nhận hàng thực nhận | Partial, complete, reversed, quality hold |
| Inspection | Kết quả kiểm tra chất lượng | Pending, accepted, rejected, conditional |
| Supplier Invoice | Yêu cầu thanh toán từ supplier | Received, matched, blocked, posted |
| AP Open Item | Nghĩa vụ phải trả | Open, partially cleared, cleared, blocked |
| Payment Proposal/Run | Tập hợp khoản dự kiến trả | Proposed, validated, approved, submitted |
| Payment Instruction | Một lệnh trả tiền cụ thể | Submitted, unknown, rejected, processed |
| Bank Statement Line | Dòng ghi nợ/ghi có thực tế | Imported, unmatched, matched, posted |
| Clearing Document | Chứng từ tất toán công nợ | Partial/full clearing, reversed |
| GL Journal | Bút toán sổ cái | Draft, posted, reversed |

Không đồng nhất PO với invoice, GR với invoice, hoặc ACK ngân hàng với bank debit. Mỗi đối tượng là một sự kiện khác nhau và có thể được tạo ở thời điểm khác nhau.

## 4. Chiến lược kiểm thử P2P liên phòng ban

### 4.1. Các lớp kiểm thử

- **Unit/configuration:** kiểm tra approval rule, tolerance, account determination, UOM conversion và validation.
- **SIT:** kiểm tra trao đổi dữ liệu giữa ERP, supplier channel, WMS/QMS, bank gateway và GL.
- **End-to-end:** chạy từ PR đến bank statement/clearing trên cùng một bộ reference.
- **UAT:** người dùng mua hàng, kho, AP, Treasury và Controller xác nhận quy trình đáp ứng công việc.
- **Regression:** chạy lại các luồng chuẩn sau khi sửa mapping, workflow hoặc interface.
- **Migration rehearsal:** kiểm tra supplier, open PO, GR chưa invoice, AP open item và bank references được chuyển đúng.
- **Security/SoD:** kiểm tra ai được tạo, sửa, duyệt, gửi và đối chiếu.

### 4.2. Phạm vi test theo rủi ro

Ưu tiên kiểm thử:
1. Supplier identity và beneficiary có đúng không.
2. PO có đúng supplier, item, quantity, price, site và approval không.
3. Hàng thực nhận có đúng PO, lô, kiện và vị trí không.
4. Invoice có match đúng PO và GR không.
5. Duplicate và quantity/price variance có bị phát hiện không.
6. Payment block và quyền duyệt có được thực thi không.
7. Bank instruction có được theo dõi theo từng dòng không.
8. Statement duplicate/retry có tạo ghi nợ kép không.
9. AP, inventory/landed cost và GL có đối chiếu được không.
10. Các trạng thái ngoại lệ có owner và cách phục hồi không.

### 4.3. Test data và nguyên tắc cô lập

Mỗi test run cần có:
- Dataset ID, environment, run ID và thời điểm.
- Supplier/material/organization fixture.
- PR/PO/GR/invoice/payment references.
- Trạng thái và ngày hiệu lực.
- Expected quantity/value.
- Integration message/correlation ID.
- User role và approval record.
- Control total trước/sau.
- Setup/reset/teardown procedure.

Các nhánh thử độc lập phải reset dữ liệu sau mỗi lần chạy. Không dùng kết quả của một nhánh giữ khóa supplier để kết luận nhánh invoice-only hold, vì hai điều kiện kiểm soát khác nhau.

## 5. Dữ liệu nền và dependency cho TM-08

### 5.1. Phạm vi tổ chức và giả định

- Công ty: **TM01**.
- Kho: **K01**.
- Kỳ: tháng 06/2026.
- Múi giờ: Việt Nam.
- Tiền tệ: VND.
- Hàng: **HH-08**, đơn vị chiếc.
- Tồn đầu, phải thu và phải trả đầu kỳ của ca chính: 0.
- Giá mua: 100.000 đồng/chiếc.
- Thuế, chiết khấu và chênh lệch tỷ giá: 0.
- Hàng nhận trong ca chính đều đạt chất lượng.
- Cước mua phân bổ theo số lượng cho toàn bộ 100 chiếc, kể cả phần đã bán.
- Cước giao hàng cho khách được hạch toán riêng, không cộng vào giá nhập.

### 5.2. Supplier master

| Mã | Đặc điểm | Quy tắc kiểm thử |
|---|---|---|
| NCC-08 | Mã đăng ký mẫu DK08, tài khoản thử TK08 đã xác minh | Supplier chính của PO-08 |
| NCC-88 | Cùng DK08 nhưng khai tài khoản khác | Pending verification; chưa cấp mã/không thay tài khoản |
| NCC-09 | Supplier thay thế trong nhánh thử riêng | Chỉ dùng khi xác nhận không có PO thay thế trùng |

Tách người yêu cầu thay đổi, người xác minh và người phê duyệt. Không kết luận NCC-88 là NCC-08 chỉ vì cùng DK08; phải xử lý theo quy trình xác minh danh tính và dữ liệu ngân hàng.

### 5.3. Material, PO và reference data

- HH-08 active, base UOM là chiếc.
- Giá PO: 100.000 đồng/chiếc.
- Quantity PO: 100 chiếc.
- Giá trị PO: 10.000.000 đồng.
- Kho nhận: K01.
- Supplier bank reference TK08 đã xác minh.
- Payment method và currency VND được cấu hình.
- Kỳ kế toán tháng 06/2026 mở cho các posting trong tình huống.

### 5.4. Người dùng và quyền

Cần ít nhất:
- Requester: tạo PR, không tự duyệt PR vượt thẩm quyền.
- Buyer: tạo PO và theo dõi supplier.
- Purchasing approver: duyệt PO và quyết định tiếp tục đơn cũ.
- Warehouse operator: ghi GR, không sửa PO price.
- AP clerk: ghi nhận invoice, không tự gỡ payment lock.
- Treasury maker: lập payment run.
- Treasury checker: duyệt lô, tách biệt maker.
- Controller: xác minh thông tin ngân hàng và đối soát.
- Auditor: read-only, truy cập audit.

Mỗi user phải có role và scope đúng TM01/K01. Test case quyền phải dùng tài khoản riêng, không thay role thủ công giữa các bước mà không lưu audit.

## 6. Luồng chính: PR-08 đến PO-08

### 6.1. Tạo và duyệt nhu cầu

Ngày **01/06**, PR-08 được duyệt cho **100 chiếc HH-08**. Test cần xác nhận:
- Requester tạo đúng item, quantity, site, need-by date và lý do.
- PR có mã duy nhất.
- Approval đi đúng cấp và lưu approver/time.
- Không phát hành PO khi PR chưa được duyệt nếu policy yêu cầu.
- Số lượng và giá trị được kiểm tra theo ngân sách/authority.
- Không tạo PR trùng do người dùng gửi lại sau timeout.

### 6.2. Tạo PO

Ngày **02/06**, PO-08 đặt **100 chiếc** từ NCC-08, tổng **10.000.000 đồng**.

Expected result:
- PO tham chiếu PR-08.
- Supplier là NCC-08, không phải NCC-88.
- HH-08, UOM chiếc, quantity 100 và unit price 100.000 đồng.
- Tổng tiền 10.000.000 đồng.
- Tổ chức mua hàng/site/kho đúng cấu hình.
- Approval và version của PO được lưu.
- PO gửi supplier một lần theo cơ chế idempotent.
- Supplier acknowledgement, nếu có, liên kết đúng PO-08.

### 6.3. Các phép kiểm tra negative

- Supplier inactive hoặc chưa được xác minh: chặn tạo/phát hành PO theo policy.
- Supplier bị payment lock nhưng PO cũ vẫn đang mở: không tự động xóa PO cũ; áp dụng đúng phạm vi khóa.
- Item obsolete: không cho tạo giao dịch mua mới.
- Quantity hoặc giá vượt hạn mức: yêu cầu approval bổ sung.
- PO gửi lặp: không tạo PO thứ hai.

## 7. Supplier identity, HOLD-08 và kiểm soát thay đổi tài khoản

### 7.1. Sự kiện ngày 05/06

Ngày **05/06**, HOLD-08 được áp dụng do có đề nghị thay đổi tài khoản ngân hàng. Từ thời điểm này:
- Chặn đơn mua mới của NCC-08.
- Giữ nguyên PO-08 còn **40 chiếc** chưa giao.
- Công nợ đã ghi nhận từ IV-81 là **6.000.000 đồng**.
- Không tự động hủy đơn cũ.
- Người mua thử đặt thêm 10 chiếc tại tổ chức M01 phải bị chặn.

Đây là kiểm soát phạm vi mua mới ở cấp supplier/relationship. Nó cần được phân biệt với việc giữ một invoice riêng để xử lý sai lệch.

### 7.2. Tiếp tục PO-08 hiện hữu

Trưởng mua duyệt tiếp nhận nốt 40 chiếc còn mở của PO-08. Quyết định này:
- Chỉ cho phép hoàn tất nghĩa vụ của PO-08 đã duyệt.
- Không mở lại quyền tạo PO mới.
- Phải lưu approver, ngày giờ và lý do.
- Phải giữ lịch sử HOLD-08.
- Phải bảo đảm số lượng nhận lũy kế không vượt 100 chiếc.

### 7.3. Xác minh thông tin ngân hàng

Kế toán giữ payment lock độc lập cho đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào **16/06**. Đề nghị đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ TK08 đã xác minh.

Expected result:
- Người đề nghị không tự gỡ payment lock.
- Người xác minh độc lập với người yêu cầu.
- Trưởng mua duyệt phạm vi tiếp tục PO cũ.
- Controller xác nhận thông tin ngân hàng qua registered contact.
- Audit lưu before/after, bằng chứng và kết luận.
- Payment chỉ được mở khi đủ điều kiện và đúng thẩm quyền.
- NCC-88 không được dùng làm lý do thay TK08.

### 7.4. Nhánh riêng chuyển nhu cầu mới

Trong nhánh thử riêng, nhu cầu mới 10 chiếc chỉ được chuyển sang NCC-09 sau khi xác nhận chưa có PO thay thế. Không cộng 10 chiếc này vào PO-08 hoặc số liệu 100 chiếc của luồng chính.

## 8. Nhận hàng lần một: GR-81 và IV-81

### 8.1. Nhận 60 chiếc ngày 04/06

Ngày **04/06**, kho nhận:
- Chứng từ: GR-81.
- Invoice: IV-81.
- Quantity: **60 chiếc**.
- Lot: **L8**.
- Handling unit: **HU-81**.
- Vị trí: **A01**.
- Giá trị hóa đơn: **6.000.000 đồng**.
- Tình trạng: toàn bộ hàng đạt.

Expected result tại PO-08:
- Ordered quantity: 100.
- Received quantity: 60.
- Open quantity: 40.
- Giá trị nhận: 6.000.000 đồng.
- Invoice quantity/value khớp GR-81 và PO-08.
- HU-81 và vị trí A01 truy xuất được.
- Lot L8 liên kết với supplier, PO và GR.

### 8.2. Kiểm tra kho và chất lượng

Kho phải:
- Đếm đúng 60 chiếc.
- Scan/ghi nhận đúng HU-81.
- Đặt đúng A01.
- Không tạo GR thứ hai khi nhận lại cùng message.
- Không tự thay đổi PO quantity hoặc price.

Quality xác nhận hàng đạt theo giả định ca chính. Nếu mở rộng kiểm thử chất lượng, phải tạo nhánh riêng có quantity hold/reject và expected disposition; không thay số liệu 60 chiếc đạt của ca chính.

### 8.3. Three-way match lần một

AP đối chiếu:
- PO-08: 60 chiếc đủ điều kiện invoice trên phần đã nhận.
- GR-81: 60 chiếc.
- IV-81: 60 chiếc, 6.000.000 đồng.
- Unit price: 100.000 đồng.
- Variance quantity/price: 0 theo ca chính.

Invoice được chấp nhận và ghi nhận AP theo cấu hình. Sau bước này:
- PO còn 40 chiếc.
- AP NCC-08 tăng 6.000.000 đồng.
- Không thanh toán trước khi payment control cho phép.

## 9. Nhận hàng lần hai: GR-82 và IV-82

### 9.1. Giao 40 chiếc ngày 07/06

PO-08 có lịch giao lần hai ngày **06/06**, nhưng hàng thực nhận ngày **07/06**, trễ một ngày.

Ngày **07/06**, kho nhận:
- Chứng từ: GR-82.
- Invoice: IV-82.
- Quantity: **40 chiếc**.
- Lot: L8.
- Handling unit: **HU-82**.
- Vị trí: **A02**.
- Giá trị hóa đơn: **4.000.000 đồng**.
- Tình trạng: toàn bộ hàng đạt.

Expected result:
- Received cumulative = 60 + 40 = **100 chiếc**.
- Open PO quantity = **0**.
- Total PO value = 10.000.000 đồng.
- AP NCC-08 cumulative invoice = 6.000.000 + 4.000.000 = **10.000.000 đồng**.
- HU-82 và A02 truy xuất được.
- Không tạo thêm PO hoặc GR ngoài dự kiến.

### 9.2. Đo giao hàng đúng hạn

- Lần 1: 60 chiếc nhận đúng ngày 04/06.
- Lần 2: 40 chiếc hẹn 06/06 nhưng nhận 07/06, trễ một ngày.
- On-time delivery rate theo số chiếc = 60 / 100 = **60%**.
- Late quantity = 40 chiếc, tương đương 40%.

Dùng ngày hẹn đã xác nhận gần nhất và ngày nhận thực tế. Không dùng thời điểm ERP nhận interface để tính supplier delivery performance.

### 9.3. Kiểm tra cumulative control

| Chỉ tiêu | Sau GR-81 | Sau GR-82 |
|---|---:|---:|
| PO quantity | 100 | 100 |
| Received quantity | 60 | 100 |
| Open quantity | 40 | 0 |
| Invoice amount NCC-08 | 6.000.000 | 10.000.000 |
| Handling unit | HU-81 | HU-81 + HU-82 |

GR-82 không được làm hệ thống nhận lại 60 chiếc của GR-81. Mọi retry phải giữ source event ID và idempotency key.

## 10. Three-way match và kiểm soát hóa đơn

### 10.1. Các điều kiện match

Three-way match so sánh:
1. **PO:** supplier, item, quantity, price, currency và terms.
2. **GR:** quantity thực nhận, ngày nhận, site, lot và quality disposition.
3. **Invoice:** supplier, invoice number, quantity, unit price, amount, tax và reference.

Với ca chính:
- IV-81 khớp 60 chiếc × 100.000 = 6.000.000 đồng.
- IV-82 khớp 40 chiếc × 100.000 = 4.000.000 đồng.
- Tổng 100 chiếc và 10.000.000 đồng.
- Tolerance của ca chính không phát sinh chênh lệch.

### 10.2. Phân biệt supplier hold với invoice hold

Có ba phạm vi kiểm soát cần test riêng:
- **Supplier-wide purchasing hold:** chặn đơn mua mới từ supplier.
- **Supplier payment lock:** chặn thanh toán cho đến khi xác minh.
- **Invoice-specific hold:** giữ riêng một invoice có sai lệch.

Trong nhánh riêng chỉ khóa IV-81, IV-82 vẫn có thể được đề xuất nếu không có khóa cấp supplier. Không suy luận rằng khóa một invoice sẽ khóa tất cả invoice khác; cũng không suy luận rằng mở một PO cũ đồng nghĩa payment lock đã được gỡ.

### 10.3. Nhánh invoice lệch số lượng

Trong nhánh kiểm thử IV-81 riêng:
- GR-81 xác nhận 60 chiếc.
- Tolerance quantity bằng 0.
- Đơn giá đúng 100.000 đồng.
- Bản nháp 61 chiếc tương ứng 6.100.000 đồng, vượt 1 chiếc và **100.000 đồng**.
- Giữ bản nháp 61 chiếc để xử lý sai lệch; không post.
- Chỉ ghi bản đúng 60 chiếc, 6.000.000 đồng sau khi có chứng từ hợp lệ.
- Chặn bản trùng cùng supplier, số hóa đơn và giá trị.

Nhánh này là test riêng; không thay IV-81 hợp lệ 60 chiếc trong luồng chính.

### 10.4. Duplicate invoice

Duplicate check nên kết hợp:
- Supplier ID.
- Supplier invoice number.
- Invoice date.
- Currency.
- Gross/net amount theo rule.
- Company code.
- Reference hoặc hash chứng từ nếu có.

Không chỉ dùng amount để kết luận trùng. Một supplier có thể có hai invoice hợp lệ cùng giá trị; cần khóa theo tổ hợp định danh và quy tắc đã phê duyệt.

## 11. Hóa đơn cước mua IN-08 và landed cost

### 11.1. Dữ kiện

Ngày **15/06**, nhận hóa đơn cước mua **IN-08** từ VC-01:
- Số tiền: **1.000.000 đồng**.
- Phân bổ theo số lượng cho toàn bộ 100 chiếc HH-08.
- Cước trên mỗi chiếc: 1.000.000 / 100 = **10.000 đồng**.
- Giá mua ban đầu: 100.000 đồng/chiếc.
- Giá nhập đã phân bổ cước: **110.000 đồng/chiếc**.

### 11.2. Expected result

- IN-08 tham chiếu đúng dịch vụ cước mua.
- VC-01 là supplier của invoice cước.
- Phân bổ đủ 1.000.000 đồng trên 100 chiếc.
- Không phân bổ hai lần khi import/retry.
- Không phân bổ cước giao hàng cho khách vào landed cost.
- Có thể truy xuất cách phân bổ và basis quantity.
- AP VC-01 ghi nhận 1.000.000 đồng theo chứng từ.
- Inventory valuation/COGS phản ánh landed cost theo policy.

### 11.3. Đối chiếu cuối kỳ liên quan

Trong ca thương mại đầy đủ, sau khi bán 75 chiếc và khách trả lại 5 chiếc đủ điều kiện bán, cuối kỳ còn 30 chiếc. Theo giả định phân bổ cước mua cho cả 100 chiếc:
- Closing stock = 30 × 110.000 = **3.300.000 đồng**.
- Giá vốn thuần của 70 chiếc đã bán = 70 × 110.000 = **7.700.000 đồng**.
- Tổng chi phí mua gồm 10.000.000 đồng giá hàng và 1.000.000 đồng cước mua = **11.000.000 đồng**.
- 3.300.000 + 7.700.000 = **11.000.000 đồng**.

Đây là phép đối chiếu cross-process giữa P2P, tồn kho và O2C. Số 30 chiếc cuối kỳ đã bao gồm ảnh hưởng bán hàng và hàng khách trả lại trong tình huống đầy đủ; không lấy riêng GR làm căn cứ suy ra tồn cuối kỳ.

### 11.4. Phân biệt cước mua và cước giao hàng

VC-02 tính cước vận chuyển giao hàng cho khách. Sau điều chỉnh, số tiền chấp nhận là **1.100.000 đồng**, hạch toán riêng vào chi phí bán hàng và chưa thanh toán. Khoản này không thuộc IN-08, không cộng vào landed cost HH-08 và không đưa vào payment PAY-08. Đây là khoản phải trả riêng còn mở của VC-02.

## 12. AP, payment block và đối soát công nợ

### 12.1. AP open items của luồng chính

| Supplier | Chứng từ | Giá trị | Trạng thái trước payment |
|---|---|---:|---|
| NCC-08 | IV-81 | 6.000.000 | Open, subject to payment control |
| NCC-08 | IV-82 | 4.000.000 | Open, subject to payment control |
| VC-01 | IN-08 | 1.000.000 | Open |
| VC-02 | Cước giao hàng | 1.100.000 | Open, khoản riêng |

Tổng nghĩa vụ của NCC-08 và VC-01 trong PAY-08 là 11.000.000 đồng. VC-02 không thuộc lô này.

### 12.2. Trạng thái AP và payment lock

AP cần phân biệt:
- Invoice posted.
- Invoice-specific block.
- Supplier payment lock.
- Payment proposal eligible.
- Payment approved.
- Bank debit observed.
- AP cleared.

Một invoice có thể đã được ghi nhận vào AP nhưng vẫn bị khóa thanh toán. Payment lock không nhất thiết đảo invoice hoặc xóa công nợ.

### 12.3. Expected result cuối kỳ

Sau khi PAY-08 và PAY-08R được ngân hàng ghi nợ, đối chiếu:
- NCC-08: IV-81 + IV-82 đã thanh toán, số dư phải trả **0**.
- VC-01: IN-08 đã thanh toán, số dư phải trả **0**.
- VC-02: còn phải trả **1.100.000 đồng**.
- Không tạo invoice mới để thay thế payment instruction bị từ chối.
- Không clearing invoice hai lần.

## 13. Mô phỏng thanh toán PAY-08 qua ngân hàng

### 13.1. Tạo và duyệt payment run

Ngày **18/06**:
- NV-LAP lập lô PAY-08.
- P1 trả NCC-08 cho IV-81 và IV-82, tổng **10.000.000 đồng**.
- P2 trả VC-01 cho IN-08, **1.000.000 đồng**.
- Tổng lô: **11.000.000 đồng**.
- NV-DUYET kiểm tra và phê duyệt trước khi gửi.

Expected result:
- P1 và P2 có payment instruction ID riêng.
- Lệnh tham chiếu đúng invoice và supplier.
- Beneficiary đã xác minh.
- Tổng số lệnh và tổng tiền khớp payment proposal.
- Maker và checker tách biệt.
- Nội dung tệp/version đã duyệt khớp tệp gửi ngân hàng.

### 13.2. Phân biệt ACK, instruction và sao kê

| Giờ | Sự kiện | Kết luận |
|---|---|---|
| 09:00 | ACK-08 xác nhận nhận tệp | P1 và P2 vẫn chờ kết quả từng lệnh |
| 09:03 | P1 mất phản hồi; P2 bị từ chối do sai beneficiary code | P1 Unknown; P2 Rejected |
| 09:10 | BK-81 ghi nợ 10.000.000 cho P1 | Không gửi lại P1; match với IV-81/IV-82 |
| 10:00 | PAY-08R được duyệt, chỉ chứa P2R tham chiếu P2 | Giữ lịch sử P2 rejected |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; notification gửi lặp | Chỉ ghi nhận một dòng sao kê BK-82 |

### 13.3. Xử lý P1 Unknown

Khi mất phản hồi lúc 09:03:
- Không gửi lại toàn bộ PAY-08.
- Giữ P1 ở trạng thái Unknown/Pending Investigation.
- Tra cứu theo payment instruction reference gốc.
- Đối chiếu sao kê BK-81 lúc 09:10.
- Xác nhận đúng 10.000.000 đồng, đúng NCC-08 và đúng IV-81/IV-82.
- Chỉ ghi nhận một giao dịch thanh toán.
- Lưu inquiry, statement reference và reconciliation evidence.

### 13.4. Xử lý P2 Rejected và P2R

P2 bị từ chối do sai mã thụ hưởng:
- Giữ nguyên P2 và response gốc.
- Sửa mã VC-01 theo dữ liệu đã xác minh.
- Tạo PAY-08R chỉ có P2R.
- P2R tham chiếu P2.
- Duyệt lại theo maker-checker.
- BK-82 ghi nợ 1.000.000 đồng cho P2R lúc 10:15.
- Notification BK-82 gửi lặp phải được dedupe, không tạo debit/posting/clearing lần hai.

Kết quả cuối: hai dòng sao kê duy nhất, BK-81 và BK-82, tổng ghi nợ **11.000.000 đồng**.

## 14. Đối soát ba chiều và sổ cái

### 14.1. Đối soát chứng từ

Với mỗi khoản thanh toán, kiểm tra:
1. AP invoice/open item.
2. Payment instruction.
3. Bank statement debit.
4. ERP bank posting và AP clearing document.

Đảm bảo supplier, invoice reference, amount, currency và beneficiary khớp. Không clearing chỉ vì amount giống nhau.

### 14.2. Đối soát số lượng và giá trị mua hàng

| Kiểm soát | Kết quả mong đợi |
|---|---:|
| PO-08 ordered quantity | 100 chiếc |
| GR-81 | 60 chiếc |
| GR-82 | 40 chiếc |
| Total receipt | 100 chiếc |
| Open PO quantity | 0 |
| IV-81 + IV-82 | 10.000.000 đồng |
| IN-08 inbound freight | 1.000.000 đồng |
| Purchase + inbound freight | 11.000.000 đồng |
| Payment P1 + P2R | 11.000.000 đồng |
| Unique bank debit | 11.000.000 đồng |

### 14.3. Bút toán khái niệm

Tùy cấu hình ERP và chính sách kế toán, luồng có thể tạo các bút toán khái niệm:
- Khi ghi nhận hàng/GR: ghi nhận inventory hoặc GR/IR theo thiết kế.
- Khi post invoice: ghi giảm GR/IR và ghi tăng AP.
- Khi ghi nhận cước mua: phân bổ vào landed cost/inventory hoặc tài khoản phù hợp.
- Khi thanh toán: giảm AP, giảm tiền ngân hàng hoặc qua clearing account.
- Khi import sao kê: match và hoàn tất bank reconciliation.

Không giả định mọi ERP post ở cùng thời điểm. Test phải xác định event tạo bút toán, account determination và clearing rule thực tế để tránh double posting.

### 14.4. Kiểm soát cuối kỳ liên quan

Trong ca chính, cuối kỳ:
- Phải thu KH-08 còn 3.200.000 đồng.
- Phải trả NCC-08 và VC-01 bằng 0.
- Phải trả VC-02 còn 1.100.000 đồng.
- Tồn kho HH-08 còn 30 chiếc, trị giá 3.300.000 đồng.
- Giá vốn thuần 7.700.000 đồng.
- Doanh thu thuần 11.200.000 đồng.
- Lãi gộp 3.500.000 đồng.
- Sau cước bán hàng 1.100.000 đồng, kết quả còn lại là 2.400.000 đồng.

Các số liệu doanh thu, phải thu và cước bán hàng là đối chiếu của toàn bộ ca thương mại, không phải chỉ riêng giao dịch P2P. Dùng chúng như cross-check khi kiểm thử tích hợp liên phòng ban.

## 15. Ma trận kiểm thử end-to-end

| ID | Kịch bản | Bộ phận/hệ thống | Kết quả mong đợi |
|---|---|---|---|
| P2P-01 | PR-08 được duyệt cho 100 HH-08 | Requester/Approver | PR approved, đủ dữ liệu |
| P2P-02 | Tạo PO-08 cho NCC-08 | Procurement | PO 100 × 100.000 = 10 triệu |
| P2P-03 | Supplier NCC-88 có cùng DK08, bank khác | Supplier Master/Security | Pending verification, không tự thay NCC-08 |
| P2P-04 | GR-81 nhận 60 chiếc vào HU-81/A01 | Warehouse | Received 60, open 40 |
| P2P-05 | IV-81 khớp GR-81 | AP | Invoice 6 triệu được ghi nhận |
| P2P-06 | HOLD-08 chặn đơn mới ngày 05/06 | Procurement | New PO blocked; PO-08 40 chiếc còn mở |
| P2P-07 | Trưởng mua duyệt nhận nốt PO cũ | Procurement | Chỉ PO-08 tiếp tục, không mở mua mới |
| P2P-08 | GR-82 nhận 40 chiếc ngày 07/06 | Warehouse | Cumulative 100, open PO 0 |
| P2P-09 | IV-82 khớp GR-82 | AP | Invoice 4 triệu được ghi nhận |
| P2P-10 | Tính giao hàng đúng hạn theo quantity | Procurement/Analytics | 60% đúng hạn, 40 chiếc trễ một ngày |
| P2P-11 | IN-08 phân bổ cước mua 1 triệu/100 chiếc | AP/Costing | 10.000 đồng cước/chiếc |
| P2P-12 | Payment lock đến khi xác minh 16/06 | AP/Treasury | Không thanh toán trước khi được mở đúng thẩm quyền |
| P2P-13 | P1 timeout, BK-81 debit 10 triệu | Treasury/Bank | Unknown rồi match; không retry |
| P2P-14 | P2 rejected, tạo P2R | Treasury/AP | Replacement liên kết P2; không tạo invoice mới |
| P2P-15 | BK-82 notification gửi lặp | Bank Integration | Một bank posting duy nhất |
| P2P-16 | Nhánh invoice-only hold IV-81 | AP | IV-81 hold; IV-82 vẫn eligible nếu không có supplier-wide lock |
| P2P-17 | Nhánh invoice draft 61 chiếc so với GR 60 | AP | Chênh 100.000, tolerance 0, hold |
| P2P-18 | Duplicate supplier invoice | AP | Duplicate detected, không tạo AP liability lần hai |
| P2P-19 | Nhánh đặt mới 10 chiếc khi HOLD-08 active | Procurement | Bị chặn |
| P2P-20 | Nhánh chuyển nhu cầu sang NCC-09 | Procurement | Chỉ chuyển khi xác nhận chưa có PO thay thế |
| P2P-21 | Đối chiếu PO/GR/Invoice/AP | Procurement/Warehouse/AP | Quantity và value khớp |
| P2P-22 | Đối chiếu bank/AP/GL | Treasury/Finance | Debit 11 triệu, NCC-08/VC-01 cleared |
| P2P-23 | Retry GR hoặc bank message | WMS/Bank Integration | Idempotent, không tạo giao dịch trùng |
| P2P-24 | User không có quyền tự gỡ payment lock | Security/AP | Deny và audit |
| P2P-25 | Đóng kỳ và đối chiếu landed cost | Costing/GL | 11 triệu phân bổ thành 3,3 triệu tồn + 7,7 triệu giá vốn |

## 16. Test case chi tiết và bằng chứng

### 16.1. P2P-01 đến P2P-05: PR, PO, GR và invoice lần một

**Precondition:** TM01/K01 active, NCC-08 verified, HH-08 active, kỳ mở, user có quyền đúng.

**Steps:**
1. Tạo PR-08 cho 100 chiếc HH-08.
2. Duyệt PR.
3. Tạo PO-08, giá 100.000 đồng/chiếc.
4. Phê duyệt và phát hành PO.
5. Nhận 60 chiếc, tạo GR-81, HU-81 tại A01.
6. Ghi nhận IV-81 6.000.000 đồng.
7. Chạy three-way match.

**Expected:** PO còn 40; GR-81 có 60; invoice 6 triệu khớp; AP NCC-08 ghi nhận 6 triệu; traceability đến lot L8 và HU-81 đầy đủ.

**Evidence:** PR approval, PO version, supplier acknowledgement, GR log, HU/location, inspection result, invoice image/reference, match report và AP document.

### 16.2. P2P-06 đến P2P-10: supplier hold và nhận hàng lần hai

**Precondition:** PO-08 còn 40 chiếc; IV-81 đã ghi nhận 6 triệu.

**Steps:**
1. Áp dụng HOLD-08 ngày 05/06.
2. Thử tạo PO mới 10 chiếc ở M01.
3. Kiểm tra PO-08 hiện hữu còn mở.
4. Lấy approval của trưởng mua để tiếp tục đơn cũ.
5. Nhận 40 chiếc ngày 07/06 thành GR-82/HU-82/A02.
6. Ghi nhận IV-82 4 triệu.
7. Chạy cumulative match và KPI giao đúng hạn.

**Expected:** PO mới bị chặn; PO-08 cũ tiếp tục trong phạm vi được duyệt; total received 100; open quantity 0; total invoice NCC-08 10 triệu; on-time rate 60%.

**Evidence:** HOLD-08 event, rejected new PR/PO, approval tiếp tục PO, GR-82, HU-82, invoice match, delivery schedule và KPI calculation.

### 16.3. P2P-11 đến P2P-12: cước mua và payment lock

**Steps:**
1. Nhận IN-08 của VC-01 ngày 15/06.
2. Phân bổ 1 triệu cho 100 chiếc.
3. Xác minh supplier bank change request và payment lock.
4. Kiểm tra đầu mối registered contact ngày 16/06.
5. Ghi quyết định bác thay đổi và giữ TK08.
6. Kiểm tra payment eligibility.

**Expected:** landed cost tăng 10.000 đồng/chiếc; không phân bổ outbound freight; payment lock không bị requester tự gỡ; sau xác minh, thanh toán chỉ dùng beneficiary đã duyệt.

**Evidence:** invoice IN-08, allocation report, master change request, verification record, approver, lock/unlock audit và payment eligibility report.

### 16.4. P2P-13 đến P2P-15: thanh toán và bank statement

**Steps:**
1. NV-LAP tạo PAY-08 gồm P1 10 triệu và P2 1 triệu.
2. NV-DUYET duyệt tổng 11 triệu.
3. Nhận ACK-08 lúc 09:00.
4. Lúc 09:03 đặt P1 Unknown, P2 Rejected.
5. Tra cứu P1 và import BK-81 10 triệu lúc 09:10.
6. Sửa beneficiary VC-01 đã xác minh, tạo PAY-08R/P2R lúc 10:00.
7. Import BK-82 1 triệu lúc 10:15 và phát lại notification để test duplicate.

**Expected:** P1 không bị gửi lại; P2 giữ rejected history; P2R tham chiếu P2; BK-82 duplicate notification không tạo bank debit/clearing thứ hai; hai dòng debit duy nhất tổng 11 triệu.

**Evidence:** Payment run, approval log, file hash, ACK, line response, inquiry, bank statement, dedupe log, AP clearing documents và GL reconciliation.

## 17. Kiểm soát giao diện và tính toàn vẹn sự kiện

### 17.1. Correlation ID xuyên suốt

Duy trì quan hệ:
- PR ID → PO ID.
- PO ID → GR ID.
- GR ID → inspection/handling unit.
- Supplier invoice ID → AP document.
- AP open item → payment instruction.
- Payment instruction → bank transaction.
- Bank transaction → cash posting/clearing document.

Không chỉ dựa vào mô tả tự do. Mỗi giao dịch cần reference ổn định, source system và timestamp.

### 17.2. Idempotency và duplicate prevention

Kiểm thử:
- PR/PO gửi lặp sau timeout.
- GR message được gửi lặp.
- Invoice import lặp.
- Payment instruction retry.
- Bank statement notification lặp.
- Clearing job chạy lại.

Expected result là cùng một business event chỉ tạo một kết quả nghiệp vụ. Nếu retry tạo batch/transport mới, vẫn phải giữ original event reference và kiểm tra trạng thái đã xử lý.

### 17.3. Thứ tự và late-arriving events

Ví dụ GR-82 thực tế ngày 07/06 nhưng một interface hoặc chứng từ có thể đến ERP muộn. Phải giữ:
- Actual receipt date.
- ERP posting/receipt timestamp.
- Source event ID.
- Interface receive timestamp.
- Posting date và kỳ kế toán.

Không dùng thời điểm ERP nhận message để thay thế ngày nhận hàng thực tế khi đo supplier performance. Nếu event đến sau khi kỳ đóng, xử lý theo quy tắc cut-off và approval, không tự sửa ngày.

### 17.4. Đối soát queue

Theo dõi:
- Sent/received/accepted/rejected.
- Pending/retry/dead-letter.
- Duplicate.
- Correlation ID.
- Source/target key.
- Last processed watermark.
- Error owner và SLA.

Không đóng test chỉ vì API trả HTTP success. Phải xác nhận record đích, trạng thái nghiệp vụ và downstream effect.

## 18. Quản lý lỗi và ngoại lệ liên phòng ban

| Ngoại lệ | Phát hiện ở đâu | Owner xử lý | Điều kiện đóng |
|---|---|---|---|
| Supplier duplicate/identity conflict | Supplier master | Supplier Data Owner | Đã xác minh và có quyết định |
| Supplier purchasing hold | Procurement | Purchasing Manager | Hold đúng phạm vi, đơn cũ có disposition |
| Payment lock | AP/Treasury | Controller | Có verification và approval |
| GR thiếu/duplicate | Warehouse/Integration | Warehouse + Integration | Quantity và event được reconcile |
| Invoice mismatch | AP | AP Lead | Có chứng từ sửa/credit/debit hoặc hold |
| Duplicate invoice | AP | AP Lead | Không tạo liability thứ hai |
| Bank Unknown | Treasury | Treasury/Bank Ops | Inquiry/statement xác định kết quả |
| Bank rejected | Treasury | Treasury + Master Data | Lệnh gốc giữ lịch sử, replacement hợp lệ |
| Statement duplicate | Bank Integration | Integration Owner | Một posting duy nhất |
| AP/GL mismatch | Finance | Controller | Reconciliation và journal adjustment được duyệt |
| Landed cost mismatch | Cost Accounting | Cost Accountant | Allocation basis và valuation khớp |

Mỗi lỗi cần severity, business impact, owner, due date, workaround, evidence, retest và approver đóng. Lỗi có thể gây trả tiền trùng, sai supplier hoặc sai số dư phải được xử lý như lỗi critical.

## 19. UAT và sign-off theo phòng ban

### 19.1. Kịch bản UAT

- Requester xác nhận PR dễ hiểu, đúng nhu cầu và workflow.
- Mua hàng xác nhận supplier, PO, hold và lịch giao.
- Kho xác nhận nhận hàng, HU, location và quantity.
- QA/QC xác nhận trạng thái hàng.
- AP xác nhận three-way match, invoice hold và duplicate check.
- Treasury xác nhận payment proposal, maker-checker và bank response.
- Controller xác nhận statement match, AP clearing, landed cost và GL.
- Security xác nhận SoD và payment lock.

### 19.2. Điều kiện nghiệm thu

Chỉ ký pass khi:
- Mỗi bước có đúng source/target reference.
- Quantity/amount khớp expected result.
- Các ngoại lệ bị chặn hoặc đưa đúng queue.
- Không có duplicate hoặc side effect không giải thích.
- Các role đúng và audit đủ.
- Bank statement và AP clearing khớp.
- Không còn critical defect.
- Business owner chấp thuận workaround cho defect còn lại nếu policy cho phép.

### 19.3. Phân biệt technical pass và business acceptance

Technical pass chứng minh interface, job và mapping chạy theo thiết kế. Business acceptance chứng minh kết quả có thể sử dụng đúng trong thực tế. Một PO/GR/invoice load thành công nhưng không phản ánh đúng quyền, số lượng, vị trí, nghĩa vụ hoặc trạng thái thanh toán thì chưa đủ điều kiện nghiệm thu.

## 20. KPI theo dõi quy trình P2P

| KPI | Công thức/cách đo | Nguồn |
|---|---|---|
| PR-to-PO cycle time | Thời điểm PO phát hành − PR approved | PR/PO audit |
| Supplier on-time delivery | Quantity nhận đúng hạn / total received quantity | PO schedule + GR actual date |
| PO receipt completion | Received quantity / ordered quantity | PO/GR |
| First-pass match rate | Invoice match không exception / invoice được kiểm tra | AP match |
| Invoice exception rate | Invoice hold/reject / total invoice | AP |
| Duplicate invoice rate | Duplicate detected / total invoice import | AP validation |
| Payment exception aging | Tuổi payment Unknown/Rejected chưa đóng | Treasury queue |
| Bank statement match rate | Dòng sao kê match đúng / total debit line | Bank reconciliation |
| Duplicate bank posting | Số debit bị post trùng | Bank/GL |
| AP days to clear | Ngày bank debit/approved payment đến clearing | AP/bank |
| Landed cost allocation accuracy | Allocated freight vs approved invoice amount | Costing/AP |
| Supplier master exception | Supplier pending/blocked chưa đóng | Supplier master |

Với TM-08, on-time delivery theo số lượng là 60%: 60 chiếc đúng hạn trên tổng 100 chiếc. Không dùng tỷ lệ theo số chuyến nếu đề bài yêu cầu đo theo quantity.

## 21. Bộ dữ liệu và expected result tổng hợp TM-08

| Đối tượng | Dữ kiện | Expected result |
|---|---|---|
| PR-08 | 100 HH-08, duyệt 01/06 | Approved |
| PO-08 | 100 × 100.000, ngày 02/06 | 10.000.000 đồng |
| GR-81 | 60 chiếc, 04/06, HU-81/A01 | Received 60, accepted |
| IV-81 | 6.000.000 đồng | Match 60 chiếc |
| HOLD-08 | 05/06 | Chặn mua mới, giữ 40 chiếc PO cũ |
| GR-82 | 40 chiếc, 07/06, HU-82/A02 | Cumulative 100, accepted |
| IV-82 | 4.000.000 đồng | Match 40 chiếc |
| IN-08 | VC-01, 1.000.000 đồng | Allocate 10.000 đồng/chiếc |
| PAY-08/P1 | IV-81 + IV-82, 10.000.000 | BK-81 debit một lần |
| PAY-08/P2 | IN-08, 1.000.000 | Rejected do beneficiary code |
| PAY-08R/P2R | Replacement P2 | BK-82 debit một lần |
| Bank statement | BK-81 + BK-82 | Hai dòng duy nhất, tổng 11.000.000 |
| AP | NCC-08 và VC-01 | Cleared, balance 0 |
| AP | VC-02 | Còn 1.100.000, khoản riêng |
| Inventory cost | 100 chiếc, landed cost 110.000/chiếc | Total 11.000.000 |

## 22. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Chỉ test PO mà không test GR/invoice/payment | Không phát hiện lỗi end-to-end | Chạy cùng reference từ PR đến clearing |
| Coi supplier hold là hủy PO cũ | Mất nghĩa vụ giao hàng đã duyệt | Tách new purchase hold và open PO disposition |
| Coi payment lock là invoice rejection | Công nợ và trạng thái sai | Giữ AP invoice, quản lý payment eligibility riêng |
| Dùng NCC-88 thay NCC-08 chỉ vì cùng DK08 | Rủi ro trả sai beneficiary | Xác minh độc lập, giữ TK08 khi change request bị bác |
| Nhận hàng lặp do scanner retry | Tồn kho tăng sai | Idempotency theo source event/GR reference |
| Invoice 61 chiếc được post cho GR 60 | AP và inventory sai 100.000 đồng | Tolerance 0, giữ draft và chỉ post bản đúng |
| Duplicate invoice tạo AP lần hai | Trả tiền trùng | Supplier/invoice reference duplicate check |
| Gộp cước mua với cước giao khách | Landed cost và COGS sai | Phân loại inbound freight và outbound freight |
| Coi ACK ngân hàng là paid | Clearing trước khi có debit | Đối chiếu instruction và statement |
| Retry P1 khi chưa rõ kết quả | Trả tiền hai lần | Unknown, query original reference, match BK-81 |
| Gửi lại toàn bộ batch khi P2 reject | P1 có thể bị trả lần hai | Replacement chỉ cho P2R |
| BK-82 notification lặp tạo debit mới | Cash/GL giảm hai lần | Dedupe theo bank transaction/statement reference |
| Chỉ so tổng AP | Không phát hiện sai supplier/invoice | Đối chiếu từng open item |
| Đo đúng hạn theo ERP receive timestamp | KPI supplier sai | Dùng actual receipt và confirmed due date |
| Ký nghiệm thu chỉ dựa trên API success | Không chứng minh nghiệp vụ đúng | Kiểm tra target state và downstream effect |

## 23. Checklist nghiệm thu cross-functional P2P

- [ ] PR có requester, item, quantity, need date, organization và approval.
- [ ] PO tham chiếu PR, đúng supplier, material, UOM, quantity, price và site.
- [ ] Supplier identity và beneficiary được xác minh, có owner và audit.
- [ ] Supplier hold, payment lock và invoice-specific hold được test riêng.
- [ ] PO cũ còn mở có disposition và approval rõ khi supplier bị hold.
- [ ] GR khớp PO, quantity, date, lot, HU, location và quality status.
- [ ] GR retry không tạo receipt duplicate.
- [ ] Invoice khớp PO/GR theo quantity, price, currency và reference.
- [ ] Invoice tolerance và duplicate check hoạt động.
- [ ] Invoice hold không bị nhầm với supplier-wide hold.
- [ ] Inbound freight được phân bổ đúng; outbound freight được hạch toán riêng.
- [ ] AP open items có supplier, invoice, amount và payment status chính xác.
- [ ] Payment proposal không chọn invoice bị block.
- [ ] Maker-checker và SoD được thực thi.
- [ ] Bank ACK được phân biệt với instruction result và statement debit.
- [ ] Unknown payment được tra cứu trước retry.
- [ ] Rejected payment giữ lịch sử; replacement tham chiếu lệnh gốc.
- [ ] Bank statement notification duplicate không tạo posting/clearing lần hai.
- [ ] AP subledger, bank statement và GL đối chiếu được.
- [ ] Landed cost, inventory và COGS khớp expected result.
- [ ] Interface queue, retry, dead-letter và late event có owner/SLA.
- [ ] UAT có sign-off của Procurement, Warehouse, QA, AP, Treasury và Finance.
- [ ] Không còn critical defect chưa được xử lý hoặc chấp thuận.
- [ ] Dataset, test run, evidence và kết quả được lưu có thể truy vết.

**Ghi nhớ:** Kiểm thử P2P liên phòng ban phải chứng minh cùng một nhu cầu mua được chuyển đúng thành PO, hàng nhận thực tế, invoice hợp lệ, nghĩa vụ AP, lệnh thanh toán, dòng ghi nợ ngân hàng và bút toán đối chiếu. Mỗi bộ phận có trách nhiệm và bằng chứng riêng; trạng thái ở một bước không thay thế bằng chứng ở bước sau. Khi test cả luồng chuẩn và các ngoại lệ tách biệt, đội dự án có thể phát hiện lỗi dữ liệu, quyền, tích hợp và hạch toán trước khi go-live.
