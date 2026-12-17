# Đảo thao tác lấy hàng khi khách giảm số lượng trước lúc xuất kho

## 1. Bài toán nghiệp vụ: đã pick 25 nhưng khách chỉ nhận 20

Trong kho vận hành SAP Extended Warehouse Management (**SAP EWM**), người lấy hàng có thể đã xác nhận **warehouse task (WT)** và chuyển hàng sang khu tập kết (*staging*) trong khi **goods issue (GI/PGI)** vẫn chưa được post. Nếu khách bất ngờ giảm số lượng cần giao, doanh nghiệp phải **điều chỉnh delivery và hoàn trả phần đã lấy dư về đúng vị trí kho**, không chỉ sửa quantity trên sales order hoặc bấm lại tác vụ trên máy quét.

Bài thuộc chương **Quản lý kho SAP EWM** của dịch vụ **SAP_FUNCTIONAL**. Theo phạm vi mô-đun, chuyên viên Functional cần cấu hình và kiểm chứng các quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đồng thời đối chiếu dữ liệu chủ, chứng từ và bút toán liên phân hệ để nhận diện sai lệch. Vì vậy, tình huống này phải được kiểm chứng ở **SD delivery → EWM warehouse request/task/HU → stock by bin → ERP goods issue/FI**, thay vì chỉ nhìn số “picked” trên màn hình.

**Mục tiêu học tập:**

1. Phân biệt **cancel một WT đang mở**, **điều chỉnh lượng pick đã xác nhận**, **đảo/hoàn trả một stock movement trong EWM** và **reverse PGI**.
2. Quyết định phương án theo **trạng thái thực tế**: chưa pick, pick một phần, đã confirm pick nhưng chưa GI, hoặc đã GI.
3. Xử lý yêu cầu giảm **DL-82 từ 25 xuống 20 chiếc**, **trả đúng 5 chiếc về A02**, giữ nguyên identity của lô L8 và handling unit (HU) theo dữ kiện.
4. Đối soát lượng tại **A01, A02 và khu tập kết**, không làm tăng hoặc giảm tổng tồn vật lý trong thao tác hoàn trả nội bộ.
5. Kiểm tra **machine scan gửi lặp**, thay đổi delivery đồng bộ ERP–EWM, phân quyền và chống double-post.
6. Lập SIT/UAT testcase, chứng cứ trước/sau và kết luận đúng ảnh hưởng lên tồn kho, xuất kho, FI/CO và vận tải.

> **Giới hạn SAP:** Tên app/transaction code, trạng thái WT/warehouse order, thao tác *unpick*, *cancel*, *put back*, *reverse warehouse task*, khả năng thay đổi outbound delivery và giao tiếp EWM–ERP phụ thuộc **embedded/decentralized EWM, release S/4HANA, warehouse process type, RF, HU handling và cấu hình kho**. Bài này trình bày **nguyên tắc kiểm soát cùng oracle số học**, không khẳng định có một nút “Reverse Picking” dùng được ở mọi môi trường. Không thao tác trực tiếp bảng hệ thống hoặc sửa chứng từ đã post ngoài quy trình được phê duyệt.

## 2. Ngữ cảnh thực hành: lấy đúng nhánh thuong-mai

**PRACTICE_CONTEXT_ID: thuong-mai**. Bộ thực hành **TM-08 · Từ đơn mua đến khóa sổ công ty thương mại** đặt tại **TM01, kho K01, tháng 06/2026, giờ Việt Nam**. Đơn vị hàng **HH-08 là chiếc**, ca chính dùng **VND**, không tính thuế, chiết khấu hoặc chênh lệch tỷ giá. Dữ liệu bắt đầu của ca chính: tồn kho bằng 0 trước hai lần nhập từ nhà cung cấp.

Để học về **đảo thao tác lấy hàng do khách giảm lượng trước GI**, chúng ta dùng đúng **nhánh thử riêng tại kho**: *“Nếu đã lấy 25 nhưng khách giảm xuống 20 trước xuất, trả 5 về A02.”* Theo quy định tình huống, **đặt lại dữ liệu sau mỗi phép thử**. Vì vậy, mọi tính toán dưới đây sử dụng **bản sao ở ngay trước lúc xuất DL-82**, không tự ghép với **RT-08/CM-08** của ca chính, cũng không dùng phép thử “lấy được 23/25” làm cùng một transaction.

### 2.1. Dữ liệu đầu vào đã cho

| Thành phần | Giá trị tình huống |
|---|---|
| Công ty / kho | **TM01 / K01** |
| Vật tư, đơn vị đo | **HH-08 / chiếc** |
| Lô | **L8** |
| Nhập ngày 04/06 | **GR-81: 60 chiếc**, vào **HU-81**, bin **A01** |
| Nhập ngày 07/06 | **GR-82: 40 chiếc**, vào **HU-82**, bin **A02** |
| Sales order | **SO-08**, bán chịu **75 chiếc** cho **KH-08** |
| Delivery đầu tiên | **DL-81: 50 chiếc** từ A01, giao ngày **10/06** |
| Delivery đang kiểm thử | **DL-82: ban đầu 25 chiếc** từ A02, lịch thực tế **11/06** |
| Xác nhận scanner | Máy quét gửi lại **cùng tác vụ lấy 25 chiếc** của DL-82; không được trừ thêm |
| Thay đổi khách yêu cầu | Sau khi đã lấy 25, **giảm còn 20 chiếc trước xuất kho** |
| Yêu cầu kho | **Hoàn trả 5 chiếc về A02** |
| Vận tải | Mỗi HH-08 **1 kg**; FO-82 liên kết DL-82, vận tải phải đọc lượng thực giao |
| Giá bán trong ca chính | **160.000 đồng/chiếc**; chỉ dùng nếu tạo phép tính tham khảo trong **nhánh thử**, không giả định hóa đơn ca chính giữ nguyên |

**Không có số WT/warehouse order cụ thể trong PRACTICE_CONTEXT.** Khi thực hành SAP, lấy các số **WT, WO, EWM delivery, warehouse request, HU và material document thực tế** do môi trường sinh ra. Không bịa số chứng từ và gọi đó là bằng chứng đã xảy ra.

### 2.2. Phân biệt nhánh thử và ca chính

