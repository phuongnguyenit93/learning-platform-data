# Truy inbound delivery qua nhận hàng, kiểm tra chất lượng, cất hàng và cập nhật tồn khi có sai lô hoặc thiếu số lượng

> **Chương:** Quản lý kho SAP EWM  
> **Phạm vi:** SAP_FUNCTIONAL — cấu hình và kiểm chứng quy trình nghiệp vụ SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Tình huống thực hành:** **TM-08**, công ty **TM01**, kho **K01**, hàng **HH-08**, lô **L8**, tháng **06/2026**, múi giờ Việt Nam. Chỉ dùng dữ liệu kho của tình huống này; các nhánh kiểm thử độc lập phải được **đặt lại trạng thái** trước mỗi phép thử.

## 1. Mục tiêu và vấn đề cần giải quyết

Một inbound delivery không đơn thuần là “đã nhận hàng”. Trong kho dùng SAP Extended Warehouse Management (**SAP EWM**), phải phân biệt các bước **thông báo hàng đến / inbound delivery**, **kiểm đếm và nhận hàng**, **goods receipt (GR)**, **kiểm tra chất lượng (QM)**, **xác định handling unit (HU)**, **warehouse task (WT) đưa hàng vào vị trí**, **xác nhận cất hàng** và **đồng bộ tồn về hệ thống quản lý vật tư/kế toán**. Thứ tự, thời điểm posting và trạng thái cụ thể phụ thuộc thiết kế EWM tích hợp hoặc phi tập trung.

Sau bài học, người học có thể:

1. Từ **PO/inbound delivery** truy sang **EWM delivery item**, **HU**, **warehouse task**, **bin**, **stock type/batch**, **material document** và chứng từ FI khi có định giá.
2. Phân biệt lượng **đặt hàng**, **dự kiến nhận**, **thực đếm**, **GR đã ghi**, **đang chờ kiểm**, **được phép sử dụng** và **đã putaway**; không cộng một lượng hàng nhiều lần chỉ vì nó xuất hiện ở nhiều chứng từ.
3. Xử lý có kiểm soát trường hợp **quét nhầm lô**, **nhận thiếu**, **kiểm định giữ một phần lô**, **cất thiếu/nhầm bin** và **quét task lặp**.
4. Đối chiếu số lượng/giá trị tại **EWM ↔ Inventory Management (IM) ↔ FI/GR/IR**, đồng thời nhận diện điểm sai đầu tiên trong document flow.
5. Sử dụng đúng tình huống **TM-08** để giải thích các đợt nhập **GR-81 60 chiếc** và **GR-82 40 chiếc**, trạng thái HU và tồn sau giao/trả hàng, không trộn các nhánh thử riêng.
6. Thiết lập test case và biên bản nghiệm thu có **mã chứng từ, item, batch, HU, stock type, bin, ngày/giờ, user, expected/actual và dấu vết điều chỉnh**.

**Nguyên tắc cốt lõi:** một kiện hàng có thể **đã hiện diện vật lý**, **đã GR**, **chưa được QM cho phép sử dụng** và **chưa xác nhận putaway** cùng lúc. Không kết luận thất thoát hoặc hạch toán sai chỉ bằng cách thấy tồn “available” nhỏ hơn lượng đã nhận. Cần kiểm **đúng chiều tồn, bước nghiệp vụ, thời điểm và khóa tham chiếu**.

Tên mã TM-08/GR-81/GR-82/HU-81 trong bài là **business reference giả lập**. Trong môi trường thực, hệ thống có thể sinh ID khác cho inbound delivery, delivery item, HU, material document, warehouse task hoặc accounting document. Không được dùng mã mẫu như thể đó là ID tài liệu SAP đã được post.

## 2. Bối cảnh TM-08 và ranh giới dữ liệu

### 2.1. Thông số nguồn bắt buộc giữ đúng

| Trường | Dữ kiện của ca TM-08 |
|---|---|
| Công ty | **TM01** |
| Kho | **K01** |
| Hàng hóa | **HH-08**, đơn vị **chiếc** |
| Nhà cung cấp | **NCC-08** |
| Đơn mua | **PO-08**, tạo **02/06/2026**, số lượng **100 chiếc** |
| Đơn giá mua ban đầu | **100.000 VND/chiếc**, tổng PO **10.000.000 VND** |
| Lịch giao hàng | Đợt 1 hẹn **04/06**, đợt 2 hẹn **06/06** |
| Đợt nhận thứ nhất | **GR-81 ngày 04/06**, **60 chiếc** lô **L8**, **HU-81**, bin **A01** |
| Đợt nhận thứ hai | **GR-82 ngày 07/06**, **40 chiếc** cùng lô **L8**, **HU-82**, bin **A02** |
| Hóa đơn mua tương ứng | **IV-81: 6.000.000 VND**; **IV-82: 4.000.000 VND** |
| Vận hành sau nhập | Giao **50 chiếc** từ A01 và **25 chiếc** từ A02; trả lại **5 chiếc** vào HU mới **HU-RT08** tại A02 |
| Quy ước | Ca chính **không có thuế, chiết khấu, chênh lệch tỷ giá**; tồn đầu của ca chính **0** |
| Mốc báo cáo cuối | **30/06/2026 23:59** theo giờ Việt Nam |

**Lưu ý quan trọng về kịch bản:** thực hành ghi các đợt **GR-81/GR-82** nhưng không cấp số **inbound delivery SAP** hoặc warehouse task cụ thể. Bài học hướng dẫn **cách truy ra những ID thực trên hệ thống được cấu hình EWM**, không tự gán “GR-81 chính là inbound delivery number”. Khi dựng test trên SAP, lưu mối nối **PO-08/item → inbound delivery/item → EWM document/item → HU/WT → GR/material document**.

Trong tháng 6, nhà cung cấp giao đợt 2 ngày **07/06**, trễ **một ngày** so với 06/06. Lượng nhận đúng hạn theo số chiếc là **60/100 = 60%**. Đây là KPI lịch giao hàng, **không** phải sai lệch hàng thiếu cuối cùng: sau hai đợt, tổng lượng thực nhận là **100 chiếc**.

### 2.2. Tách ca chính khỏi biến thể

| Nhánh | Dữ kiện được dùng | Có cộng vào số dư ca chính không? |
|---|---|---|
| **Luồng chính** | GR-81 60, GR-82 40; giao 50 + 25; khách trả 5 cùng lô L8 | **Có**: cho phép tính tồn cuối 30 |
| **QM thử riêng** | Đặt lại dữ liệu; tách **HU-82 thành 35 đạt + 5 chờ kiểm**, tổng vật lý vẫn **40** | **Không** cộng lần nữa hoặc tự giảm GR-82 của ca chính |
| **Picking thiếu thử riêng** | Yêu cầu lấy 25 nhưng chỉ lấy **23**, **2 còn mở** | **Không** thay kết quả xuất 25 của luồng chính |
| **Giảm lượng trước GI thử riêng** | Đã lấy 25, khách giảm còn 20, **trả 5 về A02** | **Không** cộng 5 này với hàng trả **RT-08** sau khi đã giao |
| **Quét lặp** | Máy quét gửi lại đúng task lấy 25 hoặc yêu cầu RT-08 gửi lại cùng mã | **Không** được tạo lần xuất/nhập thứ hai |

