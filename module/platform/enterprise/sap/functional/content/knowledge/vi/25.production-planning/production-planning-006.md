# Đọc stock/requirements list và phân tích các đề xuất còn mở

## 1. Mục tiêu và phạm vi

Trong **SAP Functional**, hoạch định sản xuất (PP) cần xác định **cần bao nhiêu vật tư, vào ngày nào, và nguồn cung nào đáp ứng được**. *Stock/Requirements List* là danh sách diễn biến tồn, nhu cầu và nguồn cung theo thời gian, giúp người lập kế hoạch phát hiện thiếu hụt, dư cung, nhu cầu quá hạn và các đề xuất MRP (*Material Requirements Planning*) còn chờ xử lý.

Bài học nằm trong chương **Hoạch định sản xuất**, đồng thời kết nối với mua hàng (MM), bán hàng (SD), kho (MM-IM), thực hiện sản xuất (PP) và đối chiếu chứng từ, chi phí trong FI/CO. Một vật tư có đủ số lượng vào cuối tuần vẫn có thể thiếu ở ngày sản xuất; một đề xuất MRP có ngày nhận dự kiến cũng chưa chắc đã được chuyển thành đơn mua hoặc lệnh sản xuất.

Sau bài này, người học có thể:

1. Đọc các phần tử MRP (*MRP elements*) trong Stock/Requirements List đúng theo material, plant, MRP area và thời điểm.
2. Tính tồn khả dụng dự kiến theo dòng, xác định ngày bắt đầu thiếu và ảnh hưởng của safety stock.
3. Phân biệt planned order, purchase requisition (PR), đề xuất điều chuyển với purchase order (PO), production order đã tạo và số lượng receipt còn mở.
4. Phân tích thông báo ngoại lệ (*exception messages*) và chọn hành động thực tế dựa trên lead time, trạng thái chứng từ và điều kiện firming.
5. Truy vết MRP proposal qua chứng từ nghiệp vụ đến goods movement và FI/CO để xác định sai lệch.

**Phạm vi hệ thống:** Trong SAP ERP/ECC và nhiều triển khai SAP S/4HANA, **MD04** dùng xem *Stock/Requirements List* theo vật tư. Một số hệ thống S/4HANA còn có ứng dụng Fiori như *Monitor Material Coverage*. Tên trường, mã exception, quy tắc tạo PR hay planned order và trạng thái hiển thị thay đổi theo phiên bản, cấu hình, MRP area và quyền người dùng. Bài tập dựa trên logic nghiệp vụ, không mặc định một giao diện áp dụng cho tất cả hệ thống.

## 2. Đọc đúng thông tin trong Stock/Requirements List

Trước khi phân tích, xác nhận:

| Thông tin | Ý nghĩa cần kiểm tra |
| --- | --- |
| **Material** và đơn vị cơ sở | Đúng mã vật tư, phiên bản/quy cách và quy đổi đơn vị tính |
| **Plant**, **MRP area** | Phạm vi hoạch định, kho/đơn vị nhận nhu cầu; số tồn khác nhau giữa các phạm vi |
| **MRP type**, **MRP controller** | Vật tư có được chạy MRP và ai chịu trách nhiệm xử lý |
| **Procurement type**, special procurement | Mua ngoài (F), sản xuất nội bộ (E), cho phép cả hai (X) hoặc điều chuyển theo thiết lập |
| **Lot-size**, rounding, min/max | Vì sao số lượng proposal khác đúng bằng lượng thiếu |
| **Safety stock**, planning time fence, firming | Ngưỡng tồn dự phòng và những đề xuất MRP không được tự đổi |
| **Lead time**, GR processing time, calendar | Ngày release/đặt hàng và ngày receipt khả dụng có khả thi hay không |
| **Planning strategy**, PIR consumption | Tránh cộng lặp đơn bán hàng với nhu cầu dự báo đã được tiêu thụ |

Một dòng MD04 thường có **ngày**, **loại MRP element**, **chứng từ và item**, **receipt hoặc requirement quantity**, **available quantity** sau dòng, và **exception message** nếu có. Cần mở chứng từ nguồn để hiểu một dòng là nhu cầu chưa hoàn thành, đề xuất cung ứng hay chứng từ mua/sản xuất đã cam kết.

### 2.1. Các phần tử MRP thường gặp