| Ca chính TM-08 | Nhánh thử của bài này |
|---|---|
| DL-82 được xuất **25 chiếc** | Khách giảm DL-82 xuống **20 chiếc trước PGI** |
| Sau xuất DL-81 50 và DL-82 25 còn **25 chiếc trong kho** | Sau xuất DL-81 50 và DL-82 20 còn **30 chiếc trong kho** |
| Khách trả **5 chiếc** ngày 12/06 theo **RT-08**, tạo **HU-RT08** và **CM-08** | **Không có customer return RT-08** trong phép thử; 5 chiếc chỉ hoàn trả **nội bộ từ khu staging về A02** |
| Cuối ca chính: A01 **10** trong HU-81, A02 **15** trong HU-82 và **5** trong HU-RT08, tổng **30** | Cuối nhánh thử sau PGI 20: A01 **10** trong HU-81, A02 **20** trong HU-82 (nếu nhập lại đúng HU gốc), tổng **30** |

Hai nhánh có thể cùng **tổng 30 chiếc**, nhưng **nguyên nhân và cấu trúc chứng từ hoàn toàn khác**. Không lấy cùng tổng tồn để suy rằng delivery, customer return, AR, credit memo hoặc hàng đã giao cũng giống nhau.

## 3. Ba lớp trạng thái: delivery, picking và goods issue

### 3.1. Các đối tượng cần tách riêng

| Lớp | Đối tượng điển hình | Điều muốn biết |
|---|---|---|
| **SD / ERP** | SO-08, outbound delivery DL-82, item/schedule, confirmed quantity | Khách thật sự yêu cầu bao nhiêu; phần giảm **bị hủy hay còn giao sau**? |
| **EWM document** | Outbound delivery order (ODO)/warehouse request, EWM delivery item | EWM đã nhận đúng target **20 chiếc** chưa? |
| **Warehouse execution** | Warehouse task (WT), warehouse order (WO), wave, RF confirmation | Thực tế đã pick bao nhiêu, task **open/confirmed/cancelled**? |
| **HU / bin stock** | HU-82, A02, staging bin/HU nếu có | Hàng hiện ở **đâu**, thuộc **lô nào**, usable hay bị chặn? |
| **Outbound shipping** | Packing, staging, loading, TU/FO-82 và PGI status | 5 chiếc đã bị loại khỏi lượt xuất chưa? Có hàng đã qua cổng không? |
| **FI / inventory** | Material/accounting document sau GI | Tồn/giá vốn có bị giảm khi chưa thực sự GI không? |
| **Audit/integration** | Change log, queue, message ID, scanner event ID | Một yêu cầu giảm và một tác vụ hoàn trả có bị xử lý hai lần không? |

**WT** hướng dẫn chuyển một lượng stock từ nguồn sang đích; **WO** có thể nhóm nhiều WT để thực hiện. Tùy quy trình, task có thể chuyển HU nguyên kiện, lấy một phần HU, hoặc sử dụng 2-step picking. Người kiểm thử phải xác định **WT nào chứa 25 chiếc của DL-82**, không đảo cả WO nếu WO còn mang hàng của đơn khác.

### 3.2. Ba khái niệm đảo dễ nhầm

1. **Cancel open WT:** task chưa được xác nhận và chưa phát sinh chuyển động vật lý có kết quả cuối; có thể cancel/change theo khả năng hệ thống và phân quyền, rồi tạo task mới **20 chiếc**.
2. **Hoàn trả 5 đã pick:** WT lấy **25 chiếc đã confirmed** hoặc hàng đã chuyển thật sang staging; cần **quy trình EWM được hỗ trợ** để chuyển **5 chiếc ngược về A02**, điều chỉnh picked quantity/warehouse document đúng trạng thái và lưu tham chiếu. Không chỉ sửa trường “picked = 20” trong khi năm chiếc vẫn nằm tại staging.
3. **Reverse goods issue:** chỉ đặt ra **nếu GI/PGI đã post**. Khi đó inventory và FI/CO có thể đã chịu tác động; không còn là ca “trước xuất” được giao. Phải đánh giá reversal delivery/GI và downstream trước khi làm lại.

**Điểm quyết định là status, không phải tên nút:** cùng một yêu cầu giảm còn 20 nhưng đường thao tác hoàn toàn khác giữa “WT open”, “WT confirmed” và “GI posted”.

### 3.3. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["KH-08 giảm DL-82: 25 → 20 chiếc"] --> B["Chụp trạng thái ERP delivery, EWM WT/HU và GI"]
    B --> C{"PGI đã post?"}
    C -->|Có| D["Ngoài nhánh bài: kiểm soát reversal GI/điều chỉnh pháp lý"]
    C -->|Chưa| E{"WT pick 25 đã confirmed?"}
    E -->|Chưa| F["Kiểm tra thực tế; cancel/change open WT rồi tạo pick 20 theo thiết kế"]
    E -->|Có| G["Đếm staging 25; lập put-back/return 5 về A02"]
    F --> H["Đồng bộ EWM/ERP delivery: target 20, no open excess task"]
    G --> I["Confirm chuyển ngược 5 + đối soát HU/bin và picked net 20"]
    I --> H
    H --> J{"EWM, ERP, stock, HU và quyền đều khớp?"}
    J -->|Không| K["Giữ PGI; điều tra lệch/queue trước"]
    J -->|Có| L["Cho phép PGI đúng 20 chiếc"]
    L --> M["Đối chiếu A01 10 + A02 20 = 30 và document flow"]
~~~

Sơ đồ không bắt buộc thao tác cập nhật ERP delivery **luôn** diễn ra sau EWM unpick. Một số kiến trúc chỉ chấp nhận thay đổi số lượng khi WT đã giải phóng, hoặc yêu cầu **đảo/trả WT trước rồi hệ thống mới nhận delivery change**. Thứ tự thực thi phải theo **cơ chế được hỗ trợ trong hệ thống thử**, nhưng mọi nhánh đều phải tới cùng **trạng thái nhất quán trước PGI**.

## 4. Tính tồn đúng tại từng thời điểm

### 4.1. Snapshot trước khi pick DL-82

GR-81 và GR-82 đã nhận tổng **60 + 40 = 100 chiếc L8**. DL-81 đã xuất **50 từ A01**. Trước khi lấy DL-82, không có giao dịch khác trong nhánh:

| Vị trí | Thành phần | Số lượng |
|---|---|---:|
| A01 | HU-81 sau DL-81 50 | **10 chiếc** |
| A02 | HU-82, chưa pick DL-82 | **40 chiếc** |
| Staging cho DL-82 | Chưa lấy | **0 chiếc** |
| **Tổng vật lý còn ở K01** | 100 nhận − 50 đã GI | **50 chiếc** |