Các nhánh phải bắt đầu từ **bản sao hoặc trạng thái được reset** theo hướng dẫn thực hành. Không cộng 35/5 của QM, 23/2 của picking, 5 trả về trước xuất và 5 trả hàng từ khách vào một dòng tồn duy nhất: đó là **những kết quả của các lần thử khác nhau**.

## 3. Những đối tượng SAP cần phân biệt trong luồng inbound EWM

| Đối tượng | Vai trò | Bằng chứng cần xem |
|---|---|---|
| **Purchase order (PO)** | Đặt hàng và xác định item, vendor, plant, số lượng, đơn giá | PO-08/item, quantity 100, schedule, goods receipt status, PO history |
| **ERP/S/4HANA inbound delivery** | Thể hiện đợt giao dự kiến/có tham chiếu PO theo quy trình | Delivery/item, lượng, vendor, batch/ASN, date, EWM integration status |
| **EWM inbound delivery** | Chứng từ nghiệp vụ kho nhận từ hệ thống liên quan hoặc được tạo theo process | EWM delivery/item, batch, HU, planned/actual quantity, status |
| **Handling unit (HU)** | Đơn vị đóng gói/kiện, có nội dung, loại/thuộc tính và định danh | HU-81/HU-82/HU-RT08, vật tư, batch, stock type và quantity |
| **Warehouse task (WT)** | Tác vụ kho như dỡ hàng, di chuyển, cất hàng, picking | WT ID, source/destination bin, planned vs confirmed qty, exception |
| **Warehouse order / queue** | Nhóm/sắp xếp WT cho nhân viên hoặc resource theo chiến lược | Assignment, người xác nhận, trạng thái mở/đã hoàn tất |
| **Quality inspection** | Kiểm soát chất lượng theo inspection type/integration với QM | Inspection lot, stock type, sample/result và usage decision nếu áp dụng |
| **Goods receipt (GR)** | Mốc ghi nhận nhận hàng theo thiết kế, có thể tạo material/valuation posting | GR status, posting date, material document/year/item và FI nếu có |
| **Warehouse stock/bin** | Số lượng theo bin, HU, batch, stock type, availability | A01/A02, tồn thực tế, hàng trong staging, quality, unrestricted |
| **FI/GR/IR** | Giá trị tồn và công nợ mua theo mốc kế toán | Material valuation, G/L, GR/IR, AP invoice, kỳ và reference |

Một **HU không phải bin**: HU-81 có thể di chuyển qua các bin, còn A01 là địa chỉ vật lý trong kho. Một **warehouse task không phải goods receipt**: WT putaway đã xác nhận chứng minh chuyển vị trí, không tự chứng minh đã ghi FI; ngược lại có thể có GR đã post nhưng WT cất hàng còn mở. Một **purchase invoice không phải chứng từ nhập kho**: IV-81 phản ánh bước xác minh/ghi nhận hóa đơn, phải kiểm hạch toán theo trạng thái thực.

Ở mô hình tích hợp, EWM xử lý kho ở độ chi tiết HU/bin/task, còn **IM/FI** quản lý những posting số lượng và giá trị tương ứng. **Không có quan hệ 1:1 bắt buộc** giữa một EWM WT và một FI document. Thời điểm GR posting và đồng bộ giữa các hệ thống phụ thuộc quy trình, loại EWM và thiết kế tích hợp; không phát biểu rằng **“chỉ sau putaway thì GR/FI mới được post”** như một luật chung.

## 4. Document flow mẫu cho nhận hàng HH-08

~~~mermaid
flowchart TD
    A[PO-08 / item HH-08 100 chiếc] --> B1[Inbound đợt 1: dự kiến 60 ngày 04/06]
    A --> B2[Inbound đợt 2: dự kiến 40 nhận 07/06]
    B1 --> C1[EWM inbound item / HU-81 lot L8]
    B2 --> C2[EWM inbound item / HU-82 lot L8]
    C1 --> D1[Đếm nhận và GR-81 60]
    C2 --> D2[Đếm nhận và GR-82 40]
    D1 --> E1[QM / stock type theo thiết kế]
    D2 --> E2[QM / stock type theo thiết kế]
    E1 --> F1[WT putaway: A01 60]
    E2 --> F2[WT putaway: A02 40]
    D1 --> G1[IM material document và FI nếu có định giá]
    D2 --> G2[IM material document và FI nếu có định giá]
    G1 --> H1[IV-81 6.000.000 và GR/IR-AP]
    G2 --> H2[IV-82 4.000.000 và GR/IR-AP]
~~~

Sơ đồ là **đường kiểm chứng logic**, không ràng buộc thứ tự kỹ thuật của từng posting tại mọi hệ thống. Một số quy trình có kiểm QM trước khi đưa vào bin unrestricted; một số quy trình cất vào bin quality stock, sau đó chờ usage decision. Nếu kết quả inspection chưa có, WT putaway **có thể vẫn được xác nhận vào bin/stock type được phép**, nhưng **available-to-pick** không được xem là toàn bộ physical stock. Phải đọc trạng thái actual, không suy từ vị trí của ô trong sơ đồ.

### 4.1. Từ PO đến inbound: chứng minh đúng item

1. Mở **PO-08** và kiểm vendor **NCC-08**, material **HH-08**, số lượng **100 chiếc**, lịch giao và plant/kho được map tới K01.
2. Tìm inbound delivery tương ứng từng đợt theo **PO reference + item**, không ghép hai delivery chỉ vì cùng material/ngày.
3. Đối chiếu **60 chiếc** của đợt GR-81 và **40 chiếc** của đợt GR-82; kiểm liệu một delivery có nhiều item/HU và có split quantity không.
4. Ghi **số delivery ERP**, **số EWM delivery**, item, source/destination system và trạng thái phân phối; nếu chứng từ chưa tới EWM, kiểm integration log thay vì tự tạo WT không có nguồn.
5. Kiểm giá và tiền tệ PO **100.000 VND/chiếc**. Đây là đơn giá mua ban đầu; giá trị tồn cuối kỳ có thể thay đổi sau khi phân bổ cước mua ngày 15/06.

**Mốc lỗi có thể gặp:** PO đã có nhưng inbound delivery chưa tạo hoặc chưa phân phối cho EWM. Khi đó dừng tại **PO → inbound/EWM document**, không coi việc chưa có WT putaway là lỗi bin.

