# Ánh xạ trạng thái, tham chiếu chứng từ và kết quả hạch toán giữa các sản phẩm để so sánh đúng bản chất

## 1. Vì sao so sánh ERP bằng tên nút bấm thường dẫn tới kết luận sai?

Trong lựa chọn và triển khai ERP, đội dự án có thể kiểm thử cùng một quy trình trên **Odoo, ERPNext, SAP S/4HANA và Microsoft Dynamics 365 Finance/Supply Chain Management**. Mỗi nền tảng có thuật ngữ, cấu hình, thứ tự thao tác và cách hiển thị trạng thái riêng. Hai màn hình cùng ghi “Completed” chưa chắc biểu thị cùng một kết quả nghiệp vụ; ngược lại, hai chứng từ mang tên khác nhau có thể đại diện cho cùng một sự kiện.

Ví dụ: một đơn mua **100 chiếc** đã nhận **60 chiếc** và có hóa đơn của đúng 60 chiếc. Ở một hệ thống, trạng thái trên đơn mua có thể nhấn mạnh việc **đã nhận một phần**; ở hệ thống khác, trạng thái hóa đơn hoặc quy trình xử lý có thể được thể hiện riêng. Nếu chỉ so chữ hiển thị trên đơn mua, dự án dễ kết luận sai hệ thống nào “xử lý được mua hàng từng phần”. Điều phải so thực chất là:

- Có chứng từ gốc nào, phát sinh từ sự kiện thực tế nào?
- **100 chiếc đặt, 60 chiếc đã nhận và 40 chiếc còn mở** có được phản ánh nhất quán không?
- Đã nhận và chấp nhận **hóa đơn 6.000.000 VND** cho phần hàng nào?
- Số lượng tồn thực tế, công nợ nhà cung cấp và bút toán có khớp không?
- Chứng từ nhận hàng, hóa đơn và sổ cái có **liên kết có thể truy vết**, kể cả khi chứng từ đi qua nhiều trạng thái hoặc nhiều ứng dụng không?

Đây là nội dung trọng tâm của bài thực hành **ERP_IMPLEMENTATION** thuộc chương **Lab và đối chứng**. Năng lực này cần dùng từ khâu chọn giải pháp và fit-gap, thiết kế tích hợp, phân quyền, di chuyển dữ liệu đến SIT/UAT, cutover, nghiệm thu và hỗ trợ vận hành.

**Mục tiêu học tập:**

1. Chuẩn hóa một chuỗi sự kiện nghiệp vụ thành các **điểm kiểm tra độc lập với sản phẩm**.
2. Ánh xạ **trạng thái, chứng từ tham chiếu, tồn kho, công nợ và kết quả hạch toán** trên các ERP mà không đánh đồng tên giao diện.
3. Thiết lập phép thử cùng dữ liệu, cùng chính sách và cùng mốc dừng để đánh giá Odoo, ERPNext và, khi có quyền truy cập phù hợp, SAP/Dynamics.
4. Tách **kết quả đã trực tiếp chạy thử** khỏi nhận định từ tài liệu hoặc khả năng theo thiết kế.
5. Ghi bằng chứng so sánh đủ chi tiết để chuyển thành yêu cầu, danh sách gap và tiêu chí nghiệm thu dự án.

## 2. Bộ dữ liệu chuẩn TM-08 và điểm dừng bắt buộc

Lab sử dụng **PRACTICE_CONTEXT id = `thuong-mai`**, tình huống **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại**. Đây là dữ liệu thực hành thống nhất, không phải khẳng định về kết quả đã chạy trên một sản phẩm cụ thể.

### 2.1. Phạm vi và giả định của ca chính

| Thuộc tính | Giá trị cố định dùng để đối chứng |
|---|---|
| Công ty, tổ chức mua và kho | **TM01**, tổ chức **M01**, kho **K01** |
| Thời gian | **06/2026**, giờ Việt Nam; chốt kỳ **23:59 ngày 30/06/2026** |
| Nhà cung cấp | **NCC-08**, mã đăng ký mẫu **DK08**, tài khoản thử **TK08** |
| Hàng, đơn vị và lô | **HH-08**, đơn vị **chiếc**, lô **L8** |
| Giá mua trước cước | **100.000 VND/chiếc** |
| Phiếu yêu cầu mua | **PR-08** duyệt **01/06** cho **100 chiếc** |
| Đơn mua | **PO-08** ngày **02/06**, **100 chiếc**, **10.000.000 VND** |
| Tồn đầu kỳ, phải thu và phải trả đầu kỳ của ca chính | **0** |
| Thuế, chiết khấu và chênh lệch tỷ giá trong ca chính | **0** |
| Nguyên tắc cước mua | **1.000.000 VND** phân bổ đều cho toàn bộ **100 chiếc**, kể cả hàng đã bán |
| Nguyên tắc cước giao khách | Ghi **riêng chi phí bán hàng**, không đưa vào giá vốn nhập kho |

Để so sánh công bằng, cả hai hệ thống thực chạy phải được cấu hình **cùng phạm vi, cùng chính sách tính giá và cùng điều kiện lập hóa đơn theo hàng đã nhận**. Với những cấu hình không tương đương, ghi thành khác biệt rõ ràng; không tự “chỉnh số cho giống” bằng bút toán tay thiếu căn cứ.

### 2.2. Điểm đối chứng đầu tiên: dừng tại GR-81

| Ngày | Sự kiện | Kỳ vọng nghiệp vụ |
|---|---|---|
| **02/06/2026** | **PO-08** đặt **100 chiếc** x **100.000 VND** | Tổng đơn mua **10.000.000 VND**, chưa nhận hàng |
| **04/06/2026** | **GR-81** nhận **60 chiếc** đạt yêu cầu, lô **L8**, kiện **HU-81**, vị trí **A01** | Đã nhận **60**, còn mở **40**, tồn ở K01 tăng **60** |
| **04/06/2026** | **IV-81** hóa đơn nhà cung cấp cho đúng **60 chiếc** | Giá trị hóa đơn hợp lệ **6.000.000 VND**, công nợ NCC-08 còn mở **6.000.000 VND** nếu chưa thanh toán |

**Dừng đối chứng tại thời điểm GR-81 và IV-81 đã xử lý xong**, trước khi phát sinh GR-82, HOLD-08 và các sự kiện phía bán. Nếu so ngay **sau GR-81 nhưng trước IV-81**, giá trị công nợ và tài khoản trung gian có thể khác; phải ghi đó là **một checkpoint khác**. Không so ảnh chụp “sau nhận trước hóa đơn” của sản phẩm A với “sau hạch toán hóa đơn” của sản phẩm B.

Tại điểm dừng đã thống nhất:

\[
\begin{aligned}
\text{Số lượng PO} &= 100\ \text{chiếc},\\
\text{Đã nhận} &= 60\ \text{chiếc},\\
\text{Còn phải nhận} &= 100-60=40\ \text{chiếc},\\
\text{Giá trị hàng đã nhận} &=60\times100.000=6.000.000\ \text{VND},\\
\text{Giá trị PO chưa nhận} &=40\times100.000=4.000.000\ \text{VND}.
\end{aligned}
\]

Ở thời điểm này **chưa có IN-08 ngày 15/06**, vì vậy không cộng trước cước mua 1.000.000 vào giá trị GR-81. Khi kiểm thử cả chuỗi về sau mới xử lý phân bổ landed cost theo chính sách của ca.

## 3. Chuẩn hóa sự kiện và trạng thái trước khi mở phần mềm

Một phương pháp so sánh đúng bản chất bắt đầu bằng **mô hình trung lập sản phẩm** (*canonical business model*). Mỗi công cụ được yêu cầu chứng minh một hiện tượng nghiệp vụ, không bị buộc phải có tên tài liệu hoặc nhãn trạng thái giống hệ thống còn lại.

### 3.1. Sáu lớp kiểm tra độc lập

| Lớp | Câu hỏi cần trả lời | Dữ liệu/bằng chứng |
|---|---|---|
| **Sự kiện nghiệp vụ** | Đã đặt, nhận, giao, trả, lập hóa đơn hay thanh toán cái gì, khi nào? | ID nguồn TM-08, ngày thực tế, số lượng và giá trị |
| **Đối tượng/chứng từ** | Sự kiện đó tạo hoặc sửa thực thể nào? | Đơn mua, phiếu nhận, hóa đơn mua, phiếu kho, chứng từ kế toán |
| **Trạng thái và phần còn mở** | Quy trình và từng nghĩa vụ đang ở bước nào? | Đã duyệt/đã nhận một phần/còn mở/đã lập hóa đơn/chưa trả tiền |
| **Tham chiếu và quan hệ dòng** | Có truy được từ PO tới receipt, invoice, lô, kiện, tài khoản và bút toán? | Mã nguồn–đích, ID dòng, lô, batch, voucher hoặc journal entry |
| **Hạch toán và tồn kho** | Tài sản, khoản phải trả, giá vốn, doanh thu, tiền thay đổi thế nào? | Stock ledger, valuation report, AP subledger, GL, journal lines |
| **Kiểm soát và khả năng lặp lại** | Nhập lại cùng sự kiện có tạo trùng không? Quyền và khóa có đúng không? | Log, đối soát số lượng/giá trị, kết quả retry, người duyệt |