Tổng vật lý 50 **không có nghĩa tất cả 50 là ATP available**, vì còn phải xét reservation, stock status và delivery allocation; đây chỉ là tổng **theo vị trí**.

### 4.2. Sau khi WT pick 25 được confirmed, chưa GI

Giả định **25 chiếc từ HU-82/A02** đã được chuyển vật lý sang staging cho DL-82, còn **15 ở A02**:

| Vị trí | Trước pick | Sau pick 25, trước PGI |
|---|---:|---:|
| A01 / HU-81 | 10 | **10** |
| A02 / HU-82 | 40 | **15** |
| Staging / picked cho DL-82 | 0 | **25** |
| **Tổng vật lý trong K01** | **50** | **50** |
| Đã PGI trên DL-82 | 0 | **0** |

Như vậy **pick 25** là chuyển vị trí/đặt dưới kiểm soát outbound, **không phải đã xuất khỏi kho cho khách**. Nếu ứng dụng EWM thực tế dùng stock type/bin khác, phải map chính xác “đã lấy” và “đang staging” thay vì giả định staging luôn là một bin đơn nhất.

### 4.3. Sau khi trả lại 5 về A02

Khách giảm nhu cầu đang giao từ **25 xuống 20 chiếc** trước PGI:

~~~text
Original pick confirmed for DL-82           25 chiếc
Customer-approved new outbound quantity     20 chiếc
Excess to put back                           5 chiếc

A02 before put-back                         15 chiếc
Put-back received at A02                     5 chiếc
A02 after put-back                          20 chiếc

Staging before put-back                     25 chiếc
Staging after put-back                      20 chiếc
Net quantity ready for PGI DL-82            20 chiếc
~~~

| Vị trí | Sau pick 25 | Sau hoàn trả 5, trước PGI |
|---|---:|---:|
| A01 / HU-81 | **10** | **10** |
| A02 / HU-82 | **15** | **20** |
| Staging / DL-82 | **25** | **20** |
| **Tổng vật lý tại K01** | **50** | **50** |
| **Đã PGI DL-82** | **0** | **0** |

**Bất biến kiểm thử:** hoàn trả 5 từ staging về A02 là chuyển nội bộ; **+5 ở A02 và −5 ở staging**, thay đổi ròng toàn kho **0**. Nếu hệ thống có HU staging riêng, cần xác nhận năm chiếc được chuyển vào HU-82 hoặc HU được doanh nghiệp duyệt tại A02; **không tự giả định EWM cho merge HU bất kỳ mà không cần kiểm tra cấu hình/HU hierarchy**.

### 4.4. Sau khi GI hợp lệ 20 chiếc

| Vị trí hoặc chỉ tiêu | Sau hoàn trả, trước PGI | Sau PGI 20 |
|---|---:|---:|
| A01 / HU-81 | 10 | **10** |
| A02 / HU-82 | 20 | **20** |
| Staging / DL-82 | 20 | **0** |
| **Tồn vật lý còn tại K01** | **50** | **30** |
| Lũy kế GI DL-81 | 50 | **50** |
| Lũy kế GI DL-82 | 0 | **20** |
| **Tổng GI hai delivery** | **50** | **70** |

Hai phương trình độc lập:

~~~text
Stock at K01 after PGI:
  100 received − 50 GI DL-81 − 20 GI DL-82 = 30 chiếc
  A01 10 + A02 20 = 30 chiếc

DL-82 picking:
  25 originally picked − 5 physically put back = 20 net
  20 net picked − 20 GI = 0 staged for delivery
~~~

**Không được kết luận “DL-82 đã trả 5 từ khách”**: năm chiếc **chưa ra khỏi K01**, không sinh customer return RT-08 hoặc credit memo CM-08 trong nhánh thử.

## 5. Các bước thực thi có kiểm soát trên SAP EWM

### Bước 1 — Xác nhận thay đổi từ khách và quyết định số lượng mở

Ghi yêu cầu giảm **DL-82 25 → 20 chiếc** với người chấp thuận, ngày giờ, sales order **SO-08**, delivery item, lô **L8** và lý do. Kiểm tra **KH-08** có thay đổi **số lượng đơn gốc** hay chỉ thay **số lượng giao đợt này**.

- Nếu khách **hủy hẳn 5 chiếc**, phải điều chỉnh/đóng **phần lượng SO-08 còn lại** theo quyền, để không tự phát sinh đề xuất giao tiếp.
- Nếu khách **chỉ hoãn 5 chiếc**, có thể còn **5 open** trên SO/delivery schedule hoặc cần một delivery tương lai theo thiết kế.
- Không tự biến việc giảm delivery 25 xuống 20 thành **xóa luôn năm chiếc trên SO** nếu chưa có phê duyệt.

Với dữ liệu đang thử, **trọng tâm oracle kho là DL-82 chỉ PGI 20**. Việc khách hủy hay dời năm chiếc còn lại là **tham số nghiệp vụ phải được ghi rõ khi test**, không suy từ câu giảm số lượng chung.

### Bước 2 — Khóa snapshot trước sửa

Lưu **trước khi đổi**:

1. ERP/SD delivery DL-82: target 25, GI status chưa post, customer/sales order item.
2. EWM outbound delivery order/warehouse request: quantity 25 và sync status.
3. Warehouse task đã pick 25: WT ID, warehouse order, source bin **A02**, source HU **HU-82**, destination staging/HU, batch L8 và status **confirmed**.
4. Tồn theo material–warehouse–storage type–bin–HU–batch: **A01 10, A02 15, staging 25** sau pick.
5. Scanner event reference: cùng task 25 đã được gửi lại ở nhánh ca chính; phải bảo vệ khỏi xử lý hai lần.
6. FO-82/TU/loading: chưa rời kho, số lượng/tải trọng gắn delivery còn cần cập nhật.

**Nếu chưa xác nhận WT 25 thật sự đã confirmed**, không thực hiện thao tác “unpick” theo phỏng đoán. Một màn hình báo *open WT* khi người lấy đã chuyển hàng vật lý cần điều tra trạng thái **thực địa vs SAP** trước.

### Bước 3 — Chọn cách xử lý đúng trạng thái WT