| MRP element | Bản chất | Ảnh hưởng tồn dự kiến | Điều cần đối chiếu |
| --- | --- | --- | --- |
| Stock | Tồn ban đầu được tính vào MRP | Số dư mở đầu | Loại tồn, plant, MRP area, phạm vi stock |
| Sales order requirement | Nhu cầu từ đơn bán hàng | Giảm | Ngày yêu cầu, lượng còn mở, trạng thái giao |
| Planned independent requirement (PIR) | Nhu cầu dự báo | Giảm phần nhu cầu còn hiệu lực | Planning strategy và PIR consumption |
| Dependent requirement | Nhu cầu linh kiện của kế hoạch/lệnh cấp trên | Giảm | BOM, số lượng, ngày cần cấp, chứng từ cha |
| Reservation | Dự trữ vật tư cho mục đích sử dụng | Có thể giảm theo phạm vi MRP | Trạng thái, quantity còn mở, đối tượng tham chiếu |
| Planned order | Đề xuất cung ứng/sản xuất | Tăng ở ngày nhận dự kiến | Procurement type, firming, đã chuyển đổi chưa |
| Purchase requisition (PR) | Yêu cầu mua hoặc điều chuyển | Tăng dự kiến nếu được tính vào MRP | Phê duyệt, nguồn cung, phần đã tạo PO |
| Purchase order (PO) | Đơn mua hàng đã tạo | Tăng theo lượng dự kiến còn nhận | Lịch giao, GR, supplier confirmation |
| Production order | Lệnh sản xuất đã tạo | Tăng theo lượng sản xuất dự kiến còn nhận | Release, tiến độ, yield, goods receipt |
| Stock transfer receipt | Lượng dự kiến nhận điều chuyển | Tăng tại nơi nhận | Plant xuất, tồn bên xuất, vận chuyển |

**Không coi mọi receipt là hàng có sẵn.** Planned order hoặc PR là một ý định được ghi nhận, còn PO/production order thể hiện bước thực hiện đã được tạo nhưng vẫn có thể trễ. Goods receipt hợp lệ mới làm tăng tồn thực tế trong phạm vi kho tương ứng.

**Không cộng mọi requirement một cách độc lập.** Tùy planning strategy, sales order có thể tiêu thụ PIR; cần xem lượng nhu cầu ròng hệ thống đang dùng thay vì cộng lại toàn bộ dự báo và đơn bán. Với dòng reservation/dependent requirement, kiểm tra nguồn phát sinh để tránh tự cộng hai lần khi báo cáo ngoài hệ thống.

### 2.2. MD04 khác gì báo cáo tồn và ATP?

| Góc nhìn | Câu hỏi được trả lời | Giới hạn |
| --- | --- | --- |
| **Stock/Requirements List** (MD04) | Nhu cầu và nguồn cung dự kiến biến động như thế nào theo ngày? | Proposal chưa phải hàng thực tế; phụ thuộc trạng thái và dữ liệu hoạch định |
| **Stock Overview** (ví dụ MMBE) | Tồn hiện tại nằm ở plant/kho/trạng thái nào? | Không mô tả đủ toàn bộ cung–cầu tương lai |
| **ATP/Product Availability Check** (tùy giải pháp, ví dụ CO09) | Có thể xác nhận giao số lượng nào theo quy tắc kiểm tra khả dụng? | Phạm vi checking và logic confirmation có thể khác MRP |

Khi MD04, kho và ATP cho kết quả khác, kiểm tra ngay **plant, MRP area, loại stock, nhu cầu, ngày và scope of check** trước khi sửa dữ liệu.

## 3. Tính tồn khả dụng dự kiến theo ngày

Về nguyên tắc kiểm chứng:

> **Tồn dự kiến sau dòng = tồn dự kiến trước dòng + receipts − requirements.**

Tính theo thứ tự ngày, rồi đánh dấu thời điểm đầu tiên tồn âm hoặc giảm dưới ngưỡng safety stock. Nếu hệ thống thể hiện safety stock thành **dòng requirement riêng**, số dư MD04 có thể đã trừ dòng này; không trừ lần hai. Nếu safety stock chỉ là **ngưỡng so sánh** trong bài tập, không cộng/trừ ngưỡng vào công thức tồn.

Khi nhiều receipt và requirement có cùng ngày, cần kiểm tra thứ tự thực hiện, lịch làm việc, thời gian nhập kho và khả năng sử dụng hàng trong ngày. Danh sách ngày không tự chứng minh hàng về kịp đầu ca sản xuất.