### 4.2. Từ inbound đến GR: đối chiếu actual và trạng thái

Với mỗi delivery item, xem:

- **Expected quantity**, actual counted quantity và chênh lệch được chấp nhận hay chờ xử lý.
- **Batch/lot L8**, UoM **chiếc**, HU và quy cách đóng gói; nhận một phần có thể cần split hoặc tạo exception.
- Có **GR posting** chưa, vào ngày nào, cùng plant/stock type nào; có reversal/correction không.
- Số **material document** của GR và tài liệu FI khi vật tư được định giá; trạng thái IM đồng bộ so với EWM.
- Warehouse tasks nào chưa xác nhận; nguyên nhân thiếu quantity, bin không hợp lệ hay user authorization.

**Đừng lấy “GR 60” làm bằng chứng “đã putaway đủ 60 vào A01”** nếu chưa kiểm WT. Ngược lại, nếu EWM cho di chuyển vật lý trước mốc GR cuối cùng theo cấu hình, không suy rằng chỉ vì HU đã ở A01 thì FI đã ghi.

## 5. Kiểm soát sai lô ở cửa nhận

### 5.1. Batch là một khóa nghiệp vụ, không phải nhãn trang trí

Ở ca chính, cả **60 chiếc GR-81** và **40 chiếc GR-82** đều là **HH-08, lô L8**. Vì vậy việc xuất hiện một batch khác trên inbound delivery, HU content, WT, material document hoặc stock report phải được **điều tra như sai lô nghi vấn**. Đề bài **không cho tên một lô sai cụ thể**, nên không tự gán một mã lô khác vào kết quả nguồn.

| Điểm kiểm | Expected trong ca chính | Ví dụ ngoại lệ cần chặn/xử lý |
|---|---|---|
| PO/delivery item | HH-08 và tham chiếu đúng đợt | Đọc nhầm item khác có cùng số lượng |
| Inbound/EWM item | Lot **L8** theo dữ liệu của đợt nhận | Delivery được điền batch không khớp thực tế |
| Barcode/HU scan | HU-81/HU-82 chứa **HH-08 L8** đúng số lượng | Scan HU thuộc material/batch khác |
| GR/material document | Batch và quantity thực post tương ứng L8 | GR post vào batch khác dù HU chứa L8 |
| Putaway WT | Di chuyển đúng HU/stock identity vào bin đúng | Xác nhận WT cho HU/lot khác hoặc bin khác |
| Báo cáo tồn | Lot L8 tăng đúng net quantity | Physical L8 đúng nhưng hệ thống tăng ở batch khác |

**Quy tắc:** nếu sai lô được phát hiện **trước posting**, dừng/xử lý ngoại lệ và sửa data trên đúng chứng từ với quyền thích hợp. Nếu sai lô chỉ được phát hiện **sau GR/WT xác nhận**, không được sửa trực tiếp số dư hoặc đổi batch label để che dấu vết; cần xác định **chứng từ gốc, mốc đã post, khả năng sửa/reversal/batch correction theo quy trình**, rồi kiểm lại stock, GR/IR/FI, HU và lịch sử document.

### 5.2. Quy trình xử lý nghi vấn sai lô

~~~mermaid
flowchart TD
    A[Quét HH-08/HU tại inbound K01] --> B{Lot trên HU và chứng từ đều L8?}
    B -- Có --> C[Tiếp tục đếm, kiểm QM và GR theo thiết kế]
    B -- Không --> D[Cách ly hoặc chặn bước tiếp]
    D --> E[Đối chiếu barcode vật lý, PO, inbound item, batch master]
    E --> F{Đã GR hoặc confirm WT chưa?}
    F -- Chưa --> G[Sửa dữ liệu nguồn/delivery theo quyền; quét lại]
    F -- Rồi --> H[Thực hiện correction/reversal được duyệt theo trạng thái]
    G --> I[Kiểm lại batch, quantity, HU, stock và reference]
    H --> I
    I --> J{L8 và chứng từ đã khớp?}
    J -- Không --> D
    J -- Có --> K[Cho phép bước tiếp theo và lưu audit trail]
~~~

Nếu sử dụng **batch status/QM stock**, không giải phóng hàng chỉ vì lỗi barcode được sửa. Phải độc lập xác minh **quyết định chất lượng**; một dòng có đúng batch L8 vẫn có thể không được phép pick nếu đang trong quality inspection.

## 6. Nhận thiếu số lượng: xác định thiếu ở mốc nào

### 6.1. Phân biệt bốn loại “thiếu”

| Tình huống | So cái gì với cái gì? | Cách phân tích |
|---|---|---|
| **Vendor giao thiếu** | PO/expected inbound **so với actual receipt** | Giữ open quantity nếu chưa final; không tạo GR khống |
| **GR đã ghi thiếu** | Actual counted **so với GR posted** | Kiểm pending posting, unit, bin/stock type và log; không post trùng |
| **Putaway thiếu** | Số lượng trong staging/HU **so với WT confirmed tại bin** | Chênh có thể còn ở staging hoặc WT open, chưa chắc mất hàng |
| **Available nhỏ hơn physical** | Total physical stock **so với stock type được phép pick** | Chênh có thể nằm ở QM/blocked/reserved, không mặc nhiên là shortage |

Từ tình huống TM-08, PO-08 có **100 chiếc** và được nhận **60 chiếc ngày 04/06**, **40 chiếc ngày 07/06**. Sau ngày 04/06:

~~~text
PO-08 ordered             100 chiếc
GR-81 posted               60 chiếc
Open trước đợt 2           40 chiếc
~~~

**40 chiếc còn mở ngày 04/06** là expected vì còn lịch đợt 2. Sau GR-82:

~~~text
GR-81 + GR-82 = 60 + 40  = 100 chiếc
Open PO sau đủ hai đợt   =   0 chiếc (nếu không có return/reversal khác)
Giá trị GR theo giá ban đầu:
  60 × 100.000           = 6.000.000 VND
  40 × 100.000           = 4.000.000 VND
  Tổng                   =10.000.000 VND
~~~

**Không biến 40 chiếc đang chờ đợt 2 thành lỗi FI hoặc thiếu tồn vĩnh viễn.** Khi xét KPI lịch giao, đợt 2 đến ngày 07/06 là **trễ một ngày**; đây là một ngoại lệ **đúng hạn**, không phải thiếu lượng sau khi đã hoàn tất nhận.

### 6.2. Khi kiểm đếm thực tế ít hơn inbound

Giả sử ở một **biến thể kiểm tra độc lập**, số lượng đếm thực **nhỏ hơn số dự kiến trên inbound item**. Vì thực hành không cung cấp một số thiếu inbound riêng, chỉ lập test theo công thức:

\[
Q_{\mathrm{thiếu\ nhận}}=Q_{\mathrm{inbound\ dự\ kiến}}-Q_{\mathrm{thực\ đếm}}
\]

Người kiểm cần ghi **mã HU, material HH-08, batch L8, UoM, cân/scan, actual quantity**, sau đó xử lý chênh lệch theo exception code và quy tắc của kho:

1. Kiểm giao thiếu thực tế, đóng gói bị chia vào HU khác, scan bỏ sót hay UoM lệch.
2. Xác định có cho **partial receipt** và còn open delivery/PO quantity hay không.
3. **GR chỉ lượng được chấp nhận**, hoặc giữ delivery exception theo quy trình; không nạp đủ số dự kiến khi hàng chưa đến.
4. Khi hàng đến bổ sung, dùng reference và quy tắc partial delivery phù hợp để không post lặp lượng đã nhận.
5. Reconcile **PO history ↔ EWM GR quantity ↔ material document** trước khi đóng chênh lệch.

Không lẫn ví dụ này với nhánh **picking 23/25**; đó là **thiếu khi lấy hàng xuất** sau nhập, được trình bày ở mục 10 như bài đối chứng để kiểm khả năng cập nhật tồn.

## 7. QM tại inbound: 35 đạt, 5 chờ kiểm trong HU-82

### 7.1. Nhánh thử riêng của TM-08

Theo phép thử độc lập: **đặt lại dữ liệu**, tách **HU-82 (40 chiếc)** thành **35 chiếc đạt** và **5 chiếc chờ kiểm**. Tổng tồn vật lý của HU-82 **không thay đổi**.

| Lớp số lượng HU-82 | Trước phân loại | Sau phân loại |
|---|---:|---:|
| Physical quantity | **40 chiếc** | **40 chiếc** |
| Được phép dùng/pick theo giả định test | Chưa xác định cho đến khi kiểm | **35 chiếc** |
| Chờ QM | Chưa tách | **5 chiếc** |
| Thiếu vật lý | Không có bằng chứng | **0 chiếc** |

**Phép kiểm:**

\[
35_{\mathrm{đạt}}+5_{\mathrm{chờ\ QM}}=\boxed{40\ \mathrm{chiếc}}
\]

Tùy quá trình inspection, EWM có thể lưu stock ở **quality inspection stock**, đối tượng inspection lot, quality status hoặc status/type được map với ERP; các tên trường và transaction khác nhau. Mục tiêu kiểm không phải “mọi kiện đã GR đều dùng được” mà là **stock identity theo batch + HU + stock type** đủ phản ánh 35/5.

Với HU-81 **60 chiếc** vốn đã đạt của luồng nhập chính, nếu chỉ áp biến thể QM cho HU-82 và không có giao dịch khác, tổng physical sau nhận là **60 + 40 = 100**; lượng được phép dùng tối đa theo giả định trạng thái là **60 + 35 = 95 chiếc**, còn **5 chiếc chờ QM**. Đây là **ảnh chụp riêng trước xuất hàng**, không phải số tồn sau các giao dịch giao 75/trả 5 của ca chính.

### 7.2. Phân biệt inspection, putaway và usage decision

**Kiểm nhận hàng:** quét HU, xác định batch L8 và đếm 40.  
**Kiểm chất lượng:** xác định 35 đạt, 5 chờ; có thể phát sinh inspection lot, ghi kết quả hoặc quyết định sử dụng tùy tích hợp.  
**Cất hàng:** có thể đưa hai phần vào vị trí hoặc stock type thích hợp theo thiết kế; **đã putaway không bắt buộc là unrestricted**.  
**Thay đổi availability:** chỉ giải phóng 5 chiếc sau khi có **quyết định QM hợp lệ**, và phải thấy lượng chuyển stock type/chất lượng đúng.

Nếu một báo cáo chỉ thấy **35 chiếc khả dụng** ở HU-82 thì không kết luận “thiếu 5 chiếc” khi tồn chất lượng vẫn chứa **5 chiếc**. Ngược lại, nếu 5 chiếc đang chờ lại hiển thị như có thể pick, đó là **lỗi phân loại/stock status hoặc kiểm soát pick**, không phải dư hàng vật lý.

### 7.3. Xử lý chứng từ sai chất lượng

Khi nhận nhầm 5 chiếc chờ QM vào stock được phép xuất:

- Khóa/cách ly theo đúng quyền hoặc chuyển về stock type phù hợp bằng nghiệp vụ được hỗ trợ.
- Truy **GR status**, source/destination stock type, batch và HU trước khi sửa.
- Nếu đã tạo/confirm WT, xác định có cần WT/movement đảo tương ứng, tránh “chuyển cả HU 40” khi chỉ 5 bị ảnh hưởng.
- Sau điều chỉnh, xác nhận **tổng physical 40**, **available 35**, **QM pending 5**, và không có bản ghi stock trùng.
- Khi QM ra quyết định đạt sau đó, cập nhật riêng **5 chiếc** nếu phù hợp; không GR lại vì 5 chiếc đã được nhận vật lý.

## 8. Cất hàng (putaway): HU, WT và bin

### 8.1. Kết quả mong đợi của hai đợt nhận

Trước bất kỳ giao hàng cho khách hoặc trả hàng:

| Đợt | HU | Lot | Số lượng đã nhận | Bin đích của ca chính |
|---|---|---|---:|---|
| **GR-81 (04/06)** | **HU-81** | **L8** | **60 chiếc** | **A01** |
| **GR-82 (07/06)** | **HU-82** | **L8** | **40 chiếc** | **A02** |
| **Tổng** | 2 HU | L8 | **100 chiếc** | A01 + A02 |

Một putaway WT được tạo từ stock ở khu nhận/staging và xác định destination storage type/bin theo chiến lược cấu hình. Điều phải kiểm là **WT actual confirmed**, không chỉ bin đề xuất trên màn hình.

**Quy trình đối chiếu HU-81:**

1. Từ EWM inbound item của GR-81, tìm **HU-81** có 60 chiếc HH-08/L8.
2. Xem GR status của 60 chiếc và source storage type/bin trong EWM.
3. Tìm WT putaway tham chiếu đúng HU/inbound item.
4. Kiểm **destination A01**, confirmed quantity 60, worker/timestamp và exception nếu có.
5. Sau xác nhận, stock theo A01/HU-81/L8 phải phản ánh 60 (trước outbound), còn staging liên quan không giữ trùng 60.

Với **HU-82**, thực hiện tương tự: đúng **40 chiếc** vào **A02**. Nếu test QM phân loại 35/5, phải xem liệu hệ thống yêu cầu **hai WT hoặc hai stock types**; không tự áp cùng một cơ chế cất hàng cho cả 40 khi quy tắc quality chỉ cho phép 35.