| Trạng thái thực tế | Hành động nguyên tắc | Điều kiện không được bỏ qua |
|---|---|---|
| **WT 25 open, chưa di chuyển vật lý** | Cancel/adjust task chưa xác nhận, tạo task pick **20** | Không để open 25 và new 20 cùng có hiệu lực |
| **WT open nhưng đã lấy vật lý 25** | Kiểm kê/chốt di chuyển thực tế, xử lý theo quy trình exception có hỗ trợ | Không xóa WT rồi coi 25 vẫn nguyên trong A02 |
| **WT confirmed 25, hàng ở staging** | Tạo/confirm **put-back/reverse movement 5** về A02, điều chỉnh picked/delivery quantities | Phải có movement reference và chứng minh staging còn 20 |
| **WT confirmed, hàng đã đóng HU vận tải** | Kiểm tra repack/deconsolidation và quyền mở HU, rồi put-back 5 | Không tự đổi nội dung HU khi seal/loading đã khóa |
| **PGI đã post** | **Ngoài phạm vi ca trước xuất**: đánh giá reverse GI và document flow | Không tạo nội bộ put-back để lách FI/material posting đã xảy ra |

EWM có thể giới hạn việc **cancel WT đã confirmed**. Khi đó dùng **warehouse task/stock movement bù trừ** hoặc workflow điều chỉnh được hỗ trợ; không coi “cần đảo” đồng nghĩa được phép xóa lịch sử task đã confirmed.

### Bước 4 — Thực hiện hoàn trả năm chiếc đúng lô và HU

Kiểm tra người được phân quyền, route trả từ staging về **A02**, số lượng **5 chiếc HH-08 lô L8**, HU/source reference. Trong quy trình thực tế, có thể phải **unassign 5 chiếc khỏi delivery/HU staging**, tạo **WT chiều ngược**, **confirm putaway** hoặc chuyển ngược theo app kho tương ứng. Dù triển khai theo cách nào, expected:

~~~text
Source batch                    L8
Material                        HH-08
Qty to reverse/put back         5 chiếc
Original picking WT             actual WT for DL-82 / 25 chiếc
Destination bin                 A02
Destination HU                  HU-82 or documented approved handling
Physical verified at A02        +5 chiếc
Remaining picked for DL-82      20 chiếc
~~~

Sau khi hoàn trả, phải đọc **HU-82 thực tế**: nếu 15 chiếc còn sẵn đã được cộng lại 5 vào HU đó, HU-82 phải có **20 chiếc** trong A02. Nếu hệ thống không hỗ trợ merge về HU-82 và dùng HU mới, **tổng A02 20** vẫn là bất biến; evidence phải giải thích khác biệt HU thay vì khẳng định HU gốc tự tăng.

### Bước 5 — Cập nhật và đồng bộ delivery 20 chiếc

Đảm bảo **ERP/SD delivery DL-82 và EWM outbound delivery item** đồng nhất về:

- HH-08, batch L8, sales order/reference, warehouse K01.
- **Delivery quantity = 20**, net picked/confirmed = **20**.
- Không còn WT mở hoặc staging reservation **5 chiếc dư**.
- HU/packing/loading/TU hoặc freight order FO-82 chỉ mang lượng giao thực tế phù hợp.
- Cập nhật quantity được phê duyệt và có audit trail; không sửa master data để giải quyết một delivery.

Nếu EWM–ERP dùng asynchronous queue/message, đợi **trạng thái đồng bộ thực** và kiểm tra **target message/document**, không kết luận “ERP đã giảm 20” chỉ vì EWM hiện 20 hoặc ngược lại. Không cho PGI khi **ERP 25 nhưng EWM 20** mà chưa xử lý sai lệch theo phương án được hỗ trợ.

### Bước 6 — Kiểm tra quyền, trạng thái đóng gói và điều kiện GI

Trước GI, xác nhận người có quyền release/pick/put-back/PGI, lot stock status và delivery block; đối chiếu **20 chiếc ở staging** với **delivery quantity 20** và **FO-82 loading 20 kg** nếu vận tải tiếp tục theo lượng mới.

Một cửa sổ trạng thái bị khóa vì loading hoàn tất, wave đã đóng hoặc carrier acceptance không được “mở” bằng thay đổi dữ liệu trực tiếp. Cần phối hợp logistics/transportation theo SOP.

### Bước 7 — Post GI và đối chiếu chứng từ nguồn–đích

Chỉ khi tất cả điều kiện trên đạt mới thực hiện **PGI 20**. Sau đó xác nhận một **material document/ERP goods issue reference** đúng quantity **20**, không có **25 GI** trước đó và không có duplicate từ scanner. Đọc stock theo bin: A01 10, A02 20, staging 0 (theo giả định đã xuất hết 20).

**FI inventory/COGS** phải được đối chiếu theo **PGI đã post**, không hạch toán COGS cho 5 chiếc được hoàn trả nội bộ. Nếu costing/valuation thực tế có nhiều cấu phần, phải đọc FI posting và giá trị thực tế; không suy một tài khoản hoặc giá vốn từ số lượng mà không kiểm tra thiết kế.

## 6. Phân quyền, idempotency và bằng chứng không có side effects

### 6.1. Máy quét gửi lặp task pick 25

Tình huống nêu **cùng tác vụ lấy 25 chiếc** của DL-82 được máy quét gửi lại. Đây là dữ liệu điển hình cho **idempotency**:

- **Một task pick hợp lệ** phải có một kết quả business confirmation, không tăng số picked từ **25 lên 50**.
- Một bản tin gửi lặp phải được nhận diện theo **warehouse number, WT number, task item, source message/correlation ID và trạng thái target**.
- Nếu message đã tới EWM và commit nhưng phản hồi mất, retry **không được tạo material/stock movement thứ hai**.
- Nếu hệ thống log “duplicate ignored”, vẫn đọc **actual stock/staging** để chứng minh thực sự không giảm thêm 25 tại A02.

Không kết luận có lỗi nếu cùng WT được hiển thị ở **hai màn hình** khác nhau; cần chứng minh **hai lần effect trên stock** hay chỉ **hai lần nhận thông điệp**.

### 6.2. Yêu cầu hoàn trả 5 cũng phải chống lặp

Sau khi put-back **5**, staging còn **20**, A02 có **20**. Nếu user quét lại **cùng thao tác trả 5**, không được đẩy A02 lên **25** và staging xuống **15**. Bản tin trả hàng có original WT/put-back transaction ID, status và **quantity ròng đã xử lý**.

Khi sự kiện lặp đến từ interface, kiểm tra **business key của stock movement** chứ không chỉ timestamp; hai thao tác hợp lệ khác nhau có thể cùng số lượng 5 nên không thể dùng **quantity = 5** làm khóa chống trùng.

### 6.3. Separation of Duties