### 3.1. Ví dụ có thiếu hụt dù tồn cuối kỳ dương

**Tình huống giả lập:** Vật tư **COMP-R100** có thể vừa bán làm phụ tùng, vừa cấp cho lệnh sản xuất. Plant **P100**, đơn vị **EA**; ngày lập kế hoạch **16/03/2027**. Tồn hiện tính vào MRP **120 EA**. Safety stock mục tiêu **20 EA** được so sánh riêng, không có dòng trừ safety stock trong bảng. Procurement type **F** (mua ngoài); giả định cấu hình cho phép tạo *planned order mua ngoài* trước khi chuyển thành PR. Số requirement đã được xác định ròng theo quy tắc MRP.

| Ngày | Phần tử MRP | Receipt (+) | Requirement (−) | Tồn dự kiến sau dòng |
| --- | --- | ---: | ---: | ---: |
| 16/03 | Stock đầu | 120 | – | **120** |
| 18/03 | Sales order cần giao | – | 60 | **60** |
| 19/03 | Dependent requirement cấp sản xuất | – | 75 | **−15** |
| 20/03 | Planned order, chưa chuyển đổi | 80 | – | **65** |
| 21/03 | Purchase requisition, chưa tạo PO | 40 | – | **105** |
| 22/03 | Purchase order còn chờ GR | 50 | – | **155** |

*Tất cả số lượng tính bằng EA; dấu “–” nghĩa là không phát sinh ở cột tương ứng.*

Ngày 18/03: 120 − 60 = **60 EA**. Ngày 19/03: 60 − 75 = **−15 EA**. Nghĩa là cần bổ sung **15 EA trước hoặc đúng thời điểm sử dụng 19/03** để không thiếu hàng; để vừa đáp ứng nhu cầu vừa giữ safety stock 20 EA, cần **35 EA**. Planned order 80 EA ngày 20/03 nâng số dư lên 65 EA nhưng **đến muộn một ngày** so với nhu cầu đang thiếu. PR 40 EA ngày 21/03 và PO 50 EA ngày 22/03 cũng không tự giải quyết thiếu hụt 19/03.

**Điểm phải kết luận:** Số dư cuối kỳ **155 EA** không có nghĩa mọi nhu cầu đều được đáp ứng đúng hạn. Cần xử lý **ngày có receipt** hoặc **ngày thực sự cần vật tư**, không chỉ tổng số lượng. Việc kéo sớm ngày mua/nhận phải khả thi theo lead time và có xác nhận của bên chịu trách nhiệm; không sửa ngày chỉ để biểu đồ hết âm.

## 4. Nhận diện các đề xuất MRP còn mở

Trong bối cảnh hoạch định, **proposal còn mở** thường là một nguồn cung MRP đề xuất nhưng còn chờ quyết định, phê duyệt hoặc chuyển đổi. Cần tách đề xuất khỏi **chứng từ đã chuyển sang bước thực hiện nhưng vẫn còn lượng nhận mở**.

| Loại/chặng xử lý | Ý nghĩa “còn mở” | Công việc tiếp theo | Kiểm soát |
| --- | --- | --- | --- |
| **Planned order chưa chuyển đổi** | Số lượng còn ở mức đề xuất | Kiểm tra ngày/lượng; chuyển thành production order nếu sản xuất nội bộ, hoặc PR nếu là luồng mua ngoài phù hợp | Không tạo lại nguồn cung trùng sau chuyển đổi |
| **Planned order firmed** | MRP có thể bị hạn chế đổi ngày/lượng tự động | Kiểm tra lý do firming, time fence và quyền sửa | Firmed không có nghĩa đã có hàng |
| **PR chưa xử lý hết** | Còn số lượng yêu cầu chưa được mua/đóng theo quy trình | Hoàn tất duyệt, chọn nguồn cung, tạo PO hoặc xử lý phần không còn nhu cầu | PR được duyệt chưa đồng nghĩa supplier đã nhận PO |
| **Đề xuất stock transfer** | Cần nguồn cung từ plant/kho khác | Xác minh khả năng xuất bên cấp, ngày vận chuyển và chứng từ điều chuyển | Nơi nhận có proposal không đảm bảo nơi xuất còn hàng |
| **PO có open delivery quantity** | Đã đặt nhưng còn hàng chưa goods receipt | Theo dõi xác nhận giao, lịch nhận, GR và chênh lệch | Không cộng cả số lượng đã nhập kho như receipt tương lai |
| **Production order còn open receipt** | Đã có lệnh nhưng chưa nhận đủ thành phẩm | Kiểm tra thiếu linh kiện, công suất, yield, confirmations và GR | Lệnh release chưa bằng tồn khả dụng |