**Trạng thái nghiệp vụ không phải bút toán.** Đơn mua có thể được duyệt, nhận một phần, đã có hóa đơn cho 60 chiếc và còn phải trả 6 triệu; đó là **nhiều trục trạng thái**, không phải một trường `status` duy nhất.

### 3.2. Từ điển trạng thái trung lập

Trong báo cáo lab, dùng các trường sau làm điểm so sánh; nhãn phần mềm được đưa vào cột ánh xạ riêng:

| Trường chuẩn | Ý nghĩa tại checkpoint GR-81 + IV-81 |
|---|---|
| `po_approved` | PO-08 hợp lệ/được duyệt theo quy trình mua |
| `ordered_qty` | 100 chiếc |
| `received_qty` | 60 chiếc, có chứng từ kho hợp lệ |
| `pending_receipt_qty` | 40 chiếc chưa nhận |
| `received_value` | 6.000.000 VND theo đơn giá mua gốc |
| `supplier_invoice_accepted_qty` | 60 chiếc, không vượt lượng được chấp nhận theo chính sách |
| `supplier_invoice_value` | 6.000.000 VND |
| `supplier_ap_open` | 6.000.000 VND chưa thanh toán cho NCC-08 |
| `stock_qty_k01_l8` | 60 chiếc trong lô L8 tại K01 |
| `posted_receipt_and_invoice` | Bằng chứng bút toán hoặc báo cáo hạch toán theo thiết lập đang thử |
| `supplier_hold_active` | **Chưa** có HOLD-08 tại checkpoint ngày 04/06 |

**Không dùng `pending_receipt_qty = ordered_qty - received_qty` trong mọi trường hợp thực tế** nếu có hủy dòng, trả nhà cung cấp, nhận vượt, thay đổi đơn hoặc quy tắc làm tròn đơn vị tính. Công thức trên đúng cho dữ kiện cụ thể của PO-08 vì không có những ngoại lệ đó tại GR-81.

### 3.3. Luồng tham chiếu tối thiểu

~~~text
Yêu cầu mua PR-08 (100 chiếc, 01/06)
              |
              v
Đơn mua PO-08 (100 chiếc, 10.000.000)
              |
      +-------+-------------------+
      |                           |
      v                           v
Nhận GR-81                   40 chiếc còn mở
(60 chiếc, HU-81, L8, A01)    chưa có GR-82 tại checkpoint
      |
      +-----> Giá trị hàng nhận 6.000.000
      |
      v
Hóa đơn NCC IV-81 (60 chiếc, 6.000.000)
      |
      +-----> Phải trả NCC-08 mở 6.000.000
      |
      v
Chứng từ hạch toán và chi tiết công nợ (theo cấu hình)
~~~

Không chỉ kiểm tra **có đường link** giữa PO và GR. Kiểm tra **tham chiếu ở mức dòng**, số lượng nào được nhận, lô/kiện nào, hóa đơn nào được khớp với phần nhận đó và bút toán nào tạo ra số công nợ.

## 4. Bảng ánh xạ khái niệm giữa các sản phẩm

Các tên bên dưới dùng để **định vị đối tượng nghiệp vụ**. Chúng không khẳng định đường dẫn menu, tên trạng thái hiển thị, bút toán mặc định hay chức năng có sẵn của mọi phiên bản. Tất cả còn phụ thuộc phiên bản, phân hệ được cấp phép, thiết lập kế toán kho, loại luồng chứng từ, ngôn ngữ giao diện và cấu hình từng dự án.

| Sự kiện/đối tượng chuẩn | Odoo – điểm kiểm tra thường gặp | ERPNext – điểm kiểm tra thường gặp | SAP S/4HANA – đối tượng tương ứng | Dynamics 365 Finance & Supply Chain Management – đối tượng tương ứng |
|---|---|---|---|---|
| **Đơn mua 100 chiếc** | *Purchase Order* và dòng PO | *Purchase Order* và dòng PO | *Purchase Order* và dòng hàng mua | *Purchase Order* và dòng đơn |
| **Nhận thực tế 60 chiếc** | Phiếu nhập trong *Inventory/Receipt* và stock move | *Purchase Receipt*, giao dịch tồn liên quan | *Goods Receipt*, material document và chi tiết nhận | *Product receipt/packing slip* của đơn mua và chi tiết nhận |
| **Lô L8, kiện HU-81, vị trí A01** | Lot, package, location nếu chức năng và cấu hình đáp ứng | Batch, warehouse/vị trí hoặc mở rộng phù hợp cấu hình | Batch, storage location, handling unit nếu phạm vi giải pháp dùng | Batch/location/license plate hoặc cấu trúc quản lý kho đã chọn |
| **Hóa đơn nhà cung cấp 6 triệu** | *Vendor Bill* liên quan PO/receipt | *Purchase Invoice* liên quan PO/receipt | *Supplier Invoice/Invoice Verification* gắn PO và chứng từ nhận theo chính sách | *Vendor Invoice* đối chiếu PO và product receipt theo cấu hình |
| **Phải trả nhà cung cấp còn mở** | Dòng công nợ đối tác và báo cáo payable | Tài khoản phải trả, chứng từ thanh toán và báo cáo công nợ | Supplier open items, FI accounting document | Vendor transactions, open balance và voucher |
| **Nhật ký và sổ tổng hợp** | Journal items/entries và báo cáo kế toán | GL Entry/General Ledger | FI journal/accounting document và sổ cái | Voucher/ledger transactions và báo cáo GL |
| **Phần đơn còn chờ** | Số lượng chưa nhận/chưa được lập hóa đơn tùy chính sách | Các chỉ tiêu đã nhận/đã lập hóa đơn và số còn mở | Lịch sử PO và chỉ tiêu hàng chưa nhận/chưa lập hóa đơn | Dòng PO, phần còn giao và invoice matching |

**Ba lưu ý khi đọc bảng:**

1. *Material document* của SAP, *Purchase Receipt* của ERPNext, phiếu *Receipt* của Odoo và *Product receipt* của Dynamics cùng có thể chứng minh **sự kiện nhận hàng**; chúng không có nghĩa phải có cấu trúc cơ sở dữ liệu, số chứng từ hoặc cách ghi GL giống nhau.
2. **Đơn vị kho và đơn vị mua** có thể khác nhau. Ca TM-08 dùng một đơn vị “chiếc”, tránh nhiễu chuyển đổi UoM; trong dự án thật phải chuẩn hóa nếu có thùng, kiện, kg hoặc nhiều bội số.
3. Chỉ ghi **“đã xác minh trên sản phẩm”** khi có môi trường, phiên bản, cấu hình, thao tác và bằng chứng cụ thể. Bảng khái niệm này tự nó chỉ là bản đồ tham khảo để đi tìm bằng chứng.

### 4.1. Cấu hình phải công khai trước khi kết luận

| Tham số | Ghi nhận tối thiểu | Vì sao ảnh hưởng kết quả |
|---|---|---|
| Phiên bản/bản triển khai | Edition, release, build, phân hệ đang bật | Tên chứng từ, chức năng và quy tắc có thể thay đổi |
| Công ty/tổ chức/kho | TM01, M01, K01; ánh xạ đơn vị tổ chức tương ứng | Không so hai pháp nhân hoặc hai kho khác nhau |
| Phương pháp định giá | Cấu hình giá mua, perpetual/periodic, cách cập nhật giá trị sau cước | Quyết định thời điểm bút toán kho/giá vốn xuất hiện |
| Kiểm soát hóa đơn mua | Lập hóa đơn **theo phần hàng đã nhận**, đối chiếu PO/receipt | Tránh chênh lệch do phương án billing khác nhau |
| Chính sách ghi nhận AP | Hóa đơn được chấp nhận/posted trước hay sau receipt | Trạng thái “đã nhận” không đồng nhất với “đã ghi phải trả” |
| Quy tắc số lượng và sai lệch | UoM, precision, dung sai số lượng/đơn giá | Kiểm tra 60 so với 61 chiếc |
| Lô/kiện/vị trí | Mức hỗ trợ tracking và warehouse management | So bằng chứng lô/vị trí, không đòi giao diện giống nhau |
| Tài khoản trung gian | GR/IR, stock interim, accrued purchases nếu có | Khác cách ghi trung gian nhưng kết quả kinh tế có thể tương đương |
| Quyền và workflow | Người tạo, duyệt, hủy, sửa, người được phép ghi sổ | Cùng một trạng thái có thể cần cấp duyệt khác nhau |
| Ngày và timezone | Giờ Việt Nam, document date, posting date, event date | Phân biệt thời điểm kho làm với thời điểm ERP nhận dữ liệu |