| Vai trò | Quyền cần giới hạn | Negative test |
|---|---|---|
| Sales/customer service | Chấp nhận yêu cầu giảm quantity theo policy | Không trực tiếp thay đổi stock bin/HU ngoài quyền |
| Warehouse picker | Confirm task thực hiện vật lý | Không tự chỉnh ERP billing/PGI hoặc tạo movement tùy ý |
| Warehouse supervisor | Approve/carry out put-back exception theo thiết kế | Không bypass record reason/audit trail |
| Shipping/transport | Check pack/load/FO-82 trước PGI | Không post GI 25 khi delivery đã giảm xuống 20 |
| FI/controller | Đối soát ERP goods movement và COGS | Không ghi journal bù thủ công cho 5 chiếc chưa GI |
| Integration operator | Theo dõi queue/retry và mapping | Không replay toàn delivery như transaction mới khi đã commit |

SoD ở đây là **quy tắc đề xuất để test**, không phải khẳng định SAP mặc định tách quyền như bảng. Quyền và workflow thực tế do doanh nghiệp phê duyệt.

## 7. Liên kết với ERP, FI và chứng từ vận tải

### 7.1. Trước PGI, hoàn trả 5 là nghiệp vụ kho nội bộ

Trong kịch bản branch đã pick **25**, hoàn trả **5** trước GI:

| Sự kiện | Số lượng ảnh hưởng | Hệ quả cần kiểm tra |
|---|---:|---|
| WT pick A02 → staging | 25 | Đổi bin/stock allocation EWM; **chưa phải GI** |
| WT put-back staging → A02 | 5 | Đổi ngược vị trí EWM; **không có customer return** |
| Delivery DL-82 adjusted | 25 → 20 | Confirmed/outbound quantity đúng trước GI |
| PGI DL-82 | **20** | Hàng thực rời kho; ERP inventory/COGS theo posted movement |

**Không có hóa đơn hay chứng từ tín dụng phát sinh chỉ vì unpick 5 trước GI.** Hóa đơn **AR-08 12.000.000 đồng cho 75 chiếc** và **CM-08 800.000 đồng do khách trả 5 chiếc** thuộc **ca chính**, không phải các kết quả đã xảy ra trong phép thử sửa picking này.

### 7.2. Nếu có phép tính giá trị theo giá bán

Giá bán đã cho **160.000 đồng/chiếc**. Chỉ khi **nhánh thử** được doanh nghiệp xác nhận sẽ bán và lập hóa đơn theo **70 chiếc đã giao** (DL-81 50 + DL-82 20) và không còn phần giao/billing nào khác:

~~~text
Original planned deliveries:       50 + 25 = 75 chiếc
Adjusted delivered quantity:       50 + 20 = 70 chiếc
Reduced quantity:                  5 chiếc

Illustrative merchandise amount:
  Original 75 x 160.000 = 12.000.000 đồng
  Adjusted 70 x 160.000 = 11.200.000 đồng
  Difference            =    800.000 đồng
~~~

Đây là **phép tính chênh giá trị giao dự kiến** của nhánh thay đổi **trước GI**, không phải credit memo **CM-08 800.000** của ca chính. Nếu SO-08 còn **5 chiếc chờ giao sau**, doanh thu toàn đơn chưa thể kết luận giảm 800.000. Nếu khách hủy 5, phải có **change/cancellation reference** hợp lệ trước khi coi đơn còn 70.

Không tự dựa trên hàng đã pick 25 để ghi nhận 12.000.000 đồng AR khi thực tế chỉ có thể GI 20 ở DL-82 trong nhánh.

### 7.3. Vận tải FO-82 chịu tác động gì?

Mỗi HH-08 nặng **1 kg**, vì vậy:

| Chỉ tiêu FO-82 | Trước thay đổi | Sau giảm nếu thực giao đúng |
|---|---:|---:|
| Lượng DL-82 dự kiến | 25 chiếc | **20 chiếc** |
| Khối lượng vận tải của DL-82 | 25 kg | **20 kg** |
| Chênh lệch tải | — | **−5 kg** |
| Giới hạn xe | 50 kg | **Không vượt 50 kg** trong cả hai kịch bản |

Nếu hợp đồng vận tải **thực sự** tính theo 200.000 + 8.000 đồng/kg cho mỗi chuyến, **giá trước phụ phí của FO-82** ở 20 kg sẽ là **360.000 đồng**, thay vì **400.000 đồng** ở 25 kg, chênh **40.000 đồng**. Tuy nhiên, chi phí freight order, phụ phí 50.000 một lần và invoice **VC-02** trong **ca chính** đã dựa trên lượng giao cũ. **Không tự điều chỉnh invoice/chi phí FO-82 bằng phép tính giả định**; phải có thỏa thuận tính lại cước, trạng thái settlement, carrier confirmation và phê duyệt trong nhánh riêng.

### 7.4. Nếu GI đã lỡ post 25

Đây là **negative scenario độc lập**: thời điểm customer change đến **sau GI** chứ không còn “trước lúc xuất kho”. Khi đó phải kiểm tra delivery/PGI document, hàng đã rời K01 hay chưa, vận tải/carrier, FI inventory/COGS và invoice nếu có; chọn quy trình **reverse GI/return/credit** hợp lệ tùy tình trạng thực tế. **Không được tạo WT trả 5 vào A02 như hàng vẫn ở staging** nếu năm chiếc đã đi khỏi kho.

## 8. Nhầm lẫn thường gặp và cách nhận diện

| Nhầm lẫn | Hệ quả sai | Cách kiểm chứng |
|---|---|---|
| Sửa delivery 25 → 20 là đủ | Staging vẫn giữ 25, hàng dư không về A02 | Đọc material–bin–HU stock và confirmed WTs |
| Cancel WT đã confirmed như open WT | Không đúng trạng thái/audit, stock sai | Xác định task status, tìm movement bù trừ hợp lệ |
| Trả 5 ở bin khác rồi ghi A02 có 20 | Không truy được vị trí thật hoặc HU sai | Scan dest bin, HU, batch và WT confirm |
| “Pick 25” đồng nghĩa “GI 25” | Ghi sai tồn và COGS trước xuất | Phân biệt WT confirmation với PGI material document |
| Double scan task 25 → picked 50 | Sai tồn/staging, có thể âm stock | Event ID, WT/WO state, stock before/after |
| Double scan put-back 5 → A02 +10 | Tạo tồn ảo hoặc staging thiếu | Put-back reference/idempotency, quantity ròng |
| Dùng RT-08 để sửa picking | Tạo customer return và credit memo không có hàng đã giao | Tách test trước GI với customer return ca chính |
| Giảm delivery nhưng giữ SO 75 mà tuyên bố đã hủy 5 | Backorder/cam kết khách sai | SO item/open quantity, confirmed schedule lines |
| EWM20 và ERP25 mà vẫn PGI | Sổ nguồn–đích chênh lệch | Delivery status/queue, ERP accounting document |
| Dùng số tồn 30 của ca chính để chứng minh nhánh | Tổng giống nhưng HU/customer return khác | So A02 HU-82 20 với 15 + HU-RT08 5 |
| Không kiểm tra vận tải | FO-82/TU vẫn mang 25 kg | Loading/FO quantities và carrier documents |
| Hệ thống cho issue 20 nhưng tồn vẫn 25 staged | Còn 5 chưa xử lý, không thể đóng execution | Bin/HU/staging after PGI, pending WT |
| Stock report không lọc batch L8 | Đếm stock của lô khác | Material/warehouse/stock type/bin/HU/batch |
| Báo cáo cùng số nhưng snapshot khác giờ | Kết luận sai về các WT đang mở | Lưu timestamp, message queue sync và posting date |