### 8.2. Một WT mở không phải đã hoàn tất putaway

| Trạng thái | Cách diễn giải | Hành động kiểm |
|---|---|---|
| WT chưa tạo | Có GR nhưng chưa có đề nghị cất hàng hoặc bị điều kiện chặn | Kiểm putaway strategy, queue, master data/bin, resource |
| WT đã tạo, đang mở | Hàng có thể vẫn ở staging, chưa có confirmation | Không chuyển quantity vào bin đích trên báo cáo “confirmed” |
| WT confirmed đủ | Hàng đã chuyển vị trí theo transaction, nếu không có reversal | Kiểm source giảm và destination tăng **một lần** |
| WT confirmed thiếu | Quantity thực nhận vào bin ít hơn lượng WT dự kiến | Ghi exception và phần còn lại, truy physical và stock |
| WT đã confirm nhưng bin sai | Giao dịch chuyển kho sai vị trí | Correction WT/movement theo quyền; lưu lịch sử gốc |

**Cảnh báo về thao tác lặp:** quét lại cùng WT/HU không được tạo thêm **60 hoặc 40 chiếc** tại bin đích. Kiểm **WT ID, reference, status, message retry** và báo cáo stock trước/sau khi chạy lại. Không sửa bằng cách xóa thủ công stock record đã post.

## 9. Đối chiếu EWM, IM, FI và lịch sử mua hàng

### 9.1. Ba lớp đối soát

| Lớp | Chỉ tiêu cần đối chiếu | Ví dụ TM-08 |
|---|---|---|
| **EWM physical** | HH-08/L8 theo HU/bin/staging/quality, cộng đúng các stock types tại cùng cut-off | 60 HU-81 + 40 HU-82 = **100 chiếc** sau nhập đủ và trước xuất |
| **IM/MM** | Material document và PO history của GR-81/GR-82, ngày hạch toán, batch, quantity theo plant | GR net **60 + 40 = 100 chiếc** nếu không có reversal |
| **FI/GR/IR & AP** | Giá trị nhận theo định giá, GR/IR clearing và invoice posted theo tham chiếu | Giá mua ban đầu: GR **10.000.000**, IV-81 **6.000.000**, IV-82 **4.000.000 VND** |

Trong mô hình đơn giản của ca chính, không có chênh giá hoặc thuế:

~~~text
PO-08:                          100 × 100.000 = 10.000.000 VND
GR-81:                           60 × 100.000 =  6.000.000 VND
GR-82:                           40 × 100.000 =  4.000.000 VND
Tổng nhận theo PO:              100 chiếc     = 10.000.000 VND
Invoice IV-81 + IV-82:        6.000.000 + 4.000.000 = 10.000.000 VND
GR/IR thuần sau cả hai invoice đã post đủ và đúng: 0 VND (theo giả định)
~~~

Phải kiểm **trạng thái post thật** của GR và invoice. Nếu material document đã có nhưng hóa đơn đang parked, không ghi AP invoice như đã post. Nếu invoice có **payment block**, AP có thể vẫn đã post; đây là ngoại lệ thanh toán, không phải thiếu nhận hàng EWM.

### 9.2. Giá trị tồn sau cước mua không phải lỗi inbound

Trong TM-08, ngày **15/06** có hóa đơn **cước mua IN-08 = 1.000.000 VND** được **phân bổ cho toàn bộ 100 chiếc**, kể cả phần đã bán, theo quy tắc ca chính. Khi đó chi phí bổ sung **10.000 VND/chiếc**, giá trị quản trị/định giá mẫu là:

\[
100.000+10.000=110.000\ \mathrm{VND/chiếc}
\]

Điều này giải thích tại sao **giá trị tồn cuối tháng** có thể không bằng **số lượng tồn × 100.000 VND ban đầu**, dù lượng inbound 100 là đúng. Theo số kiểm soát của thực hành: tồn cuối **30 chiếc × 110.000 = 3.300.000 VND**; giá vốn hàng bán ròng **70 chiếc × 110.000 = 7.700.000 VND**.

Giá trị bổ sung này **không thay đổi quantity GR-81/GR-82** và không phải một lô hàng thứ ba. Nếu cấu hình SAP thực tế ghi planned/unplanned delivery costs, price difference, inventory revaluation hoặc phân bổ sau mua khác ví dụ, phải kiểm cách phản ánh lên tồn/COGS và kỳ; không mặc nhiên kết luận mọi hệ thống sẽ phân bổ cước giống bài.

### 9.3. Không suy rằng EWM WT tạo G/L

Warehouse task chuyển hàng từ staging sang A01/A02 thường thay đổi **vị trí kho**, không tạo thêm lượng hàng nhận hoặc giá trị mua chỉ vì putaway. GR valuation/FI phụ thuộc mốc **goods movement** theo tích hợp. Khi một report FI chênh với report EWM:

- Kiểm xem **GR đã post** và có material document hay chưa.
- Kiểm **số lượng stock type thuộc IM** và stock EWM có đang đồng bộ cùng timestamp không.
- Kiểm **các dòng reversal/correction** và hàng đang ở transit/staging/quality.
- Kiểm **kỳ**, company code, valuation, currency và cước đã phân bổ.
- Không tạo GR mới chỉ để “khớp” số bin khi vật tư đã nhận đủ trong IM.

## 10. Đối chứng sau nhập: giao hàng, quét lặp và hàng trả lại

### 10.1. Luồng chính dẫn đến tồn cuối 30 chiếc

Sau khi đã nhận đủ **100 chiếc HH-08, lô L8**:

1. **DL-81** xuất **50 chiếc** từ **A01/HU-81**.
2. **DL-82** xuất **25 chiếc** từ **A02/HU-82**.
3. Khách trả **5 chiếc** thuộc **DL-82**, vẫn là lô **L8**, được nhận lại theo **RT-08** vào kiện mới **HU-RT08** tại **A02**. Bài giả định hàng trả **đủ điều kiện bán**.

| Bin/HU | Sau inbound đủ | Sau giao 50 + 25 | Sau RT-08 trả 5 |
|---|---:|---:|---:|
| **A01 / HU-81** | **60** | **10** | **10** |
| **A02 / HU-82** | **40** | **15** | **15** |
| **A02 / HU-RT08** | **0** | **0** | **5** |
| **Tổng lô L8** | **100** | **25** | **30 chiếc** |

\[
Q_{\mathrm{tồn\ cuối}}=100-50-25+5=\boxed{30\ \mathrm{chiếc}}
\]

**Không gộp HU-RT08 vào HU-82 chỉ vì cả hai ở A02.** Cần giữ mã HU, nguồn trả hàng, batch L8 và tính đủ điều kiện bán. Đây là chứng từ **hàng khách đã nhận rồi trả lại**, khác với việc “putback” 5 chiếc chưa GI ở một nhánh test riêng.