Nếu chưa cấu hình được một tham số quan trọng, đánh dấu **“chưa so sánh được ở điều kiện tương đương”** kèm lý do và hành động tiếp theo; không xếp hạng sản phẩm dựa trên môi trường thử chưa chuẩn bị xong.

## 5. Quy trình lab so sánh tại checkpoint GR-81

### Bước 1. Tạo hồ sơ thử nghiệm và cố định dữ liệu gốc

Mỗi sản phẩm có môi trường thử riêng với các mã có thể truy ngược về TM-08: **TM01 / M01 / K01 / NCC-08 / HH-08**. Ghi người tạo, người phê duyệt, quyền truy cập, cấu hình định giá, quy tắc invoice matching, timezone và mã môi trường.

Đối tác hoặc nhóm kỹ thuật thiết lập dữ liệu và ghi bằng chứng; chủ nghiệp vụ, chủ dữ liệu, kế toán và kiến trúc IT xác nhận **chính sách đối chứng**. Không dùng dữ liệu thật hoặc tài khoản ngân hàng thật.

### Bước 2. Tạo và phê duyệt PO-08

Nhập **100 chiếc HH-08 × 100.000 VND = 10.000.000 VND** theo PR-08 đã duyệt. Ghi ID nội bộ của mỗi ERP nhưng **giữ mã tham chiếu ngoài là PO-08**, để người đọc không nhầm dãy số tự sinh khác nhau.

Ở thời điểm này phải có bằng chứng:

- PO được duyệt/hợp lệ theo workflow.
- Đã đặt 100; số đã nhận 0; còn 100.
- Chưa phát sinh tồn kho từ riêng hành động tạo PO.
- Chưa tự ghi khoản phải trả 10 triệu chỉ vì đặt hàng, trừ khi một nghiệp vụ kế toán đặc biệt thực sự tồn tại và được giải thích riêng.

### Bước 3. Ghi nhận GR-81 cho **60 chiếc** ngày 04/06

Ghi nhận 60 chiếc đạt yêu cầu, **lô L8**, **HU-81**, vị trí **A01** của K01 theo khả năng kho đang thử. Chứng từ liên kết với đúng dòng PO-08. Dừng lần ngắn **ngay sau nhận hàng, trước khi xử lý IV-81** nếu muốn quan sát bút toán nhận hàng và tài khoản tạm; gắn nhãn checkpoint riêng `CP-GR`.

Kiểm tra trên từng hệ thống:

- Số lượng nhận **60**, không tự nhận đủ **100**.
- Tồn thực tế của HH-08/L8 tại K01 tăng **60**, không có bản ghi tồn trùng.
- Dòng PO còn **40 chiếc** chưa nhận.
- Giá trị nhận ban đầu **6.000.000 VND**; chưa phân bổ cước mua ngày 15/06.
- Có mã chứng từ receipt, ngày sự kiện và quan hệ dòng với PO-08.
- Nếu tự động có bút toán kho, xác định **nợ hàng tồn kho** và **có tài khoản tạm/đối ứng thích hợp**; nếu dùng tồn không hạch toán ngay, ghi rõ tại sao chưa có GL.

### Bước 4. Chấp nhận IV-81 **đúng 60 chiếc**

Tạo/chấp nhận hóa đơn nhà cung cấp **IV-81** trị giá **6.000.000 VND**, tham chiếu đúng **PO-08** và **GR-81** theo cơ chế invoice matching của giải pháp. Xác minh số lượng đã lập hóa đơn hợp lệ là 60, còn phần PO chưa nhận là 40. Tại thời điểm này chưa thanh toán.

Đối chiếu **phải trả NCC-08 là 6.000.000 VND**, nếu chính sách ghi sổ đã hoàn tất; lưu chứng từ kế toán và công nợ mở. Kiểm tra không tạo hai hóa đơn từ cùng số hóa đơn nhà cung cấp khi gửi lại lệnh.

### Bước 5. Chụp số kiểm soát và dừng tại `CP-GR81-IV81`

| Chỉ tiêu chuẩn | Kỳ vọng cuối checkpoint |
|---|---:|
| PO-08: số lượng đặt | **100 chiếc** |
| GR-81: số lượng nhận | **60 chiếc** |
| PO-08: số lượng còn nhận | **40 chiếc** |
| Giá trị đã nhận, chưa có cước | **6.000.000 VND** |
| Giá trị còn phải nhận theo giá PO | **4.000.000 VND** |
| IV-81: số lượng hợp lệ và giá trị | **60 chiếc; 6.000.000 VND** |
| NCC-08: khoản phải trả chưa thanh toán | **6.000.000 VND** |
| HH-08/L8 tồn tại K01 sau GR-81 | **60 chiếc** |
| Hệ thống nhận chứng từ có tham chiếu tới PO-08 | **Có, kiểm tra được tại mức dòng** |

Ở checkpoint này, **không** nhập tiếp GR-82 ngày 07/06, đơn bán SO-08, cước mua IN-08 hoặc thanh toán PAY-08 rồi dùng số cuối kỳ để chứng minh số ngay sau GR-81. Cần **snapshot/reset** môi trường trước khi chuyển nhánh thử hoặc checkpoint khác.

### Bước 6. Báo cáo kết quả với bằng chứng đủ kiểm tra lại

Thay vì chỉ ghi “Odoo Pass, ERPNext Pass”, đối với mỗi kết quả cần ghi:

~~~text
Practice context: thuong-mai / TM-08
Scenario / checkpoint: CP-GR81-IV81
Product / edition / version / environment:
Company / purchase organization / warehouse:
Currency / UoM / timezone / cost method:
Invoice policy / stock valuation / accounting mode:
Tester / reviewer / execution timestamp:

Source IDs: PR-08, PO-08, GR-81, IV-81, HH-08, NCC-08
Internal product document IDs:
Status shown by product:
Canonical status derived from quantities and documents:
Quantity ordered / received / outstanding:
Invoiced quantity / value / unpaid AP:
Stock / lot / HU / location evidence:
Receipt posting / invoice posting / subledger / GL evidence:
Links to screenshots, exports, logs and configuration record:
Result: PASS / FAIL / BLOCKED / NOT_TESTED / DOC_ONLY
Defect or gap ID / owner / follow-up:
~~~

Trạng thái **`DOC_ONLY`** dùng cho thông tin nghiên cứu trong tài liệu nhưng **chưa trực tiếp chạy đúng tình huống**; **`NOT_TESTED`** dùng khi chưa có quan sát. Đừng gộp hai trạng thái này với `PASS`.

## 6. Hạch toán: so kết quả kinh tế thay vì ép cùng sơ đồ bút toán

### 6.1. GR-81 và IV-81 khi có tài khoản trung gian

Một phương án hạch toán minh họa với kế toán hàng tồn kho liên tục:

~~~text
04/06 – Khi ghi nhận GR-81, 60 chiếc × 100.000:
    Nợ Hàng tồn kho HH-08                    6.000.000
      Có Tạm nhận hàng/chưa nhận hóa đơn                6.000.000

04/06 – Khi ghi nhận IV-81:
    Nợ Tạm nhận hàng/chưa nhận hóa đơn       6.000.000
      Có Phải trả NCC-08                                6.000.000
~~~

Kết quả sau khi cả hai bước hợp lệ hoàn tất: **tồn tăng 6 triệu**, **phải trả tăng 6 triệu**, **tài khoản trung gian đã đối trừ hết** cho phần này. Một hệ thống có thể dùng tài khoản *goods receipt/invoice receipt (GR/IR)*, hệ thống khác dùng *stock interim/accrued purchases* hoặc cách ghi khác theo thiết lập.

Nếu hệ thống chỉ phát sinh một phần bút toán tại lúc nhận hóa đơn, có định giá thủ công/định kỳ, hoặc gộp/hoãn posting, **không kết luận lỗi chỉ vì không có đúng hai bút toán trên**. Cần xác minh phương pháp kế toán và so **số dư cùng thời điểm sau hai sự kiện**, đồng thời ghi nhận khác biệt về việc thể hiện lịch sử.

### 6.2. Kiểm tra hạch toán tối thiểu