## 9. Bộ testcase SIT/UAT trọng yếu

Ma trận sau là **kịch bản cần chạy**, không phải bằng chứng SAP đã thực thi. Các nhánh negative phải **reset dữ liệu về precondition riêng** và không thay đổi kết quả gốc của TM-08. Không dùng SO/WT/DL đã có GI thật để thử cancel trực tiếp trên production.

| TC | Điều kiện và hành động | Expected result / negative oracle |
|---|---|---|
| **EW01 – Baseline receipts** | GR-81 60 A01/HU-81 và GR-82 40 A02/HU-82 | Tồn tổng **100** lô L8 trước giao |
| **EW02 – DL-81 posted** | GI DL-81 50 từ A01 | A01 **10**, A02 **40**, tổng còn **50** |
| **EW03 – Pick DL-82 25** | Confirm WT 25 từ HU-82/A02 | A02 **15**, staging **25**, chưa GI DL-82 |
| **EW04 – Scanner retry** | Gửi lặp cùng pick WT 25 | Không pick thêm 25; A02 **15**, staging **25** |
| **EW05 – Customer approval** | Giảm DL-82 từ 25 xuống 20 trước GI | Có approval/ref, mục tiêu delivery **20**, chính sách 5 hủy/hoãn rõ |
| **EW06 – Open WT branch** | Task 25 chưa confirmed và chưa di chuyển vật lý | Cancel/adjust theo thiết kế, tạo net task **20**, không có double task |
| **EW07 – Confirmed WT branch** | 25 đã được pick/stage, chưa GI | Hoàn trả **5 về A02** bằng quy trình EWM được hỗ trợ |
| **EW08 – Return bin** | Put-back 5 từ staging tới A02 | A02 **15 → 20**, staging **25 → 20** |
| **EW09 – HU trace** | Đọc HU-82 sau return | HU-82 **20** nếu đúng HU được nhập lại; nếu HU mới, tổng bin 20 có mapping |
| **EW10 – Batch control** | Kiểm soát lô L8 trên WT return | Không trả lô khác, không tạo HU/stock trái batch |
| **EW11 – Double put-back** | Replay cùng yêu cầu trả 5 | Không đưa A02 lên 25 hoặc staging xuống 15 |
| **EW12 – ERP–EWM sync** | Sửa DL-82 thành 20 | Delivery outbound ERP/EWM cùng material/item/quantity/status |
| **EW13 – Queue delay** | Một bên đã thành 20, bên kia còn 25 | Chặn GI theo policy, xử lý queue và verify target sync |
| **EW14 – Stock conservation** | Sau put-back, trước GI | A01 **10** + A02 **20** + staging **20** = **50** |
| **EW15 – PGI 20** | Thực hiện GI sau sync và put-back | Một GI **20**, không GI **25** hay **40** |
| **EW16 – Final inventory** | Sau GI20 | A01 **10**, A02 **20**, staging **0**, còn **30** |
| **EW17 – No fictitious return** | Đối soát các ref sau put-back | Không tự sinh **RT-08, HU-RT08, CM-08** trong nhánh |
| **EW18 – No premature FI posting** | Pick/put-back nhưng chưa GI | Không ghi nhận COGS thêm cho 5 chiếc trả lại |
| **EW19 – Full order handling** | SO-08 ban đầu 75, DL-81 50, DL-82 20 | Quyết định còn 5 **open hay cancel** đúng approval |
| **EW20 – Vehicle load** | FO-82 liên kết DL-82 | Loading chỉ **20 kg** cho delivery tương ứng |
| **EW21 – Pick partial separate** | Test khác: lấy được **23/25** | Có **2 chiếc còn open** theo phép thử riêng; không dùng cùng put-back 5 |
| **EW22 – Stock count separate** | Kiểm kê lúc WT còn open | Chụp snapshot/giờ, làm rõ in-transit task trước duyệt chênh lệch |
| **EW23 – Unauthorised reversal** | User thiếu quyền cố put-back/reassign | Từ chối, không thay HU/bin/stock |
| **EW24 – Already PGI separate** | Giả lập GI25 đã post rồi khách giảm | Không xử lý bằng put-back trước GI; áp dụng reversal/return hợp lệ |
| **EW25 – Wrong HU/bin** | Chọn nhầm HU khác hoặc A01 khi trả 5 | Không sign-off; phát hiện lệch stock/lô và sửa theo quyền |
| **EW26 – Audit trail** | Truy một yêu cầu giảm | Có SO/DL, EWM WT gốc, put-back ref, GI20, actor/timestamp |
| **EW27 – Cost impact** | Đối soát FI sau GI | FI/COGS chỉ theo **net GI20**, không tính 5 chưa xuất |
| **EW28 – Regression** | Kích hoạt workflow mới của delivery change | DL-81 50 và luồng pick bình thường khác không bị sửa sai |
| **EW29 – No cross-case mixing** | So với ca chính có RT-08 | Hai snapshot 30 chiếc được giải thích bằng **composition khác** |
| **EW30 – Duplicate GI** | Trigger lại thông điệp giao 20 | Không tạo PGI 20 lần hai; target accounting document duy nhất theo rule |

**Giới hạn test EW24:** nếu PGI đã post, giải pháp có thể liên quan chứng từ đảo, FI, carrier và khách hàng; tuyệt đối không áp dụng lại quy trình hoàn trả năm chiếc **chưa xuất** như thể goods issue chưa xảy ra. **EW21–EW22** là các phép thử khác trong bộ *thuong-mai*, phải reset dữ liệu trước khi chạy.