**Hai nhóm cần báo cáo riêng:** (A) đề xuất **chưa chuyển đổi/xử lý**, chẳng hạn planned order 80 EA và PR 40 EA trong ví dụ; (B) nguồn cung **đã thành đơn thực hiện** nhưng chưa nhận đủ, chẳng hạn PO 50 EA. Nếu gọi chung là “đề xuất đang mở”, người xử lý dễ nhầm việc cần quyết định mua với việc cần đôn đốc giao hàng.

### 4.1. Vòng đời cung ứng điển hình

~~~mermaid
flowchart TD
    A["Dữ liệu chủ + nhu cầu + tồn kho"] --> B["MRP tính nhu cầu ròng"]
    B --> C{"Nguồn cung?"}
    C -->|Sản xuất nội bộ| D["Planned order"]
    C -->|Mua ngoài| E["PR hoặc planned order theo cấu hình"]
    C -->|Điều chuyển| F["Stock transfer proposal"]
    D --> G["Production order"]
    E --> H["PR được xử lý và chuyển thành PO"]
    F --> I["Chứng từ điều chuyển"]
    G --> J["Sản xuất và goods receipt"]
    H --> K["Nhà cung cấp giao và goods receipt"]
    I --> L["Xuất, vận chuyển, nhập điều chuyển"]
    J --> M["Đối chiếu lại MD04 và tồn"]
    K --> M
    L --> M
~~~

Đây là sơ đồ khái quát: SAP có thể tạo PR trực tiếp mà không qua planned order, planned order có thể chuyển thành production order hoặc PR tùy loại procurement, và stock transfer phụ thuộc special procurement. **Trạng thái chuyển đổi phải được đối chiếu với document flow thực tế**, không suy đoán chỉ từ tên element.

### 4.2. Cách xác định số lượng còn mở

- Với **planned order**, xem số lượng chưa bị xóa/chuyển đổi và cờ firming. Nếu toàn bộ đã chuyển thành chứng từ kế tiếp, không tiếp tục coi planned order ban đầu là một receipt độc lập.
- Với **PR**, kiểm tra số lượng yêu cầu, lượng đã tham chiếu sang PO, phê duyệt, chỉ báo đóng/xóa và lịch sử liên kết. PR có thể được thực hiện từng phần; không mặc định số lượng PR ban đầu vẫn còn cần đặt.
- Với **PO**, kiểm tra open schedule quantity, lịch giao, goods receipt, return/reversal và chỉ báo delivery completed. PO 50 EA đã nhận hợp lệ 30 EA thường còn **20 EA dự kiến nhận**, nhưng cần xác minh lịch sử chứng từ và chính sách đóng PO.
- Với **production order**, đối chiếu planned/actual yield, GR đã post, scrap và trạng thái order. Không lấy toàn bộ order quantity làm receipt tương lai nếu đã nhập thành phẩm một phần.

Các phép trừ thủ công chỉ là kiểm tra chéo; số lượng mở hiển thị trong SAP còn bị ảnh hưởng bởi chứng từ hủy, lịch giao, đơn vị tính và quy tắc nghiệp vụ. Không sửa dữ liệu chỉ vì một phép trừ đơn giản không khớp.

## 5. Quy trình phân tích proposal còn mở

### Bước 1 — Chốt đối tượng hoạch định

Ghi lại **material, plant, MRP area, base UoM, thời điểm tra cứu và MRP controller**. Kiểm tra material master: MRP type, procurement type, special procurement, lot size, safety stock, planned delivery time, in-house production time, GR processing time, planning calendar và firming type nếu có. Việc hoạch định đúng plant nhưng sai MRP area có thể khiến kết luận thiếu hoặc dư hoàn toàn khác.

### Bước 2 — Xác minh requirement

Đọc từ ngày gần nhất đến xa hơn, mở chứng từ nguồn của mỗi nhu cầu quan trọng:

1. **Sales order:** ngày cần giao, lượng còn mở, đã giao/hủy chưa, cách tiêu thụ PIR.
2. **PIR:** kỳ dự báo, chiến lược sản xuất, phần còn được MRP tính.
3. **Dependent requirement:** lệnh/kế hoạch cấp trên, BOM và số lượng linh kiện cần cấp.
4. **Reservation hoặc stock transfer requirement:** đối tượng tham chiếu, ngày, lượng và tình trạng xuất thực tế.