| Tài khoản/chỉ tiêu kinh tế | Ở `CP-GR`: sau receipt, trước invoice | Ở `CP-GR81-IV81`: sau invoice | Đối chiếu |
|---|---|---|---|
| Số lượng tồn K01/L8 | 60 chiếc | 60 chiếc | Không tăng khi chỉ ghi IV-81 |
| Giá trị hàng nhận chưa cước | 6.000.000 VND | 6.000.000 VND | Giá trị theo giá mua gốc |
| Tài khoản trung gian | Có thể có 6.000.000 | Phải được giải quyết theo chính sách matching | Ghi rõ cơ chế định giá/hạch toán |
| AP của NCC-08 | Chưa nhất thiết phát sinh trước invoice | 6.000.000 VND nếu invoice đã được ghi sổ | Không ghi 12.000.000 vì đã có cả receipt và invoice |
| Tiền mặt/ngân hàng | Chưa thay đổi do GR/IV | Chưa thay đổi do GR/IV | Thanh toán xuất hiện ở bước khác |
| Giá vốn bán hàng | 0 | 0 | Chưa có giao dịch bán thuộc ca chính |

Với cùng một chính sách kế toán, nếu hệ thống A hiển thị **invoice draft** còn B hiển thị **posted invoice**, không thể lấy AP của B so trực tiếp với draft của A. Cần chốt trạng thái đã ghi sổ thực tế của IV-81 rồi mới đối chiếu.

## 7. Đối chiếu tiếp toàn chuỗi TM-08 mà không mất checkpoint gốc

Sau khi đã ghi kết quả GR-81, mới thử nhánh kéo dài trên **bản sao/phiên chạy tiếp** của ca chính. Kết quả ở bước sau không thay thế kết quả đã chụp tại `CP-GR81-IV81`.

### 7.1. Mốc hoạt động và kết quả phải khớp

| Ngày | Chứng từ/sự kiện TM-08 | Kết quả cần đối chiếu giữa các hệ thống |
|---|---|---|
| **05/06** | **HOLD-08** đình chỉ đặt mua mới từ NCC-08 | Lệnh mua mới 10 chiếc bị chặn, nhưng **40 chiếc** PO-08 còn mở và AP **6.000.000** không bị xóa. Cơ chế mở cho đơn cũ phải có duyệt riêng. |
| **07/06** | **GR-82**, **IV-82** | Sau duyệt tiếp nhận phần cũ: thêm 40 chiếc của L8 tại **HU-82/A02**, hóa đơn **4.000.000**; đã nhận đủ **100**, AP NCC-08 cộng dồn **10.000.000** trước trả. |
| **09/06** | **SO-08** | Bán chịu **75 chiếc HH-08** cho **KH-08**, giá **160.000 VND/chiếc**; doanh thu dự kiến chưa thuế **12.000.000**. Hạn mức khả dụng trước bán trong ca chính **13.000.000**. |
| **10/06** | **DL-81** | Giao **50 chiếc** từ A01, giữ tham chiếu lô, kiện, SO-08 và chuyến **FO-81**. |
| **11/06** | **DL-82** | Giao **25 chiếc** từ A02, tham chiếu **FO-82**. Nếu máy quét gửi lại cùng tác vụ lấy 25, không xuất kho lần hai. |
| **12/06 08:00** | **AR-08** | Một hóa đơn **12.000.000** cho **hai lần giao 50+25**; có thể truy ngược cả hai phiếu xuất. |
| **12/06 10:00** | **RT-08**, **CM-08** | Khách trả **5 chiếc** từ DL-82, lô L8, nhập kiện **HU-RT08/A02**; giảm phải thu **800.000**; gửi lại RT-08 không nhập/trừ công nợ lần nữa. |
| **15/06** | **IN-08**, cước mua **VC-01** | Phân bổ **1.000.000 VND/100 chiếc = 10.000/chiếc**, kể cả hàng đã bán; không nhầm với cước giao khách. |
| **18/06** | **PAY-08**, lô ngân hàng giả lập | Thanh toán IV-81 + IV-82 **10.000.000** và IN-08 **1.000.000** theo kết quả sao kê hợp lệ; retry không chi hai lần. |
| **20/06** | **RC-08** | KH-08 trả **8.000.000** có tham chiếu AR-08; phải thu còn **3.200.000**. |
| **30/06 23:59** | Khóa tháng 06/2026 | Đối chiếu hàng tồn, giá vốn, doanh thu thuần, công nợ và dòng tiền theo số kiểm soát cuối kỳ. |

**Ghi chú về nhà cung cấp và kho:** hồ sơ **NCC-88** có cùng DK08 với NCC-08 nhưng tài khoản khác chỉ được phép đi qua quy trình xác minh, không tự tạo nhà cung cấp độc lập để lách kiểm soát. Trong ca chính, sau HOLD-08 người có thẩm quyền chỉ cho tiếp tục **PO-08 cũ**, không mở quyền đặt hàng mới. Các phép thử hóa đơn sai **61 chiếc** hoặc kiểm kê/lấy thiếu là **nhánh độc lập phải reset dữ liệu**; không cộng chúng vào số cuối tháng.

#### So sánh thời điểm nghiệp vụ thay vì thời điểm nhận thông điệp

Đơn mua PO-08 có lịch nhận đợt đầu **04/06** và đợt hai **06/06**; GR-81 nhận đúng hạn **60 chiếc**, GR-82 nhận **40 chiếc** vào **07/06**, trễ một ngày. Với định nghĩa tỷ lệ giao đúng hạn **theo số chiếc** của ca này, kết quả là \(60/100=60\%\). Không được thay bằng tỷ lệ “một trong hai lần giao” hoặc lấy ngày nhập ERP để đánh giá giao đúng hạn mà không ghi rõ đã đổi mẫu số/phương pháp.

Với vận tải đầu ra, phải ghi riêng **giờ hẹn đã được khách duyệt**, **giờ khách thực nhận** và **giờ ERP nhận phiếu xuất**:

| Chuyến | Hẹn ban đầu | Hẹn được duyệt gần nhất | Khách nhận | Sai lệch so với hẹn mới nhất | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| **FO-81** | 10/06 10:00 | 10/06 10:00 | **10/06 09:50** | **Sớm 10 phút** | 10/06 08:05 |
| **FO-82** | 10/06 11:00 | 11/06 11:00 | **11/06 11:20** | **Trễ 20 phút** | 12/06 07:30 |

Khách đã duyệt dời hẹn FO-82 lúc **09:00 ngày 10/06**. So với hẹn ban đầu, chuyến này trễ **24 giờ 20 phút**, nhưng so với hẹn được duyệt gần nhất chỉ trễ **20 phút**. Phiếu DL-82 xuất thực lúc **08:30 ngày 11/06**, đến ERP lúc **07:30 ngày 12/06** nên **độ trễ đồng bộ là 23 giờ**. Hai chỉ tiêu “trễ giao hàng” và “trễ ghi nhận chứng từ” đo hai việc khác nhau; khi ánh xạ trạng thái giữa sản phẩm phải lưu cả thời điểm thực và thời điểm hệ thống nhận.

### 7.2. Bản đồ tham chiếu chứng từ qua mua – bán – thu tiền

~~~text
PR-08
  └─ PO-08 / NCC-08 / 100 chiếc
      ├─ GR-81 / IV-81 / 60 chiếc / 6.000.000 / HU-81 / A01
      ├─ GR-82 / IV-82 / 40 chiếc / 4.000.000 / HU-82 / A02
      └─ IN-08 / cước mua VC-01 / 1.000.000 phân bổ 100 chiếc

SO-08 / KH-08 / 75 chiếc / 12.000.000
  ├─ DL-81 / FO-81 / 50 chiếc / A01
  ├─ DL-82 / FO-82 / 25 chiếc / A02
  ├─ AR-08 / hóa đơn chung / 12.000.000
  │   ├─ RT-08 / 5 chiếc / nhập HU-RT08 / A02
  │   ├─ CM-08 / giảm AR 800.000
  │   └─ RC-08 / thu 8.000.000
  └─ Còn phải thu KH-08 / 3.200.000

PAY-08 / ngân hàng giả lập
  ├─ P1 / IV-81 + IV-82 / BK-81 / 10.000.000
  └─ P2 bị trả → PAY-08R:P2R / IN-08 / BK-82 / 1.000.000
~~~

Một ERP có thể hỗ trợ liên kết nhiều hóa đơn/phiếu trực tiếp bằng quan hệ dòng, ERP khác phải truy qua bảng liên kết hoặc báo cáo lịch sử. **Đánh giá khả năng truy vết** bằng việc chứng minh từ AR-08 ngược về **DL-81 và DL-82**, và từ kho L8 đến **GR-81, GR-82, RT-08**; không bắt buộc mọi hệ thống có màn hình giống nhau.

### 7.3. Số lượng và giá trị tồn sau trả hàng

Sau khi nhập đủ 100, giao 75 và nhận trả 5 chiếc:

\[
\text{Tồn cuối kỳ} = 100-50-25+5 = 30\ \text{chiếc}.
\]

Vị trí/kiện cần đối chiếu:

| Vị trí | Kiện | Số cuối kỳ của HH-08/L8 |
|---|---|---:|
| **A01** | **HU-81** | **10 chiếc** |
| **A02** | **HU-82** | **15 chiếc** |
| **A02** | **HU-RT08** | **5 chiếc** |
| **Tổng K01/L8** | | **30 chiếc** |