### 9.1. Mẫu test chi tiết: EW07 + EW08

| Trường | Nội dung |
|---|---|
| Requirement | DL-82 đã pick 25 nhưng khách giảm còn 20 **trước GI** |
| Test ID | **EW07-EW08** |
| Precondition | SO-08, DL-81 GI50, DL-82 delivery25; WT pick25 **confirmed**; no PGI DL-82 |
| Initial stock | A01 10, A02 15, staging25, total K01 50, HH-08 batch L8 |
| Actor | Warehouse supervisor/picker theo role được duyệt |
| Action | Ghi change ref khách; thực hiện put-back 5 tới A02; đồng bộ delivery20 |
| Positive oracle | A01 10, A02 20, staging20; EWM/ERP delivery20 |
| Negative oracle | Không có GI25, không double pick/put-back, không RT-08/CM-08 |
| Required evidence | Original WT25, put-back WT/material reference, bin/HU stock, delivery change log, ERP/EWM status |
| Actual result | **Chưa chạy trên SAP**; điền số chứng từ và số lượng thực khi SIT |
| Verdict | **NOT RUN** cho tới khi có bằng chứng thực tế |

### 9.2. BDD mô tả “đã pick rồi giảm”

~~~gherkin
Feature: Đảo phần picking dư khi DL-82 giảm trước PGI
  # Dữ liệu thực hành TM-08, nhánh độc lập tại K01.

  Scenario: Hoàn trả năm chiếc đã pick dư về A02
    Given GR-81 đã nhận 60 chiếc HH-08 L8 vào A01
      And GR-82 đã nhận 40 chiếc HH-08 L8 vào A02
      And DL-81 đã GI 50 chiếc từ A01
      And WT cho DL-82 đã confirm pick 25 từ HU-82 A02
      And DL-82 chưa post goods issue
    When khách chấp thuận giảm DL-82 xuống 20 chiếc
      And kho hoàn trả 5 chiếc đúng lô L8 về A02 theo process được hỗ trợ
      And EWM và ERP delivery được đồng bộ xuống 20
    Then A01 có 10 chiếc
      And A02 có 20 chiếc
      And staging còn 20 chiếc
      And tổng vật lý K01 vẫn 50 chiếc trước GI
      And không có customer return hoặc credit memo

  Scenario: Scan lặp không làm hoàn trả hai lần
    Given put-back của 5 chiếc đã confirmed và staging còn 20
    When cùng message/transaction return 5 được nhận lại
    Then không phát sinh put-back document thứ hai có business effect
      And A02 vẫn 20 chiếc
      And staging vẫn 20 chiếc
      And không có PGI trước khi delivery status hợp lệ
~~~

## 10. Hồ sơ bằng chứng và cách truy vết hai hệ thống

### 10.1. Evidence register

| Evidence ID | Test chính | Dữ liệu cần lưu |
|---|---|---|
| **EV01** | EW01–EW02 | GR-81/HU-81/A01 60, GR-82/HU-82/A02 40, DL-81 PGI50 |
| **EV02** | EW03 | WT/WO gốc của DL-82 pick25, source HU-82/A02, destination staging, batch L8 |
| **EV03** | EW04 | RF scanner event và duplicate reference; không double confirm |
| **EV04** | EW05 | Customer approved change 25→20, SO/DL item, status, người duyệt |
| **EV05** | EW07–EW08 | Reverse/put-back task reference5, confirm time và bin A02 |
| **EV06** | EW09–EW10 | HU-82 contents, batch L8, quantity20 hoặc HU mapping được duyệt |
| **EV07** | EW12–EW13 | ERP/EWM outbound delivery20, message/queue confirmation |
| **EV08** | EW14 | Stock before/after theo bin/HU/staging, physical total50 |
| **EV09** | EW15–EW16 | PGI20, material document, FI accounting reference và tồn cuối30 |
| **EV10** | EW11 | Duplicate put-back request và stock invariant |
| **EV11** | EW17 | Không có RT-08/CM-08 trong nhánh; phạm vi chứng từ không bị trộn |
| **EV12** | EW19–EW20 | SO remainder/cancellation decision, FO-82 loading20kg |
| **EV13** | EW23–EW25 | Authorization negative, wrong bin/HU, already-posted branch |
| **EV14** | EW26–EW30 | Audit/change/duplicate-GI, retest và regression |
| **EV15** | Sign-off | Actual document IDs, owner, timestamp, defect ID, verdict và approval |

**Đây là danh mục bằng chứng dự kiến.** Không tạo giả số WT và gắn nhãn PASS chỉ vì bảng stock tính đúng. Khi chạy test, cần lưu **warehouse number, HU, storage type/bin, material, batch, quantity/UoM, WT/WO IDs, delivery item, PGI/material document/year/item, system client, role, timestamp và báo cáo có filter**.

### 10.2. Các bước tra cứu thực tế

Tùy release/configuration EWM, người thực hiện có thể sử dụng **warehouse monitor**, **outbound delivery order monitor**, **warehouse task display/confirmation**, **RF picking/putaway**, **HU monitor**, **ERP outbound delivery display**, **goods movement/accounting document display**, hoặc ứng dụng Fiori tương ứng.

Không dùng một tên transaction code làm **proof of posting**. Chỉ khi số chứng từ cùng **business reference, status, quantity và timestamp** khớp giữa EWM và ERP mới có thể kết luận.

## 11. Bài tập thực hành và đáp án

### Đề bài – dùng nhánh giảm DL-82 của thuong-mai

**Câu 1.** Từ GR-81 60 chiếc A01 và GR-82 40 chiếc A02, sau DL-81 GI50 chiếc ở A01, tổng tồn và tồn từng bin là bao nhiêu trước khi pick DL-82?

**Câu 2.** WT DL-82 đã confirm pick 25 chiếc từ HU-82/A02 nhưng chưa PGI. Tính lượng A02 và staging ở thời điểm đó; tổng vật lý K01 có giảm chưa?

**Câu 3.** Khách giảm delivery 25 xuống 20 trước xuất. Cần hoàn trả bao nhiêu, về bin nào? Sau hoàn trả, số A02 và staging bằng bao nhiêu?

**Câu 4.** Sau PGI hợp lệ 20 chiếc của DL-82, tính tổng hàng rời K01 từ hai delivery và tồn cuối; kiểm tra hai phương trình đối soát.

**Câu 5.** Tại sao không được dùng **RT-08** và **CM-08** của ca chính để chứng minh đã trả năm chiếc picking dư trong nhánh này?