### 10.2. Quét lặp picking 25 chiếc của DL-82

Trong thực hành, máy quét gửi lại **cùng một tác vụ lấy 25 chiếc** khi xác nhận DL-82. Kết quả hợp lệ **chỉ một lần picking**, sau khi GI hợp lệ chỉ một lần giảm tồn tương ứng.

| Dấu vết | Số lượng hợp lệ |
|---|---:|
| Nhu cầu picking DL-82 | **25 chiếc** |
| WT picking được confirm | **25 chiếc một lần** |
| Message quét lặp cùng reference | **0 chiếc bổ sung** |
| Tồn HU-82 sau xuất 25 từ 40 | **15 chiếc** |

Hệ thống cần chống duplicate theo **WT ID, HU, delivery item, message ID hoặc khóa nghiệp vụ phù hợp**, tùy kiến trúc. Nếu retry gặp timeout, **tra trạng thái WT/GI đích trước**, không tạo WT mới với số lượng như thể chưa có lần xử lý đầu.

### 10.3. Picking thiếu và giảm số trước GI là hai nhánh khác nhau

**Nhánh picking thiếu:** yêu cầu **25** nhưng thực tế chỉ lấy được **23**, nên:

\[
Q_{\mathrm{WT\ còn\ mở}}=25-23=\boxed{2\ \mathrm{chiếc}}
\]

Kiểm 23 đã được xác nhận ở vị trí nào, 2 còn mở hoặc exception nào, delivery/warehouse order status và mức độ cho phép partial pick. **Không tự ghi đủ GI 25** nếu quy trình yêu cầu xác nhận đủ trước xuất.

**Nhánh giảm yêu cầu sau picking:** đã lấy **25** nhưng khách giảm đơn còn **20** **trước goods issue**. Cần **trả 5 chiếc về A02** theo WT/putback hoặc correction được duyệt, rồi kiểm lượng thực xuất **20**, không lấy số 25 ban đầu làm GI. Đây là **hàng chưa rời kho**, không phải RT-08 khách trả sau bán.

Hai biến thể này phải **reset dữ liệu về trạng thái gốc trước mỗi lần thử**; không lấy **23/2** cộng với **20/5** rồi đối chiếu luồng chính 50+25.

### 10.4. Gửi lại return RT-08

**RT-08** có mã nghiệp vụ giữ nguyên khi gửi lại. Chỉ tạo **một** lần hàng trả **5 chiếc** trong **HU-RT08**, không tạo HU thứ hai hoặc credit memo thứ hai. Trong ca chính, khách được giảm phải thu **800.000 VND** tương ứng **5 × 160.000 VND** theo doanh thu bán; đó là **tác động SD/FI của return**, khác giá trị tồn theo cost.

Kiểm **return delivery/GR**, batch L8, HU-RT08, bin A02, stock status đủ điều kiện bán và accounting/reference. Số tồn sau RT-08 phải là **30**, không thành **35** do retry.

## 11. Xác định bước lỗi theo trạng thái chứng từ

| Dấu hiệu quan sát | Mắt xích phải kiểm đầu tiên | Bằng chứng phân biệt |
|---|---|---|
| Có PO-08 nhưng EWM không thấy inbound | **PO/ERP inbound → EWM delivery** | Reference, mapping, distribution/queue, status hoặc interface log |
| EWM inbound có 60 nhưng GR posted là 0 | **Inbound → GR** | Counted quantity, batch/stock type, GR status, error và material doc |
| HU có 40 nhưng EWM chỉ có 35 available | **HU → QM stock type** | 35 đạt + 5 chờ trong biến thể, không kết luận thiếu vật lý |
| GR posted 40 nhưng bin A02 chỉ có một phần | **GR/staging → WT putaway** | Open WT, staging stock, confirmed destination/bin và exceptions |
| HU-82 có stock nhưng batch khác L8 | **Inbound/HU/GR batch assignment** | Quét vật lý, batch master, lot và material doc |
| WT confirmed nhưng số trong bin tăng hai lần | **WT confirmation/retry** | Một WT ID/message bị xử lý trùng hoặc stock update lỗi |
| PO history 100, EWM stock 25 tại 11/06 | **Sau inbound → outbound** | DL-81 50 + DL-82 25; không so tồn sau bán với GR lịch sử mà thiếu goods issue |
| Sau RT-08 báo 35 thay vì 30 | **Return/idempotency** | RT-08 bị nhận hai lần hoặc GI thiếu; kiểm cả hai phía |
| Hóa đơn IV-82 chưa thấy trên FI | **Invoice → FI**, không phải putaway | Invoice status, FI document, posting date/account determination |
| Physical đúng 30 nhưng giá trị chỉ 3 triệu | **Valuation/cước 15/06** | Phân bổ 1 triệu cho 100, unit 110.000; báo cáo giá trị theo design |

**Quy trình chẩn đoán:** khóa cùng **company/warehouse, PO item, inbound item, material, batch, HU, stock type, cut-off**, rồi lần lượt so:

~~~text
PO & expected inbound
  -> EWM inbound item/HU & actual count
  -> GR/material document & quantity posted
  -> QM/stock type & availability
  -> WT putaway & bin actual confirmed
  -> outbound/return movements since receiving
  -> EWM stock vs IM stock vs FI/valuation
~~~

Khi xuất hiện chênh lệch đầu tiên, phân loại **chưa xử lý, bị chặn, xử lý một phần, xử lý sai, xử lý lặp hoặc khác thời điểm** trước khi tạo bất kỳ chứng từ điều chỉnh nào.

## 12. Công cụ kiểm tra và dấu vết trên SAP

Trong SAP EWM và SAP S/4HANA, giao diện cụ thể khác nhau theo edition và quyền. Các điểm truy vết thường có:

| Nhu cầu | Điểm kiểm trên hệ thống thực |
|---|---|
| Theo dõi inbound delivery | Ứng dụng xử lý/hiển thị inbound deliveries của EWM, header/item/status và document flow |
| Warehouse monitor | **Warehouse Management Monitor** (ví dụ giao diện EWM truyền thống như **/SCWM/MON**) để xem inbound, WT, HU, stock/bin và exception nếu được cấp quyền |
| HU và bin | Chức năng hiển thị handling unit, stock theo batch/HU/bin và source/destination storage type |
| Warehouse task | Danh sách WT mở/confirmed, queue, user, thời gian và exception code |
| Quality | Ứng dụng inspection lot, quality stock và usage decision tương ứng với QM–EWM integration |
| PO và lịch sử nhận | **ME23N** hoặc ứng dụng Purchase Order để đối chiếu PO-08/GR history |
| Goods movement | **MIGO** hoặc hiển thị material document/stock overview phù hợp với edition |
| FI và hóa đơn | Ứng dụng Accounting Document và Logistics Invoice, chẳng hạn **FB03/MIR4** khi có trong landscape |
| Interface | Monitor queue/message/AIF/IDoc hoặc công cụ tích hợp được triển khai, kiểm cả technical status và business posting |