Với nhận lại RT-08, cần giữ **kiện hàng trả riêng** về mặt truy vết, kể cả khi hàng đủ điều kiện bán. Nếu giao diện một ERP gộp số lượng theo vị trí thành A02 = 20 chiếc, phải kiểm tra cấp chi tiết kiện/lô để chứng minh 15 + 5; không khẳng định sai chỉ dựa vào báo cáo tổng tồn vị trí.

### 7.4. Phân bổ cước mua và đối chứng giá vốn

IN-08 ngày 15/06 là **cước mua** của VC-01 trị giá **1.000.000 VND**. Cước được phân bổ cho **toàn bộ 100 chiếc lô HH-08**:

\[
\text{Cước phân bổ mỗi chiếc}
=\frac{1.000.000}{100}=10.000\ \text{VND/chiếc}.
\]

Do đó **giá vốn kinh tế sau phân bổ = 110.000 VND/chiếc**. Hàng bán ròng là **75 − 5 = 70 chiếc**, còn lại **30 chiếc**.

| Chỉ tiêu | Phép tính | Kỳ vọng |
|---|---|---:|
| Giá mua ban đầu | 100 × 100.000 | **10.000.000 VND** |
| Cước mua tăng giá vốn lô | 100 × 10.000 | **1.000.000 VND** |
| Tổng giá trị hàng mua sau cước | 10.000.000 + 1.000.000 | **11.000.000 VND** |
| Hàng bán thuần | 75 − 5 | **70 chiếc** |
| Giá vốn thuần | 70 × 110.000 | **7.700.000 VND** |
| Giá trị tồn cuối kỳ | 30 × 110.000 | **3.300.000 VND** |
| Đối soát giá trị | 7.700.000 + 3.300.000 | **11.000.000 VND** |

Điểm khác nhau quan trọng giữa các sản phẩm có thể nằm ở **cách phân bổ landed cost cho phần đã xuất bán** và thời điểm ghi sổ điều chỉnh. Nếu sản phẩm chỉ tăng giá trị 30 chiếc đang tồn lên 300.000 VND mà không làm rõ **700.000 VND thuộc 70 chiếc đã bán**, báo cáo giá vốn chưa đáp ứng yêu cầu đối chứng. Các ERP có thể dùng chứng từ định giá lại, phân bổ chi phí hoặc bút toán điều chỉnh tùy phương pháp tính giá; đánh giá theo kết quả cùng kỳ và lịch sử bút toán hợp lệ.

### 7.5. Doanh thu, cước bán, công nợ và tiền cuối kỳ

| Chỉ tiêu | Phép tính/nguồn | Kỳ vọng ca chính |
|---|---|---:|
| Doanh thu trước trả hàng | SO-08, 75 × 160.000 | **12.000.000 VND** |
| Giảm doanh thu do RT-08/CM-08 | 5 × 160.000 | **800.000 VND** |
| **Doanh thu thuần** | 12.000.000 − 800.000 | **11.200.000 VND** |
| **Giá vốn thuần** | 70 × 110.000 | **7.700.000 VND** |
| **Lãi gộp** | 11.200.000 − 7.700.000 | **3.500.000 VND** |
| Cước giao khách FO-81 + FO-82 | **650.000 + 450.000** | **1.100.000 VND** chi phí bán hàng |
| **Kết quả sau cước bán của ca** | 3.500.000 − 1.100.000 | **2.400.000 VND** |
| **Phải thu KH-08** | 12.000.000 − 800.000 − 8.000.000 | **3.200.000 VND** |
| **Phải trả NCC-08** | 10.000.000 − 10.000.000 | **0** |
| **Phải trả VC-01** | 1.000.000 − 1.000.000 | **0** |
| **Phải trả VC-02** | 1.100.000 chưa chi | **1.100.000 VND** |
| **Tiền cuối kỳ** | 20.000.000 − 11.000.000 + 8.000.000 | **17.000.000 VND** |

Với cước giao khách, FO-81 chở **50 kg**, FO-82 chở **25 kg** (mỗi chiếc 1 kg, xe tối đa 50 kg). Mỗi chuyến có phí **200.000 + 8.000/kg thực giao + phụ phí 50.000**, nên:

- FO-81: \(200.000 + 50\times8.000 + 50.000 = 650.000\) VND.
- FO-82: \(200.000 + 25\times8.000 + 50.000 = 450.000\) VND.
- Tổng chấp nhận là **1.100.000 VND**; yêu cầu **1.150.000 VND** của VC-02 có **50.000 VND phụ phí bị lặp**, phải sửa trước khi ghi nhận là công nợ hợp lệ.

**Không cộng cước bán VC-02 vào hàng tồn** hoặc vào IN-08: cước mua 1.000.000 mới được phân bổ cho 100 chiếc theo giả định của ca.

### 7.6. Bảng cân đối giản lược sau kết chuyển

Kiểm tra rằng các nền tảng đưa ra kết quả kinh tế nhất quán sau chốt kỳ, dù cấu trúc tài khoản và các bút toán trung gian khác nhau:

| Tài sản | Số tiền | Nguồn vốn và kết quả | Số tiền |
|---|---:|---|---:|
| Tiền cuối kỳ | 17.000.000 | Phải trả VC-02 | 1.100.000 |
| Phải thu KH-08 | 3.200.000 | Vốn đầu kỳ | 20.000.000 |
| Hàng tồn HH-08/L8 | 3.300.000 | Kết quả kỳ theo phạm vi ca | 2.400.000 |
| **Tổng** | **23.500.000** | **Tổng** | **23.500.000** |

Đây là **sổ giản lược của tình huống học tập**, chưa chứa mọi tài khoản và nghiệp vụ có thể có trong một doanh nghiệp thực. Không dùng nó để suy đoán hệ thống nào hỗ trợ hoặc không hỗ trợ một chuẩn mực kế toán cụ thể.

## 8. Ba nhánh đối chứng độc lập giúp phát hiện lỗi ánh xạ

Các nhánh dưới đây được chạy trên **bản reset riêng**. Chúng **không làm thay đổi** số lượng 30 chiếc, AR 3.200.000 VND hoặc các chỉ tiêu cuối kỳ của ca chính.

### 8.1. Giữ hóa đơn sai 61 chiếc – phân biệt “draft” và “posted”

Khi **GR-81 chỉ nhận 60 chiếc**, thử nhập một hóa đơn mua **61 chiếc** với đơn giá **100.000 VND**, dung sai số lượng **0**:

| Quan sát cần có | Kỳ vọng |
|---|---|
| Hóa đơn đề xuất | **61 chiếc = 6.100.000 VND** |
| Lượng được nhận hợp lệ | **60 chiếc = 6.000.000 VND** |
| Sai lệch | **1 chiếc = 100.000 VND** |
| Trạng thái kiểm soát | Bản 61 chiếc **bị giữ/chưa được ghi nhận hợp lệ**, có lý do và người xử lý |
| Hóa đơn đúng | Chỉ bản **60 chiếc** đủ điều kiện ghi theo chính sách |
| Kiểm tra trùng | Không hạch toán trùng cùng nhà cung cấp, số hóa đơn và giá trị |

Từng sản phẩm có thể gọi trạng thái lỗi là *draft*, *on hold*, *blocked*, *exception* hoặc một nhãn khác tùy cấu hình. So sánh **có được ghi AP 6,1 triệu hay không**, ai được phép xử lý và log ra sao; không buộc một hệ thống phải hiển thị cùng chữ “Blocked”.

### 8.2. HOLD-08 – tách khóa đối tác khỏi nghĩa vụ PO cũ

Ngày **05/06**, có yêu cầu đổi thông tin tài khoản NCC-08 nên phát sinh **HOLD-08**. Hãy kiểm tra bốn khía cạnh riêng:

1. **Đặt mua mới:** yêu cầu đặt thêm **10 chiếc** ở M01 bị chặn.
2. **Đơn cũ:** **40 chiếc** còn mở của **PO-08** không tự biến mất; được phép nhận tiếp sau **trưởng mua phê duyệt**, không đồng nghĩa mở quyền đặt mới.
3. **Công nợ và thanh toán:** khoản **6.000.000 VND** đã ghi cho IV-81 vẫn được bảo toàn; thanh toán bị khóa **độc lập** đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào **16/06**; hồ sơ tài khoản mới bị bác, tiếp tục dùng tài khoản cũ.
4. **Phân quyền:** người đề nghị đổi tài khoản **không được tự gỡ khóa**. NCC-88 trùng DK08 phải được xác minh trước khi tạo/duyệt hồ sơ.