**Câu 6.** Một nhân viên cancel WT pick25 đã confirmed nhưng không đưa năm chiếc từ staging về A02. Cần báo FAIL ở những oracle nào?

**Câu 7.** Nếu customer service chỉ giảm DL-82 xuống20 nhưng SO-08 vẫn còn 75, phải hỏi thêm điều gì về năm chiếc chưa giao?

**Câu 8.** Quét lại cùng WT pick25 hay put-back5 có thể làm hỏng những số nào? Nêu ít nhất ba khóa/bằng chứng dùng kiểm tra idempotency.

**Câu 9.** FO-82 liên kết DL-82, mỗi chiếc 1kg. Khối lượng chuyến thay đổi thế nào? Nếu hợp đồng thật cho tính lại đúng biểu cước theo kg không đổi phụ phí, tiền cước trước phụ phí khác bao nhiêu?

**Câu 10.** ERP delivery vẫn 25, EWM ODO đã thành20 và hàng thực staging20; có được PGI không? Nếu GI25 đã post trước khi khách báo giảm thì biện pháp nào cần cân nhắc?

<details>
<summary>Đáp án tự đối chiếu</summary>

1. **A01 10, A02 40, tổng 50 chiếc** trong K01 sau GI50 của DL-81.
2. Sau pick25: **A02 15, staging25**, A01 vẫn10, **tổng vật lý 50** vì chưa GI DL-82.
3. **Trả 5 chiếc về A02**; sau hoàn trả **A02 20**, **staging20**, A01 10, tổng K01 vẫn 50.
4. Tổng GI **50 + 20 = 70**; tồn cuối **100 − 70 = 30 chiếc**. Theo vị trí **10 A01 +20 A02 =30**, staging về0.
5. RT-08 là **khách trả sau khi hàng đã giao 25** trong ca chính, có HU-RT08 và CM-08; nhánh này **khách giảm trước GI**, năm chiếc còn trong kho, nên chỉ dùng EWM put-back, không tạo chứng từ trả của khách hoặc giảm AR theo customer return.
6. Không có evidence put-back5; **bin A02 không tăng từ15 lên20**, staging có thể vẫn25, EWM/ERP picking không khớp target20. Việc chỉ cancel status không chứng minh hoàn trả vật lý hay bảo toàn vị trí.
7. Năm chiếc **được khách hủy hẳn hay hoãn giao sau**? Nếu hủy thì cần cập nhật sales order/open quantity theo quyền; nếu hoãn thì phải giữ/backorder đúng lịch. Không tự xóa nguồn cầu.
8. Double pick có thể biến 25→50 picked hoặc làm A02 giảm sai; double put-back có thể làm A02 20→25, staging20→15. Kiểm tra **WT number/item, source message/correlation ID, delivery reference, target confirmation/material movement, status và stock before/after**.
9. FO-82 **25kg→20kg**, giảm **5kg**. Theo 8.000 đồng/kg, chênh phần biến đổi **40.000 đồng**; tiền trước phụ phí nếu được tính lại **400.000→360.000**. Không mặc định tự thay hóa đơn VC-02 ca chính.
10. **Chưa được kết luận đủ điều kiện PGI** khi ERP/EWM thiếu đồng bộ; cần kiểm tra message/queue, policy change và target documents. Nếu **GI25 đã post**, phải đánh giá **reversal GI, hàng đã ra kho, vận tải, FI/CO và chứng từ tiếp nối**; không xử lý như put-back trước xuất.

</details>

## 12. Checklist nghiệm thu đảo picking trước xuất

- [ ] Dữ liệu dùng đúng **PRACTICE_CONTEXT thuong-mai, TM-08, nhánh thử riêng tại K01**; không lấy RT-08/CM-08 làm chứng từ của nhánh.
- [ ] Xác nhận yêu cầu khách và **DL-82 25→20**, xác định **SO-08 hủy hay hoãn 5 chiếc**.
- [ ] Chụp precondition: **DL-81 đã GI50**, A01 **10**, A02 **40** trước pick DL-82.
- [ ] WT gốc đã pick **25 từ HU-82/A02**, batch **L8**, GI DL-82 **chưa post**.
- [ ] Phân biệt **open WT**, **confirmed WT** và **PGI posted**, chọn đúng procedure hỗ trợ.
- [ ] Có movement/warehouse-task reference chứng minh **trả 5 từ staging về A02**, không chỉ sửa quantity trên màn hình.
- [ ] Sau put-back **A01 10 + A02 20 + staging20 =50**; không tăng/giảm tổng vật lý.
- [ ] HU, batch, storage type/bin và source/destination khớp với stock thực.
- [ ] Scanner gửi lặp pick25 và put-back5 **không tạo tác động lần hai**.
- [ ] EWM và ERP outbound delivery cùng quantity/status **20**, không còn WT dư hoặc stuck queue.
- [ ] Packing/loading/FO-82 phản ánh **20 chiếc, 20kg** nếu vận tải tiếp tục theo thay đổi.
- [ ] Chỉ post **PGI20** sau khi hoàn trả, đồng bộ và kiểm tra quyền; không có GI25 của nhánh.
- [ ] Sau PGI còn **A01 10 + A02 20 =30 chiếc**; staging0, tổng giao70.
- [ ] Chưa GI thì **không tự ghi COGS cho 5 chiếc put-back**; FI posting gắn với material document thực.
- [ ] Không nhầm 30 cuối nhánh này với **30 cuối ca chính gồm 5 HU-RT08**.
- [ ] Có evidence ERP/EWM, WT/WO, HU/bin, message, PGI/material document/FI, user, timestamp, defect và approval.

**Kết luận:** Khi khách giảm DL-82 từ **25 xuống 20 chiếc sau khi pick nhưng trước PGI**, nghiệp vụ đúng không phải “xóa đi năm chiếc” mà là **đưa năm chiếc có thật từ staging về đúng vị trí A02, khôi phục số liệu EWM, đồng bộ delivery và chỉ xuất 20 chiếc thực giao**. Trong nhánh TM-08, kết quả ròng là **A02 15→20**, staging **25→20**, rồi GI20 để kho K01 còn **30 chiếc (A01 10 + A02 20)**. Việc scanner gửi lặp không được nhân đôi giao dịch; **customer return RT-08 và credit memo CM-08 của ca chính không thuộc nhánh này**. Một quy trình EWM đạt yêu cầu phải giữ **stock, HU, WT, delivery, PGI và sổ kế toán** nhất quán ở từng mốc và còn nguyên dấu vết để đối soát.