Không xóa hai dòng có vẻ trùng nhau khi chưa xem chứng từ gốc. Chúng có thể xuất phát từ hai nhu cầu hợp lệ khác ngày hoặc từ một cơ chế consumption/điều chuyển chưa được hiểu đúng.

### Bước 3 — Tính lại đường tồn và xác định điểm thiếu đầu tiên

Ví dụ COMP-R100:

~~~text
Tồn đầu                          120 EA
18/03 sales order        -60  =>  60 EA
19/03 dependent req.     -75  => -15 EA    <-- thiếu lần đầu
20/03 planned order      +80  =>  65 EA
21/03 PR                 +40  => 105 EA
22/03 PO                 +50  => 155 EA

Thiếu để tồn không âm ngày 19/03:    15 EA
Thiếu để còn safety stock 20 EA:    35 EA
~~~

Hỏi **thiếu vào ngày nào**, **thiếu lượng bao nhiêu**, **safety stock được tính ra sao** và **receipt sớm nhất có thể dùng là khi nào**. Trường hợp chỉ thiếu về thời gian có thể giải quyết bằng đẩy sớm receipt phù hợp; trường hợp tổng nguồn cung cũng thiếu thì cần thêm số lượng hoặc điều chỉnh kế hoạch được chấp thuận.

### Bước 4 — Kiểm kê danh sách proposal

Với mỗi receipt có liên quan tới shortage hoặc dư cung, ghi:

| Trường | Ví dụ hoặc cách ghi |
| --- | --- |
| MRP element; ID; item | Planned order; số tài liệu; item/schedule line |
| Material; plant; area; UoM | COMP-R100; P100; area cấp plant; EA |
| Số lượng còn mở | 80 EA, đã kiểm tra chuyển đổi và lịch sử |
| Ngày receipt dự kiến và ngày cần | 20/03/2027 so với shortage 19/03/2027 |
| Firmed / release / approval | Có/không, ai duyệt, trạng thái hiện tại |
| Nguồn cung và lead time | Supplier, work center hoặc plant xuất |
| Chứng từ đích | Chưa có PR/PO/order hoặc đã có và số tham chiếu |
| Exception và action | Reschedule, convert, expedite, keep, cancel, theo dõi |
| Owner và hạn phản hồi | PP/MRP controller, Purchasing, Production, Logistics |

Mỗi dòng cần có **người chịu trách nhiệm và quyết định có căn cứ**. Một proposal quá hạn có thể là do chưa chuyển bước, thiếu nguồn cung, kế hoạch lỗi thời hoặc chứng từ hoàn tất nhưng chưa được post/đồng bộ.

### Bước 5 — Đọc exception message, xác minh khả thi

| Dạng cảnh báo | Ý nghĩa thường gặp | Kiểm tra trước hành động |
| --- | --- | --- |
| **Reschedule in** | Receipt đến muộn so với nhu cầu | Có thể đưa sớm theo supplier confirmation, lịch sản xuất, GR processing time không? |
| **Reschedule out** | Receipt có thể đến quá sớm | Nếu lùi ngày có vi phạm cam kết khác hoặc làm thiếu tồn dự phòng không? |
| **Cancel process / excess receipt** | Có nguồn cung có thể không còn cần thiết | Có đơn mua/lệnh đã release, phí hủy, nhu cầu khác hay safety stock cần giữ không? |
| **Past due** | Ngày nhu cầu/receipt đã qua nhưng lượng vẫn còn mở | Đã post GI/GR chưa, có return, reversal hoặc lịch chưa cập nhật không? |
| **Shortage/coverage issue** | Tồn dự kiến âm hoặc không đạt ngưỡng | Bắt đầu ngày nào, kéo dài bao lâu, cần lượng nào và từ nguồn nào? |

**Exception message là tín hiệu điều tra, không phải lệnh tự động sửa chứng từ.** Mã, diễn giải, ngưỡng và thời điểm MRP tạo message khác theo cấu hình. “Reschedule in” không cho phép tự đổi ngày PO nếu nhà cung cấp chưa thể xác nhận.

### Bước 6 — Chọn và kiểm chứng hành động