Không đánh đồng *supplier purchasing block*, *invoice hold* và *payment block*. Chúng ảnh hưởng **những nghiệp vụ khác nhau** và có chủ phê duyệt khác nhau. Trong một nhánh riêng, nếu chỉ chặn **IV-81** thì **IV-82** vẫn có thể được đề xuất khi không còn khóa cấp đối tác. Trạng thái một hóa đơn không tự lan sang mọi giao dịch của nhà cung cấp.

### 8.3. Gửi lại tác vụ kho và chậm nhận thông điệp

Khi xác nhận **DL-82** giao **25 chiếc**, máy quét gửi lại **cùng tác vụ lấy hàng**. Bất kỳ ERP hoặc WMS tích hợp nào được thử phải chứng minh không xuất thêm 25 chiếc khi nhận lại cùng ID tác vụ. Tương tự, gửi lại **RT-08** không được nhập thêm 5 chiếc hoặc tạo chứng từ giảm phải thu lần hai.

DL-82 **xuất thực ngày 11/06**, nhưng phiếu xuất của kho thuê ngoài mới về ERP lúc **07:30 ngày 12/06**, trước AR-08 lúc **08:00** và RT-08 lúc **10:00**. So sánh hai cột thời gian:

- **Thời điểm sự kiện nghiệp vụ thực tế:** 11/06, dùng để truy vết giao và chính sách phát sinh chứng từ.
- **Thời điểm ERP nhận/ghi thông điệp:** 12/06 07:30, dùng để đánh giá độ trễ đồng bộ và xử lý *in-flight*.

Không dùng ngày ERP nhận dữ liệu để tự tạo một chuyến giao **FO-82** thứ hai. Thời điểm kế toán ghi sổ cần được xác minh theo quy tắc khóa kỳ, quyền và cấu hình hệ thống.

## 9. Đối chiếu thanh toán: ACK không phải là giao dịch đã trả

Trong **mô phỏng PAY-08** tại môi trường thử, NV-LAP lập lô thanh toán ngày **18/06**; NV-DUYET phê duyệt tổng **11.000.000 VND** cho:

- **P1:** IV-81 và IV-82 của **NCC-08**, tổng **10.000.000 VND**.
- **P2:** IN-08 của **VC-01**, **1.000.000 VND**.

| Giờ | Kết quả giả lập | Trạng thái đúng để so sánh |
|---|---|---|
| **09:00** | ACK-08 xác nhận đã nhận tệp | **Chưa** đồng nghĩa hai khoản tiền đã ra ngân hàng và được đối soát. |
| **09:03** | Mất phản hồi P1; P2 bị trả do sai mã thụ hưởng | **P1** cần tra cứu theo mã gốc, không gửi lại cả lô; **P2** chưa thanh toán, IN-08 còn mở. |
| **09:10** | **BK-81** ghi nợ **10.000.000** cho P1 | Đối soát và đóng đúng hai hóa đơn NCC-08 **một lần**. |
| **10:00** | Sửa mã VC-01 và duyệt **PAY-08R:P2R** tham chiếu P2 | Lịch sử P2 bị trả được giữ; không tạo IV/IN mới. |
| **10:15** | **BK-82** ghi nợ **1.000.000** cho P2R; thông báo được gửi lại | Chỉ nhận **một** giao dịch cho BK-82, tổng thực chi **11.000.000**. |

Khi so sản phẩm, tách **trạng thái lô**, **trạng thái từng lệnh**, **trạng thái phản hồi ngân hàng**, **chứng cứ sao kê**, **số dư AP** và **bút toán tiền**. Giao diện hiển thị “Sent” hoặc “Accepted” không đủ chứng minh sổ kế toán đã trả tiền; chỉ báo đã xử lý khi có bằng chứng được chấp nhận theo quy trình. **Không dùng tài khoản ngân hàng thật** trong lab.

## 10. Nguyên tắc so sánh trạng thái theo ba chiều

Để tránh suy diễn từ tên nhãn, mỗi chứng từ nên có ba câu trả lời độc lập:

1. **Trạng thái vòng đời:** đã tạo, chờ duyệt, được duyệt, đã hủy, đã kết thúc, còn ngoại lệ?
2. **Tiến độ thực hiện:** lượng đã nhận/giao/lập hóa đơn/thanh toán và lượng còn mở là bao nhiêu?
3. **Hiệu lực kế toán:** có chứng từ được ghi sổ hay mới là dự thảo? ngày ghi sổ, tài khoản, kỳ và bút toán nào?

### Ma trận đọc nhãn “hoàn tất”

| Đối tượng | “Hoàn tất” về điều gì? | Không suy ra được điều gì nếu thiếu bằng chứng |
|---|---|---|
| **PO-08** | Quy trình duyệt hoặc số lượng nhận mua đã hoàn thành tùy màn hình | Không suy ra NCC-08 đã được thanh toán hoặc chứng từ cước mua đã phân bổ |
| **GR-81** | Nhận thực tế 60 chiếc đã được ghi nhận | Không suy ra toàn bộ 100 chiếc của PO đã nhận |
| **IV-81** | Hóa đơn được phê duyệt/ghi sổ theo trạng thái | Không suy ra đã trả tiền nếu AP vẫn còn mở |
| **DL-82** | 25 chiếc đã xuất/giao theo sự kiện kho | Không suy ra ERP đã nhận thông điệp ngay ngày 11/06 |
| **AR-08** | Hóa đơn bán 12 triệu được lập/ghi sổ | Không suy ra khách đã thanh toán hoặc trả hàng đã xử lý |
| **RT-08/CM-08** | Trả hàng và giảm công nợ đã được ghi nhận | Không suy ra kiện trả đã hòa chung với kiện hàng mới |
| **PAY-08** | Lô đã gửi/được ngân hàng nhận | Không suy ra từng P1/P2 đều đã chi xong |

Trong báo cáo lab nên lưu **nhãn giao diện gốc** để hỗ trợ đào tạo người dùng, nhưng quyết định fit-gap và nghiệm thu dựa trên **ngữ nghĩa chuẩn**, lượng/giá trị và bằng chứng hạch toán.

## 11. Phân biệt kết quả thử nghiệm với khả năng theo tài liệu

Một bản so sánh đủ tin cậy cần chỉ ra **bằng chứng có được từ đâu**. Không phải phòng lab nào cũng có môi trường SAP hoặc Dynamics đầy đủ, đặc biệt với tích hợp kho thuê ngoài, ngân hàng giả lập và quyền kế toán.

| Mức bằng chứng | Cách ghi | Có thể kết luận |
|---|---|---|
| **Đã chạy trực tiếp trên môi trường cấu hình phù hợp** | `TESTED` + phiên bản, bước chạy, ID chứng từ, số thực tế, ảnh/log/xuất GL | Kết quả của **kịch bản đó trong cấu hình đó**; có thể dùng đối chứng |
| **Đối tác trình diễn nhưng chưa trao quyền kiểm tra** | `DEMO_OBSERVED` + mô tả điều kiện demo và ảnh/bản ghi | Khả năng quan sát tại demo; cần xác minh độ lặp lại và phạm vi |
| **Chỉ xác nhận qua tài liệu chính thức** | `DOC_ONLY` + phiên bản, đường dẫn/trích dẫn và ngày đọc | Có tài liệu mô tả chức năng; **chưa xác nhận chạy TM-08** |
| **Phân tích hoặc giả định giải pháp** | `HYPOTHESIS` + người đưa giả định và cách kiểm chứng | Mục cần điều tra, không được tính là đạt |
| **Chưa chạy hoặc môi trường bị chặn** | `NOT_TESTED` / `BLOCKED` + nguyên nhân | Không có kết luận tính năng/khả năng đáp ứng |
| **Thực chạy nhưng không đạt tiêu chí** | `FAILED` + kết quả sai, bước tái hiện, tác động và defect/gap ID | Có khoảng trống cần giải quyết hoặc điều kiện cấu hình sai |

Không ghi “SAP và Dynamics đều PASS” chỉ dựa trên bảng đối tượng ở mục 4. Nếu chưa có môi trường và bằng chứng, cả hai phải giữ `DOC_ONLY` hoặc `NOT_TESTED` theo tình huống. Tương tự, không tự nhận Odoo hoặc ERPNext đã đạt nếu chưa thực sự chạy `CP-GR81-IV81`.

### So sánh công bằng không đồng nghĩa cấu hình y hệt

Sản phẩm có thể dùng mô hình thiết kế khác nhau. Ví dụ, một hệ thống hỗ trợ lô/kiện bằng phân hệ kho nâng cao hoặc mở rộng được cấp phép. Khi đánh giá, phải phân biệt:

- **Cùng yêu cầu nghiệp vụ:** chứng minh 60 chiếc tại K01/L8, truy ngược kiện HU-81 và PO-08.
- **Khác cơ chế thực hiện:** đối tượng, cấu hình, license, workflow, sổ trung gian hoặc báo cáo khác.
- **Tác động thực tế:** công bổ sung, phụ thuộc bên thứ ba, kiểm soát, rủi ro nâng cấp, tài liệu vận hành và TCO.