Các mã và ứng dụng nói trên là **gợi ý điều tra**, không bảo đảm có trong mọi môi trường. Nếu EWM phi tập trung dùng một hệ thống riêng, cần biết **logical system, warehouse number và ERP document reference**, không trông chờ một số document giống nhau ở cả hai bên.

### 12.1. Bảng khóa cần ghi từ màn hình

~~~text
Case:               TM-08 / HH-08 / PO-08
ERP system/client:  <môi trường nguồn>
EWM system/client:  <môi trường EWM>
Company/warehouse:  TM01 / K01; warehouse number thực: <...>
Date/cut-off:       <ngày giờ Việt Nam, mốc báo cáo>
PO/item:            PO-08 / <item thực>
Inbound delivery:   <ERP ID + item; EWM ID + item>
Source reference:   GR-81 hoặc GR-82
Material/batch:     HH-08 / L8
HU:                 HU-81 / HU-82 / HU-RT08
GR material doc:    <number/year/item, posting date, stock type>
QM:                 <inspection/status/usage decision nếu có>
WT:                 <task ID, source, destination, confirmed qty, user/time>
Bin:                A01 / A02 / staging hoặc quality theo trạng thái
ERP IM quantity:    <actual>
FI/GRIR reference:  <accounting doc và amount nếu đã post>
Exception:          <reason, owner, correction doc và recheck>
~~~

## 13. Bộ kiểm thử nghiệm thu inbound EWM cho TM-08

| ID | Điều kiện đầu vào | Kết quả mong đợi |
|---|---|---|
| **EW-01 — PO reference** | PO-08 100 chiếc HH-08, NCC-08 | Hai đợt inbound truy đúng item và vendor, không ghép nhầm đơn |
| **EW-02 — GR-81** | 04/06, 60 chiếc lô L8, HU-81 | GR và material reference đúng 60; WT đến A01 xác nhận đủ theo kịch bản |
| **EW-03 — GR-82** | 07/06, 40 chiếc lô L8, HU-82 | GR đúng 40; WT đến A02; biết đợt 2 trễ 1 ngày |
| **EW-04 — Tồn sau hai GR** | Trước outbound/return | EWM/IM net **100 chiếc**, 60 A01 + 40 A02, không nhận trùng |
| **EW-05 — PO mở sau đợt 1** | Đã post 60, còn đợt 2 | Open **40**, không lập GR khống |
| **EW-06 — Batch mismatch** | Scan HU/batch khác expected L8 | Phát hiện và giữ/điều chỉnh theo quyền; không post vào sai lô |
| **EW-07 — Sai UoM/đếm thiếu** | Actual counted ít hơn expected inbound | Exception/partial receipt đúng design, kiểm open quantity và material doc |
| **EW-08 — QM split** | Reset; HU-82 40 → 35 đạt, 5 pending | Total physical **40**, available **35**, quality **5** |
| **EW-09 — QM không pick nhầm** | 5 HU-82 còn pending | Không cho pick 5 vào unrestricted nếu chưa QM release |
| **EW-10 — WT open** | GR có nhưng putaway WT chưa confirm | Tồn ở source/staging hoặc trạng thái thích hợp, không tăng bin đích giả |
| **EW-11 — WT confirm lặp** | Quét lại cùng WT/HU | Không nhân dòng, source/destination chỉ chuyển một lần |
| **EW-12 — Putaway sai bin** | HU-82 không đến A02 theo kế hoạch ca | Phát hiện bằng actual confirmed bin; correction có audit trail |
| **EW-13 — Picking replay** | DL-82 yêu cầu 25, scanner gửi lại cùng task | Chỉ một lần pick/GI 25, HU-82 còn **15** trong ca chính |
| **EW-14 — Partial pick** | Reset; yêu cầu 25, chỉ lấy 23 | **2 còn mở** hoặc exception phù hợp; không GI đủ 25 tùy tiện |
| **EW-15 — Giảm trước GI** | Reset; đã pick 25, giảm còn 20 | Đưa **5 về A02** trước GI, xử lý riêng với return khách |
| **EW-16 — RT-08** | Khách trả 5 lô L8 trong HU-RT08 tại A02 | Một lần stock +5 và đúng HU, hàng đủ điều kiện bán theo bài |
| **EW-17 — Replay RT-08** | Gửi lại đúng mã return | Không có HU/GR/credit memo thứ hai; tồn cuối **30** |
| **EW-18 — Reconcile bins** | Đã giao 50+25, nhận lại 5 | **A01 10**, **A02 15+5**, tổng **30 L8** |
| **EW-19 — MM/FI** | GR 60+40 và IV 6m+4m đã post | Quantity 100, trị giá mua ban đầu 10m; GR/IR net 0 theo giả định |
| **EW-20 — Cước mua** | IN-08 1m phân bổ toàn bộ 100 | **110.000/chiếc** theo bài, tồn cuối **3.300.000 VND**, quantity vẫn 30 |
| **EW-21 — Khác thời điểm** | Hai báo cáo EWM/ERP trích khác mốc | Ghi cut-off, event mới và log trước khi kết luận thiếu stock |
| **EW-22 — Đóng ngoại lệ** | Sửa batch/quantity/bin hoặc status QM | Có correction reference, net stock/IM/FI khớp, approver và retest |

Một số test (EW-08/09, EW-14/15) là **biến thể độc lập**; không thể dùng cùng một stock snapshot cuối với luồng chính. **PASS** của test âm nghĩa là hệ thống ngăn hoặc phát hiện được thao tác sai theo rule đã phê duyệt, không phải cố ghi nhận đủ lượng bằng mọi giá.

## 14. Mẫu biên bản đối chiếu và đóng sai lệch

~~~text
Exception ID:       <mã phiếu>
Practice:           thuong-mai / TM-08
Process:            EWM inbound / QM / putaway / stock integration
Company/warehouse:  TM01 / K01
Material/batch:     HH-08 / L8 (hoặc batch sai do scan thực tế)
Business reference: GR-81 60 HU-81 A01 | GR-82 40 HU-82 A02
PO & inbound refs:  <PO-08 item; ERP/EWM delivery numbers>
Cut-off:            <ngày/giờ hệ thống và múi giờ Việt Nam>

Expected:
  GR-81 quantity:   60 chiếc
  GR-82 quantity:   40 chiếc
  Before outbound:  100 chiếc L8
  After DL81/DL82:   25 chiếc
  After RT-08:       30 chiếc
  Final HU/bin:      HU-81/A01 10; HU-82/A02 15; HU-RT08/A02 5