1. **Chuyển đổi proposal hợp lệ:** planned order sang production order/PR, hoặc PR sang PO theo quy trình; sau chuyển đổi kiểm tra không đếm trùng nguồn cung.
2. **Đẩy sớm receipt:** làm việc với Purchasing, Production hoặc điều chuyển nội bộ; xác nhận lead time, năng lực và ngày thực nhận.
3. **Điều chỉnh nguồn dư:** giảm/chia/lùi/hủy đề xuất chưa chuyển đổi; với PO hoặc production order đang thực hiện phải xem cam kết, trạng thái và tác động trước khi thay.
4. **Điều chỉnh requirement có phê duyệt:** nếu khách hàng hoặc kế hoạch sản xuất đồng ý đổi ngày/lượng; không xóa nhu cầu thật chỉ để tồn dự kiến dương.
5. **Chạy lại hoạch định và kiểm tra lại:** thực hiện MRP phù hợp phạm vi và quy trình hệ thống, sau đó đọc lại MD04; đảm bảo shortage/exception được xử lý và không phát sinh proposal trùng.

Đối với ví dụ trên, nếu đặt mua tiêu chuẩn cần **5 ngày cung ứng + 1 ngày xử lý nhập kho**, đề xuất ngày 16/03 rất khó đáp ứng nhu cầu 19/03 nếu không có nguồn hàng sẵn, mua khẩn hoặc thay đổi lịch. Không coi ngày receipt do planner nhập là cam kết giao hàng. Mọi phương án phải ghi rõ **lượng, ngày, bên chấp thuận, chứng từ và phương án dự phòng**.

## 6. Phân tích lỗi phổ biến

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm chứng |
| --- | --- | --- |
| MD04 âm ở một ngày nhưng cuối kỳ dương | Receipt đến sau demand; lịch sản xuất/giao hàng lệch | Tìm dòng đầu tiên âm, xác minh ngày nhận và lead time |
| Proposal xuất hiện trùng sau khi mua hàng tạo PR thủ công | PR chưa được tính vào MRP đúng phạm vi, firming hoặc dữ liệu nguồn chưa cập nhật | So chứng từ, material/plant/area, source requirement và trạng thái; tránh hủy nhầm |
| Không có proposal dù thiếu vật tư | MRP type, phạm vi chạy, planning file, dữ liệu master hoặc firming/time fence | Kiểm tra cấu hình và kết quả lần chạy, exception và nguyên nhân không tạo |
| MRP tạo quá nhiều quantity | Lot sizing, minimum lot, rounding, safety stock, coverage profile | Đối chiếu lượng ròng thiếu với quy tắc lot size |
| MRP tạo ngày quá muộn | Lead time, GR processing, factory calendar hoặc ngày demand thay đổi | So planning date và thời điểm khả dụng thực tế |
| Planned order không được MRP tự điều chỉnh | Firmed order, planning time fence hoặc tham số firming | Xem cờ firming và quyền chỉnh thủ công |
| PO vẫn hiện receipt dù hàng đã đến | GR chưa post đúng, hàng ở trạng thái khác, PO item/lịch chưa cập nhật | Mở goods movement, PO history và stock theo plant |
| PIR và sales order dường như đếm đôi | Planning strategy hoặc consumption không được áp dụng/hiểu đúng | Kiểm tra PIR consumption và chứng từ nhu cầu thực |
| Dư hàng ở plant A nhưng thiếu ở plant B | Khác plant/MRP area, stock transfer chưa triển khai | Đối chiếu luồng điều chuyển, tồn bên cấp và lịch nhận |
| Production order dự kiến có receipt nhưng không hoàn thành | Thiếu component, năng lực, yield thấp, chưa GR | Kiểm tra component shortages, xác nhận lệnh, goods receipt |

Trong mọi trường hợp, ưu tiên **sửa dữ liệu nguồn/cấu hình đúng quy trình**. Chỉnh thủ công ngày hoặc quantity mà không giải quyết lead time, nhu cầu hoặc nguồn cung có thể làm MRP lại tạo ra đề xuất sai trong lần chạy kế tiếp.

## 7. Kiểm chứng xuyên phân hệ SAP