Nếu cần viết tùy biến để đạt yêu cầu, phải báo **khả năng đạt sau giải pháp bổ sung**, không đánh dấu bằng kết quả *out-of-the-box*.

## 12. Phân tích chênh lệch và tiêu chí lựa chọn giải pháp

### 12.1. Phân loại chênh lệch theo bản chất

| Kết quả lab | Phân loại đúng | Hành động tiếp theo |
|---|---|---|
| Nhãn trạng thái hoặc đường dẫn menu khác nhưng số và chứng từ khớp | **Khác giao diện/thuật ngữ** | Ánh xạ tên, tài liệu đào tạo, không tự tạo gap chức năng |
| Có stock ledger đúng nhưng GL chưa phát sinh do cấu hình kế toán định kỳ | **Khác chính sách/cấu hình** | Đối chiếu yêu cầu kế toán và cấu hình mục tiêu trước khi kết luận |
| Nhận 60 nhưng PO đóng toàn bộ, mất 40 còn mở | **Sai kết quả nghiệp vụ** nếu không có hủy hợp lệ | Kiểm tra cấu hình, quyền, dữ liệu và ghi defect/gap |
| Hóa đơn 61 chiếc vẫn được chấp nhận khi ngưỡng dung sai là 0 | **Sai kiểm soát matching** | Kiểm tra ngưỡng, workflow và cơ chế chặn ghi sổ |
| Gửi lại DL-82 làm trừ kho thêm 25 chiếc | **Sai tính toàn vẹn tích hợp** | Thiết kế idempotency và chạy kiểm thử hồi quy |
| Có AP 6 triệu nhưng không truy được IV-81 về PO/GR | **Thiếu truy vết/kiểm soát** | Kiểm tra liên kết chứng từ, báo cáo, công cụ audit hoặc phần bổ sung |
| Chênh lệch landed cost 700.000 với phần đã bán | **Sai phân bổ giá vốn/khác chính sách hạch toán** | Xác nhận phương pháp định giá, kỳ và cơ chế phân bổ cho hàng đã xuất |
| Chưa được cấp môi trường hoặc module | **Thiếu điều kiện kiểm thử** | Ghi `BLOCKED`, yêu cầu đầu vào, không chấm sản phẩm thất bại |

### 12.2. Đề xuất trọng số đánh giá

Trọng số dưới đây **chỉ là ví dụ phương pháp**, cần thống nhất với doanh nghiệp trước khi chấm:

| Tiêu chí | Trọng số minh họa | Bằng chứng tối thiểu |
|---|---:|---|
| Đúng lượng và trạng thái phần còn mở | 20% | PO-08, GR-81: 100/60/40 |
| Truy vết chứng từ và chống trùng | 20% | PO → GR → IV, bản lặp không tăng lượng/nợ |
| Đúng AP, tồn và GL | 25% | 6 triệu sau GR-81 + IV-81; kết quả cả kỳ sau cước |
| Kiểm soát quyền, chặn và đối chiếu ngoại lệ | 15% | Invoice 61 bị giữ; HOLD-08 và quyền mở lại theo quy tắc |
| Dễ vận hành, mở rộng và giảm công triển khai | 10% | Tài liệu cấu hình, báo cáo chênh lệch và nhu cầu bổ sung |
| Nguồn lực, chi phí triển khai và vận hành | 10% | Ước tính hợp đồng, license, hỗ trợ và bảo trì |
| **Tổng** | **100%** | |

Không cho một phương án điểm tối đa chỉ vì **một màn hình nhìn quen**. Các điều kiện kiểm soát trọng yếu như không hạch toán trùng, không mất 40 chiếc còn mở và đối soát AP đúng có thể được quy định thành **điều kiện loại trừ** dù điểm tổng hợp vẫn cao. Với hạng mục `DOC_ONLY` hoặc `BLOCKED`, báo cáo cần giữ trạng thái thiếu bằng chứng; không tự điền điểm như đã chạy.

## 13. Từ lab đến yêu cầu triển khai, SIT/UAT và cutover

### 13.1. Chuyển phát hiện thành yêu cầu có thể kiểm thử

Ví dụ phát hiện “ERP không hiển thị cùng nhãn *Partially Received*” **không đủ** để tạo yêu cầu tùy biến. Hãy viết yêu cầu theo hành vi:

> Khi PO-08 gồm 100 chiếc HH-08 và GR-81 tiếp nhận 60 chiếc hợp lệ, hệ thống phải giữ 40 chiếc chưa nhận, cung cấp báo cáo tồn L8/K01 tăng đúng 60 chiếc, hỗ trợ lập hóa đơn IV-81 theo 60 chiếc được nhận, và truy vết từ hóa đơn về chứng từ nhận và dòng PO.

Đây là tiêu chí trung lập sản phẩm, có thể đưa vào fit-gap, thiết kế, test case hoặc SOW nghiệm thu.

### 13.2. Bộ ca kiểm thử truy vết theo kết quả

| Test ID | Sự kiện/kích hoạt | Kỳ vọng kiểm soát | Bằng chứng |
|---|---|---|---|
| **LAB-01** | Tạo PO-08 100 chiếc | Đơn được duyệt; chưa có stock/AP từ việc tạo đơn | PO và sổ tại mốc trước receipt |
| **LAB-02** | GR-81 nhận 60 | K01/L8 +60; PO còn 40; giá trị 6 triệu trước cước | GR, stock ledger, PO dòng, GL nếu phù hợp |
| **LAB-03** | IV-81 đúng 60 | AP NCC-08 mở 6 triệu; liên kết GR/PO | IV, AP subledger, GL và liên kết |
| **LAB-04** | Nhập thử IV-81 61 chiếc ở nhánh reset | Dung sai 0 chặn 1 chiếc vượt, không làm AP sai | Trạng thái hold, log kiểm soát và bút toán không phát sinh |
| **LAB-05** | HOLD-08, thử mua mới 10 chiếc | Chặn đơn mới; vẫn bảo toàn 40 chiếc của PO cũ và AP 6 triệu | Lý do chặn, quyền, PO, AP |
| **LAB-06** | GR-82 + IV-82 sau duyệt | Tổng nhận 100; AP NCC-08 là 10 triệu trước khi trả | PO, hai GR, hai IV, stock/AP |
| **LAB-07** | DL-82 gửi lại cùng ID tác vụ | Không xuất kho lần hai; lượng còn hợp lý | Log WMS/ERP và lịch sử stock |
| **LAB-08** | RT-08 gửi lại | Chỉ nhập lại 5, giảm AR 800.000 đúng một lần | RMA, stock, CM và AR |
| **LAB-09** | IN-08 phân bổ cước | 30 chiếc cuối trị giá 3,3 triệu, giá vốn 7,7 triệu | Landed-cost evidence, valuation, COGS |
| **LAB-10** | PAY-08 có P1 mất phản hồi, P2 bị trả | Không chi trùng, chỉ hai debit bank 10+1 triệu | Payment IDs, BK-81/BK-82, AP/GL |
| **LAB-11** | Khóa kỳ 30/06 23:59 | AR 3,2 triệu, AP VC-02 1,1 triệu, cash 17 triệu, bảng cân 23,5 triệu | Báo cáo đối soát và chứng từ nguồn |

Khi dùng trong SIT/UAT, mỗi ca phải nêu **tiền điều kiện, dữ liệu gốc, trạng thái trước, bước chạy, kết quả thực tế, kết quả mong đợi, ảnh/log, người thực hiện và người chấp nhận**. Chạy lại lỗi phải dùng phiên bản phần mềm/cấu hình được ghi rõ, không xóa lịch sử.

### 13.3. Ảnh hưởng của dữ liệu chuyển đổi và cutover

Khi chuyển sang một ERP mới, nếu **GR-81 đã được hạch toán tại hệ thống cũ**, cần xác định doanh nghiệp chuyển:

- **PO-08 còn mở 40 chiếc** và những dòng đã nhận nào vẫn cần tham chiếu.
- **Tồn vật lý và giá trị HH-08/L8** ở mốc chuyển đổi, có chi tiết lô/kiện/vị trí theo phạm vi.
- **IV-81/AP 6.000.000** như chứng từ còn mở hoặc opening balance, theo phương pháp được kế toán duyệt.
- **Lịch sử PO/GR/IV** cho truy vết mà không tự thực thi lại việc nhận hàng hoặc ghi AP.
- **Tài khoản trung gian và chứng từ đang bay** nếu có; chọn một nơi ghi sổ gốc theo từng thời điểm.