Actual:
  Physical count:    <...>
  EWM HU/bin:        <...>
  QM/stock type:     <...>
  WT planned/confirm:<...>
  EWM GR status:     <...>
  ERP material doc:  <number/year/quantity/batch>
  FI/GRIR status:    <...>

Difference:          <expected vs actual, sign và UoM>
First broken step:   <delivery, GR, QM, WT, GI/return, sync>
Cause/evidence:      <log, scan, reference, error, operator>
Correction action:   <được phê duyệt; không post duplicate>
Retest:
  Quantity by HU/bin:<...>
  EWM vs IM:         <...>
  FI/GRIR if affected:<...>
  Open tasks:        <...>
  Status:            OPEN / RESOLVED / VALID PROCESSING ITEM
Owner/approver:      <warehouse, MM, QM, FI, integration>
Evidence timestamp: <...>
~~~

### Tiêu chí đóng

Chỉ đóng ngoại lệ khi:

1. **Đúng delivery/item** và không nhầm hai đợt GR-81/GR-82.
2. **HH-08, batch L8, HU và stock type** phù hợp với chứng từ vật lý, tình trạng QM và kỳ đang xét.
3. **WT/source/destination** rõ; không còn tác vụ mở bất thường hoặc quét lặp tạo tồn.
4. **EWM physical = IM net quantity** sau khi đã quy đổi đúng phạm vi/thời điểm và các stock types; nếu có chênh được phê duyệt phải lưu rõ.
5. Giá trị FI/GR/IR được đối chiếu khi nghiệp vụ đã post, không có GR khống, invoice trùng hoặc double posting cước.
6. Sau sửa batch, HU, quantity hoặc QM status, **chạy lại case liên quan và kiểm regression** cho các chứng từ bị ảnh hưởng.
7. **Warehouse owner/QM/MM/FI** xác nhận phần thuộc trách nhiệm; có audit trail, timestamp và bằng chứng.

Nếu thiếu là do **đợt nhận còn mở hợp lệ**, gắn trạng thái theo dõi thay vì “sửa” bằng posting. Nếu lỗi là **khác thời điểm đồng bộ**, so cùng snapshot sau khi xử lý các message đang chờ; không giả định có mất hàng.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** PO-08 đặt 100 chiếc HH-08. Sau GR-81 60 chiếc ngày 04/06, lượng còn mở là bao nhiêu? GR-82 ngày 07/06 có làm toàn PO thiếu hàng cuối cùng không?

**Câu 2.** Đợt 1 nhận 60 đúng hạn 04/06, đợt 2 nhận 40 ngày 07/06 dù hẹn 06/06. Tỷ lệ giao đúng hạn theo lượng là bao nhiêu?

**Câu 3.** Trong nhánh QM độc lập, HU-82 có 35 chiếc đạt và 5 chờ kiểm. Physical stock là bao nhiêu, available là bao nhiêu? Có thể khẳng định thiếu 5 chiếc không?

**Câu 4.** Quét HU-82 tại cửa nhận ra batch khác lô L8 được dự kiến cho HH-08. Nên cho GR/putaway vào L8 ngay để khớp PO hay cần xử lý gì?

**Câu 5.** WT putaway của HU-81 đã tạo nhưng chưa confirm. Có được báo tồn “đã cất tại A01” đủ 60 chiếc dựa trên WT planned không?

**Câu 6.** Sau nhập 100 chiếc, xuất 50 từ A01, 25 từ A02 và nhận trả 5 vào HU-RT08/A02. Tồn theo HU/bin là bao nhiêu?

**Câu 7.** DL-82 có task pick 25 đã confirm và máy quét gửi lại cùng ID. Tồn HU-82 có nên tiếp tục giảm thêm 25 không?

**Câu 8.** Trong biến thể riêng chỉ pick 23/25, còn bao nhiêu chưa pick? Trong biến thể riêng khác đã pick 25 nhưng giảm order xuống 20 trước GI, xử lý 5 chiếc thế nào?

**Câu 9.** Giá mua HH-08 ban đầu 100.000 VND/chiếc. Cước mua 1.000.000 VND phân bổ cho 100 chiếc theo bài. Vì sao tồn 30 chiếc trị giá 3.300.000 VND mà không phải 3.000.000 VND?

**Câu 10.** RT-08 của khách được gửi lại với cùng mã. Sau khi nhận hàng trả 5 chiếc lần đầu, hệ thống có được tạo thêm một HU-RT08 khác và tăng tồn thêm 5 chiếc không?

### Đáp án tự đối chiếu

1. **40 chiếc mở** sau GR-81. Sau GR-82 đã nhận đủ **100**, không còn thiếu lượng theo PO trong giả định.
2. **60%** = 60/100. Đợt 2 trễ **1 ngày**, dù tổng hàng nhận đủ.
3. Physical **40**, available **35**, quality pending **5**. **Không thiếu vật lý** theo dữ liệu.
4. **Không tự post sai batch.** Đối chiếu barcode vật lý, batch master, HU/delivery; chặn/cách ly hoặc sửa/đảo có quyền tùy trạng thái đã post.
5. **Không.** WT planned/open chưa phải confirmed putaway; kiểm hàng còn ở staging/source bin.
6. **A01/HU-81 = 10; A02/HU-82 = 15; A02/HU-RT08 = 5**; tổng **30 chiếc lô L8**.
7. **Không.** Retry cùng reference phải idempotent; chỉ xác nhận một lần 25 và không tạo lần GI thứ hai.
8. Còn **2 chiếc** chưa pick. Nhánh giảm order cần **trả 5 về A02 trước GI**, không lẫn RT-08 hàng khách trả.
9. Cước **1.000.000/100 = 10.000 VND/chiếc**, giá mẫu **110.000**; **30 × 110.000 = 3.300.000 VND**. Không vì vậy tăng GR quantity.
10. **Không.** Chỉ một lần nhận 5 của **RT-08**, giữ reference/HU/audit; tồn cuối vẫn **30**.

**Ghi nhớ khi làm SAP Functional:** đối chiếu inbound EWM phải đi từ **PO/inbound reference → actual count và batch → GR posted → QM stock status → WT putaway/HU/bin → EWM–IM–FI reconcile**, sau đó mới tính ảnh hưởng giao hàng và return theo cùng cut-off. Trong TM-08, **60 + 40 = 100** chiếc đã nhận, **35 + 5 = 40** chiếc HU-82 khi thử QM, và luồng chính cuối kỳ là **10 + 15 + 5 = 30 chiếc L8**. Mỗi con số đúng trong **bối cảnh và thời điểm riêng** của nó; không cộng các nhánh test độc lập hoặc sửa tồn để che lỗi lô/quantity.