| Liên kết | Chứng từ cần xem | Sai lệch cần tìm |
| --- | --- | --- |
| **SD → PP** | Sales order, delivery status, PIR consumption | Nhu cầu đã giao/hủy vẫn mở; dự báo cộng trùng |
| **PP → MM Purchasing** | Planned order, PR, PO, schedule, supplier confirmation | Proposal chưa chuyển đổi; quantity/ngày PO khác kế hoạch |
| **MM Inventory → PP** | Stock, GR, GI, return, transfer | Đã có GR nhưng sai material/plant, blocked/quality stock không khả dụng |
| **PP Shop Floor → MM** | Production order, component reservation, confirmation, finished goods GR | Sản lượng/tiến độ không khớp receipt dự kiến |
| **MM/PP → FI/CO** | Material document, accounting document, chi phí lệnh sản xuất | Bút toán giá trị/kỳ/kho/cost object khác chứng từ thực hiện |

Một **planned order/PR** mới chỉ là ý định cung ứng; nó không tự làm tăng tồn thực tế và không mặc nhiên sinh bút toán FI. **PO** đã phát hành cũng chưa phải goods receipt. Giá trị tồn kho hoặc chi phí có thể được hạch toán ở bước goods movement, invoice verification, confirmations/settlement tùy quy trình và cấu hình. Vì vậy, khi trên MD04 xuất hiện receipt nhưng trên báo cáo tồn hoặc sổ cái chưa có tăng tồn, hãy xác định **receipt đang ở trạng thái proposal, order hay đã GR** trước tiên.

Chuỗi truy vết cơ bản:

~~~text
Material + plant + MRP area + ngày
  -> MRP element + số chứng từ + item + open quantity
  -> Planned order / PR / proposal điều chuyển
  -> Production order / PO / chứng từ điều chuyển
  -> Goods issue, production confirmation, goods receipt (nếu có)
  -> Material document và accounting/controlling document liên quan
  -> Kiểm tra lại MD04, tồn kho và exception
~~~

Không ép số lượng kế hoạch, số lượng đã xác nhận, số lượng đã nhập và số lượng còn mở bằng nhau: chúng đại diện cho **các trạng thái khác nhau trong chuỗi thực hiện**. Với trường hợp mua một phần, nhập một phần hoặc trả hàng, phải đối chiếu theo item/lịch giao và số chứng từ gốc.

## 8. Bài thực hành tự kiểm tra

**Tình huống độc lập với ví dụ COMP-R100:** Material **MAT-Z20**, plant **P200**, tồn ban đầu **40 EA**, safety stock mục tiêu **10 EA** được dùng như ngưỡng riêng. Hệ thống có requirement **25 EA ngày D+1**, planned receipt **30 EA ngày D+2** và requirement **40 EA ngày D+3**. Không có nguồn cung/nơi chứa khác; giả định receipt được nhận và sử dụng được đúng ngày D+2.

Hãy tự trả lời:

1. Tồn dự kiến sau từng dòng bằng bao nhiêu?
2. Có ngày nào tồn âm không?
3. Có ngày nào tồn thấp hơn safety stock? Cần bổ sung bao nhiêu EA để đạt ngưỡng?
4. Nếu receipt 30 EA là planned order chưa chuyển đổi, cần kiểm tra gì trước khi coi là nguồn cung chắc chắn?

**Đối chiếu đáp án:**

| Mốc | Phép tính | Tồn dự kiến |
| --- | --- | ---: |
| D+1 | 40 − 25 | **15 EA** |
| D+2 | 15 + 30 | **45 EA** |
| D+3 | 45 − 40 | **5 EA** |

Không có ngày tồn âm nên **không thiếu hàng theo ngưỡng 0**. Tuy nhiên, ngày **D+3** còn **5 EA**, thấp hơn safety stock 10 EA **5 EA**. Nếu chính sách yêu cầu duy trì ngưỡng đó, phải có thêm **5 EA** trước hoặc đúng lúc cần hàng D+3, hoặc có phương án nghiệp vụ được phê duyệt. Số proposal được MRP tạo thực tế có thể cao hơn 5 EA vì lot sizing/rounding.

Planned order chưa được chuyển đổi và chưa bảo đảm nguồn cung. Cần xác minh procurement type, cờ firming, trạng thái chuyển đổi, lead time, ngày nhận và khả năng thực hiện của nguồn cung. Không ghi nhận 30 EA vào tồn hiện tại khi chưa có goods receipt hợp lệ.

## 9. Bộ ca kiểm thử nghiệp vụ/UAT

Chuẩn bị dữ liệu vật tư, plant/MRP area, tồn, lịch và chứng từ đúng phạm vi trong hệ thống kiểm thử. Lưu ID chứng từ và kết quả hiển thị **trước/sau** từng thao tác; mọi kiểm tra về giá trị kế toán chỉ áp dụng ở bước thực sự phát sinh bút toán theo thiết kế.