**Không vừa nhập opening AP 6 triệu vừa hạch toán lại IV-81 như hóa đơn mới** làm tăng phải trả thêm 6 triệu. Tương tự, không nhận lại GR-81 từ hệ thống tích hợp rồi cộng tồn thêm 60 chiếc nếu tồn đầu kỳ ERP mới đã chứa số đó. Ghi cut-off rõ ngày/giờ, người xác nhận và cách xử lý thông điệp đến muộn; sau migration phải kiểm tra cả **giá trị lẫn liên kết chứng từ**.

## 14. Bài tập lab: tự lập ma trận đối chứng cho bốn nền tảng

**Đề bài:** Bạn là nhóm lựa chọn giải pháp ERP cho **TM01**. Nhiệm vụ là chuẩn bị tài liệu để doanh nghiệp so Odoo, ERPNext, SAP S/4HANA và Dynamics 365 mà không đánh giá theo tên màn hình. Nhóm có quyền chạy thử Odoo và ERPNext trong môi trường cô lập; thông tin SAP/Dynamics mới ở mức tài liệu hoặc demo nếu chưa có môi trường phù hợp.

Sử dụng **id `thuong-mai`**, đúng dữ kiện **PO-08 ngày 02/06**, **GR-81/IV-81 ngày 04/06**, **HH-08**, **NCC-08**, **TM01**, **K01**, **L8** và đơn giá **100.000 VND/chiếc**, thuế/chiết khấu/FX bằng **0**. Dừng tại **`CP-GR81-IV81`**, chưa nhập GR-82, IN-08 hay SO-08.

1. Viết bảng đối chiếu các đối tượng **PO, receipt, supplier invoice, stock ledger, AP và GL** ở từng nền tảng. Với các mục chưa có quan sát, ghi `DOC_ONLY` hoặc `NOT_TESTED`, không tự đặt kết quả.
2. Xác định trạng thái **duyệt PO**, **nhận một phần**, **đã có hóa đơn cho phần nhận** và **chưa trả tiền** trên cùng một dòng nghiệp vụ.
3. Tính **số đã nhận, số còn nhận, giá trị đã nhận và AP còn mở** tại checkpoint. Cho biết nếu chỉ mới nhận hàng mà chưa ghi IV-81 thì kết quả kế toán nào có thể khác và cần lấy bằng chứng nào.
4. Ở phép thử **độc lập** về hóa đơn 61 chiếc, ghi mức lệch và kiểm tra liệu hệ thống có chặn ghi sổ theo dung sai 0 không.
5. Sau khi hoàn tất kiểm thử checkpoint, giải thích cách kiểm tra cước mua **IN-08 ngày 15/06** để cuối kỳ có **30 chiếc tồn**, **3.300.000 VND tồn** và **7.700.000 VND giá vốn**. Nêu lý do không gộp cước bán vào hàng tồn.
6. Đề xuất ít nhất ba **bằng chứng bắt buộc** để người khác có thể tái thực hiện, và hai tình huống mà bạn phải đánh dấu `BLOCKED` thay vì tuyên bố hệ thống không đáp ứng.

### Mẫu bảng học viên cần điền

| Tiêu chí chuẩn tại `CP-GR81-IV81` | Kỳ vọng TM-08 | Odoo: quan sát + chứng cứ | ERPNext: quan sát + chứng cứ | SAP: tài liệu/demo/test | Dynamics: tài liệu/demo/test |
|---|---|---|---|---|---|
| Đặt / đã nhận / còn nhận | 100 / 60 / 40 chiếc | … | … | … | … |
| Chứng từ nhận và tham chiếu PO-08 | GR-81, 60 chiếc | … | … | … | … |
| Lô/vị trí/kiện | L8 / A01 / HU-81 | … | … | … | … |
| IV-81 hợp lệ | 60 chiếc, 6.000.000 | … | … | … | … |
| AP NCC-08 còn mở | 6.000.000 | … | … | … | … |
| Bút toán/tồn kho theo chính sách | 6.000.000 giá trị hàng nhận | … | … | … | … |
| Trạng thái / tham chiếu / quyền | Có thể truy vết và kiểm tra | … | … | … | … |
| Mức bằng chứng | Ghi TESTED/DOC_ONLY/... | … | … | … | … |

### Gợi ý tự đối chiếu

Tại `CP-GR81-IV81`, kết quả về **ngữ nghĩa** phải là **đặt 100**, **nhận 60**, **còn nhận 40**, **giá trị nhận 6 triệu**, **hóa đơn hợp lệ 6 triệu**, **AP NCC-08 6 triệu chưa trả**; không có cước mua 1 triệu ngày 15/06 hoặc doanh thu SO-08 tại checkpoint.

Trong phép thử hóa đơn 61 chiếc, mức lệch **1 chiếc × 100.000 = 100.000 VND**. Bản sai phải được giữ lại để xử lý, không ghi AP 6,1 triệu như chứng từ khớp. Sau chuỗi ca chính, số cuối kỳ là **30 chiếc × 110.000 = 3.300.000 VND**, giá vốn hàng bán thuần **70 × 110.000 = 7.700.000 VND** và cước bán **1.100.000 VND** hạch toán riêng. Cách đạt kết quả có thể khác theo cấu hình, nhưng phép so cần truy được chứng từ và sổ.

Bằng chứng tối thiểu nên có: **phiên bản/cấu hình**, **ID chứng từ và lịch sử tham chiếu**, **báo cáo stock–AP–GL ở đúng checkpoint** cùng ngày/giờ. Ví dụ `BLOCKED`: chưa có quyền ghi hóa đơn/GL hoặc môi trường chưa bật kho/định giá tương đương; đây là thiếu điều kiện thử, không phải chứng minh sản phẩm thiếu tính năng.

## 15. Checklist trước khi dùng báo cáo lab để ra quyết định

- [ ] Cùng **TM01/M01/K01**, HH-08, NCC-08, VND, đơn vị chiếc và cùng thời điểm so.
- [ ] Ghi phiên bản, edition, phân hệ, chính sách invoice theo hàng nhận và cấu hình định giá của từng sản phẩm.
- [ ] Điểm dừng `CP-GR81-IV81` được chụp **trước GR-82** và trước các nghiệp vụ khác.
- [ ] Có đối chiếu **100 đặt, 60 nhận, 40 còn mở, giá trị nhận 6 triệu, IV-81/AP 6 triệu**.
- [ ] Chứng từ/ID nội bộ của sản phẩm được ánh xạ với các mã TM-08, không giả định ID các sản phẩm giống nhau.
- [ ] Trạng thái workflow, lượng thực hiện và trạng thái hạch toán được ghi thành các cột khác nhau.
- [ ] Kiểm tra được **mức dòng** PO → GR → IV; stock/lô/kiện và AP/GL liên kết theo chính sách.
- [ ] Tách riêng số trước invoice, sau invoice, sau cước và cuối kỳ; không dùng hai mốc khác nhau để so.
- [ ] Các nhánh **IV-81 sai 61 chiếc, HOLD-08, retry DL-82/RT-08, PAY-08** có dữ liệu reset hoặc dấu vết độc lập.
- [ ] Các mức `TESTED`, `DOC_ONLY`, `HYPOTHESIS`, `NOT_TESTED`, `BLOCKED`, `FAILED` được dùng trung thực và có nguồn chứng cứ.
- [ ] Mọi khác biệt đã được phân loại **thuật ngữ / cấu hình / chức năng / kiểm soát / thiếu điều kiện test**, có chủ xử lý.
- [ ] Các tiêu chí trọng yếu về số liệu, chống trùng và quyền không bị che khuất bởi điểm số đánh giá giao diện.
- [ ] Phát hiện được chuyển thành yêu cầu fit-gap, SIT/UAT, điều kiện nghiệm thu và kế hoạch chuyển dữ liệu/cutover có thể kiểm chứng.

## Kết luận

So sánh ERP đúng bản chất là **so cùng một sự kiện, cùng phạm vi, cùng thời điểm và cùng kết quả nghiệp vụ – kế toán**. Với checkpoint **GR-81/IV-81** của ca **TM-08 (`thuong-mai`)**, kết quả cần giữ nguyên là **PO-08 đặt 100 chiếc, nhận 60 chiếc, còn 40 chiếc, hàng nhận 6.000.000 VND và khoản phải trả NCC-08 6.000.000 VND**, đồng thời truy được mối liên hệ từ đơn mua đến chứng từ kho, hóa đơn và sổ cái. Khi mở rộng đến cuối kỳ, đối soát được hàng tồn, giá vốn, doanh thu, công nợ và tiền, nhưng không dùng kết quả cuối kỳ để thay thế bằng chứng của checkpoint đầu. Ma trận ánh xạ trung lập sản phẩm, hồ sơ cấu hình và phân loại mức chứng cứ giúp doanh nghiệp đánh giá Odoo, ERPNext, SAP và Dynamics một cách có thể kiểm chứng trước khi quyết định thiết kế, tích hợp và nghiệm thu triển khai.