| Mã ca | Thiết lập và thao tác | Kết quả mong đợi |
| --- | --- | --- |
| PP-01 | Tồn 120, requirements 60/75, receipts 80/40/50 theo ngày ví dụ | Số dư lần lượt 60, −15, 65, 105, 155 EA; nhận ra shortage ngày 19/03 |
| PP-02 | Safety stock 20, thử hiển thị như ngưỡng hoặc dòng MRP theo cấu hình | Không trừ safety stock hai lần; giải thích được lượng thiếu so với ngưỡng |
| PP-03 | Planned order chưa chuyển đổi, sau đó chuyển theo procurement type | Chứng từ đích có liên kết; không đếm cùng lượng thành hai receipts độc lập |
| PP-04 | PR 40 EA đã chuyển một phần thành PO | Kiểm tra đúng lượng PR cần xử lý tiếp và lịch sử chuyển đổi |
| PP-05 | PO 50 EA đã goods receipt hợp lệ 30 EA | Tồn thực tăng theo GR; open receipt còn lại xác định theo PO history |
| PP-06 | Receipt dự kiến sau ngày requirement | MD04 thể hiện được thiếu hụt tạm thời dù cuối kỳ còn hàng |
| PP-07 | Planned order đã firmed, demand thay đổi trong planning time fence | MRP xử lý theo firming rule; planner thấy và kiểm tra được exception |
| PP-08 | Đổi lot size, rounding hoặc lead time trong dữ liệu chủ kiểm thử | Số lượng/ngày đề xuất phản ánh cấu hình khi chạy lại MRP đúng phạm vi |
| PP-09 | Sales order tiêu thụ PIR theo planning strategy | Nhu cầu ròng không bị cộng trùng; có thể truy nguồn |
| PP-10 | Tồn có ở plant/MRP area khác hoặc trong quality inspection | Phân biệt tồn vật lý, tồn được MRP tính và khả năng cấp phát |
| PP-11 | Hủy/giảm nhu cầu khi đã có PR, PO hoặc planned order | Có phân tích dư cung; proposal và đơn đã cam kết được xử lý khác nhau |
| PP-12 | Chuyển planned order sản xuất thành production order và thực hiện GR | Truy vết qua PP–MM–FI/CO; chưa GR thì không coi thành phẩm là tồn thực |

**Tiêu chí đạt:** Người kiểm thử giải thích được diễn biến tồn từng ngày; xác định chính xác proposal còn mở và owner; nhận diện exception không khả thi; đối chiếu được chứng từ chuyển đổi và open quantity; không tính trùng receipts; phân biệt dữ liệu hoạch định với hàng đã nhận hoặc bút toán đã phát sinh.

## 10. Checklist xử lý một vật tư trên hệ thống thật

- [ ] Đúng material, plant, MRP area, đơn vị tính và thời điểm tra cứu.
- [ ] Xác minh MRP type, procurement type, lead time, lot sizing, safety stock, planning time fence và firming.
- [ ] Đọc đúng sales order, PIR, dependent requirements và reservation; xét quy tắc consumption.
- [ ] Tính tồn dự kiến theo thời gian; đánh dấu ngày đầu thiếu và lượng thiếu để đạt safety stock.
- [ ] Liệt kê từng planned order, PR, stock transfer proposal chưa chuyển đổi và các PO/production order còn receipt mở.
- [ ] Kiểm tra số lượng còn mở, ngày nhận dự kiến, trạng thái phê duyệt, firming, chứng từ đích và tính khả thi.
- [ ] Phân tích exception, xác định action/owner/hạn phản hồi, lưu bằng chứng phê duyệt.
- [ ] Truy từ đề xuất đến đơn thực hiện, goods movement, dữ liệu tồn và bút toán FI/CO liên quan.
- [ ] Sau xử lý, đọc lại MD04 và kiểm tra hết thiếu hụt mục tiêu, không có nguồn cung bị cộng trùng.

**Nguyên tắc cốt lõi:** Stock/Requirements List là bức tranh **cung–cầu theo thời gian**. Một proposal còn mở là kế hoạch cung ứng chờ xử lý, chưa đồng nghĩa hàng đã đến đúng hạn. Phân tích đúng phải kiểm tra đồng thời **số lượng, ngày, trạng thái chứng từ và khả năng thực hiện**, rồi đối soát các chuyển động và chứng từ phát sinh giữa các phân hệ SAP.
