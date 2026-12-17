# Xác định phạm vi EWM nhúng hoặc phân tán, Transportation Management và điểm bàn giao với S/4HANA

## 1. Mục tiêu: ai quản lý kho, ai quản lý chuyến xe, ai ghi sổ?

Khi doanh nghiệp triển khai **SAP Extended Warehouse Management (EWM)** và **SAP Transportation Management (TM)** cùng **SAP S/4HANA**, vấn đề đầu tiên không phải chọn màn hình tạo warehouse task hay freight order. Cần xác định **ranh giới trách nhiệm và dữ liệu**: đơn hàng và kế toán của ai, vị trí/hàng trong kiện do ai quản lý, việc xếp chuyến thuộc đâu, thời điểm nào được coi là đã xuất thực tế và khi nào phải cập nhật chứng từ kho, doanh thu, giá vốn và công nợ trong hệ thống lõi.

Bài thuộc chương **Quản lý kho SAP EWM**, theo vai trò **SAP_FUNCTIONAL**: cấu hình và kiểm chứng nghiệp vụ tài chính, mua hàng, bán hàng, sản xuất, logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ. Chủ đề cụ thể là **xác định phạm vi EWM nhúng hoặc phân tán, Transportation Management và điểm bàn giao với S/4HANA**.

Kết thúc bài, người học có thể:

1. Giải thích khác nhau giữa **embedded EWM** và **decentralized EWM** về vị trí triển khai, tích hợp, vận hành và giám sát.
2. Phân biệt **EWM** quản lý warehouse execution, **TM** quản lý transport planning/execution/settlement, **S/4HANA core** quản lý nghiệp vụ gốc và hạch toán.
3. Lập **ma trận ownership** cho master data, inbound delivery, stock/HU/bin, warehouse task, outbound delivery, freight order, goods issue và FI/CO.
4. Vẽ các **điểm bàn giao** từ PO → nhận hàng → EWM putaway → tồn, từ SO → picking → xuất kho → billing, và từ delivery → TM freight order → vận chuyển → cước.
5. Phân tích tình huống `thuong-mai` với **TM01, K01, HH-08, HU-81/HU-82, DL-81/DL-82, FO-81/FO-82 và RT-08**.
6. Kiểm tra **số lượng, trạng thái, thời gian sự kiện, gửi lặp và chứng từ đến muộn** khi EWM/TM kết nối với hệ thống lõi.
7. Lập tiêu chí lựa chọn kiến trúc và kịch bản UAT theo khả năng triển khai thực tế.

> **Giới hạn:** tên ứng dụng, đối tượng giao tiếp và khả năng có trong embedded/decentralized EWM hay TM thay đổi theo phiên bản, hình thức triển khai SAP S/4HANA, phạm vi bản quyền và cấu hình. Ví dụ trong bài là **thiết kế chức năng đề xuất** dựa trên tình huống; không mặc định hệ thống của người học đã cài đủ EWM/TM hoặc dùng đúng một interface cụ thể.

## 2. Ba phạm vi trách nhiệm không nên gộp

### 2.1. S/4HANA core: nghiệp vụ gốc, tồn ở cấp quản trị và kế toán

Tùy hệ thống, S/4HANA lõi thường chịu trách nhiệm cho:

- **MM Purchasing:** purchase requisition, purchase order, điều kiện mua và invoice verification.
- **SD Sales:** sales order, pricing/credit checks, outbound delivery làm cơ sở thực hiện, billing và công nợ phải thu.
- **Inventory Management/Finance:** tồn kho ghi sổ theo plant/storage location/stock category thích hợp, goods movements liên quan, valuation, inventory G/L, giá vốn, thuế nếu có và FI/CO postings.
- **Business Partner / Material master:** thông tin đối tác, vật tư và dữ liệu cấp tổ chức cần các ứng dụng sử dụng.
- **Quyết định nghiệp vụ:** chặn tín dụng, chặn mua/thanh toán, mở kỳ hạch toán, phê duyệt và báo cáo tài chính.

**S/4HANA có thể bao gồm embedded EWM và embedded TM trong cùng môi trường triển khai**, nhưng chức năng quản lý kho sâu và vận tải vẫn cần được phân công trong mô hình thiết kế; “cùng một hệ thống” không có nghĩa mọi chứng từ EWM, TM, FI là một chứng từ duy nhất.

### 2.2. EWM: thực thi kho ở cấp chi tiết

EWM thường nắm **warehouse-specific master data và execution states** như:

- Warehouse number, storage types, storage sections, **storage bins**.
- **Handling Units (HU)**, đóng gói/đóng kiện, vị trí của HU và lô/batch.
- Inbound/outbound delivery trong phạm vi kho; các hoạt động **unloading, deconsolidation, putaway, picking, staging, packing, loading** tùy thiết kế.
- **Warehouse Tasks (WT)** và **Warehouse Orders (WO)**, RF/scanner, queue và exception codes.
- Physical inventory/counting, kiểm soát các task chưa hoàn thành, stock status theo cấp quản lý kho.
- Giám sát chênh lệch **hàng vật lý – trạng thái WT – trạng thái delivery – tồn đã post lên ERP**.

Trong SAP EWM, **xác nhận WT picking** có thể là bước nội bộ di chuyển hàng từ bin sang nơi lấy/xếp hàng, **chưa chắc đã là Goods Issue FI/MM**. Cần xác định **điểm PGI/goods issue thực tế** và interface cập nhật delivery/chứng từ vật tư tương ứng trước khi khẳng định stock G/L đã giảm.

### 2.3. TM: vận tải từ nhu cầu tới vận đơn/chuyến và cước

TM thường đảm nhận:

- Nguồn yêu cầu vận tải từ sales/purchase/stock transport/delivery theo giải pháp.
- **Freight Units (FU)** hoặc đối tượng nhu cầu vận tải tương đương khi được sử dụng.
- **Freight Orders (FO)**, resource/vehicle, carrier, tuyến, loading và time windows.
- Transportation planning, tendering/subcontracting, event tracking, departure/arrival và proof of delivery khi được cấu hình.
- Tính, đối chiếu và xử lý **freight charges/settlement** và giao tiếp với nghiệp vụ mua dịch vụ/vận chuyển, invoice và FI tùy thiết kế.

**Freight Order không phải Sales Order, không phải Outbound Delivery và không tự là FI accounting document.** Một FO có thể gom nhiều deliveries nếu xe đủ năng lực và ràng buộc cho phép; một delivery cũng có thể được bố trí trên nhiều chuyến tùy thiết kế. Điều này làm rõ tại sao phải có **bảng liên kết delivery ↔ freight unit/order ↔ loading ↔ goods issue ↔ settlement**, tránh nhân đôi số lượng hoặc cước.

## 3. Embedded EWM và decentralized EWM: tiêu chí chọn

### 3.1. Hai kiểu triển khai

| Tiêu chí | **Embedded EWM** | **Decentralized EWM** |
| --- | --- | --- |
| Vị trí vận hành | EWM chạy trong môi trường/instance S/4HANA theo kiến trúc embedded | EWM chạy trên hệ thống riêng tích hợp với một hoặc nhiều ERP/S/4HANA |
| Kho dữ liệu/chứng từ | Vẫn có đối tượng kho EWM chuyên biệt, nhưng giảm một số ranh giới hệ thống vật lý | Đối tượng EWM và ERP tồn tại ở hệ thống khác nhau, cần đồng bộ có kiểm soát |
| Tích hợp | Kết nối nội bộ và các cơ chế đồng bộ phù hợp; vẫn có status/workflow giao tiếp | Có ranh giới mạng, phiên bản và messages/queues/interfaces cần monitor/reprocess |
| Độ trễ và vận hành độc lập | Phụ thuộc availability và nhịp nâng cấp của landscape S/4HANA tích hợp | Có thể tách vòng đời vận hành, nhưng vẫn phụ thuộc giao tiếp với ERP |
| Số nguồn ERP | Phù hợp khi trọng tâm thống nhất với một hệ thống S/4HANA | Có thể phù hợp kho dùng chung cho nhiều nguồn ERP theo kiến trúc hỗ trợ |
| Tải kho và máy quét | Cần đo năng lực, peak scanning, RF workload trên landscape | Có lựa chọn tách tải vận hành warehouse khỏi ERP core |
| Nâng cấp và release | Cần xem tương thích release của S/4HANA và EWM đi kèm | Cần quản lý tương thích API/interface giữa hệ thống EWM và ERP |
| Theo dõi lỗi | Không mặc định không có interface/queue/status lag | Bắt buộc chuẩn bị vận hành retry, dead-letter/error handling và monitoring xuyên hệ thống |
| Bảo mật/phân quyền | Role cho warehouse, logistics và FI vẫn cần phân tách | Thêm quyền tích hợp, kỹ thuật kết nối, ID mapping và trách nhiệm vận hành riêng |
| Tổng chi phí/độ phức tạp | Có thể giảm số hệ thống quản trị nhưng cần kiểm tải và gói chức năng | Tăng chi phí tích hợp/vận hành nhưng có thể linh hoạt cho các mạng kho phức tạp |

**Decentralized không mặc nhiên tốt hơn cho kho lớn**, và **embedded không mặc nhiên chỉ dành cho kho nhỏ**. Quyết định cần dựa vào **network, số ERP nguồn, downtime tolerance, throughput, RF automation, WMS/3PL requirements, chức năng thực dùng, bản quyền và năng lực vận hành**.

SAP EWM có thể có các phạm vi chức năng/bản quyền khác nhau tùy product/edition. Không đưa ra quyết định từ tên “basic/advanced” nếu chưa kiểm tra cụ thể **deployment options, license entitlement, release compatibility và feature scope** trên hệ thống dự án.

### 3.2. Cần chốt “phân tán” theo ranh giới nào?

Một dự án có thể đồng thời có:

1. **S/4HANA core + embedded EWM** trong cùng instance;
2. **S/4HANA core + decentralized EWM** ở một hệ thống khác;
3. **EWM của kho thuê ngoài/3PL** cung cấp sự kiện qua interface, không nhất thiết là một hệ thống SAP EWM được doanh nghiệp sở hữu;
4. **TM embedded hoặc TM trên landscape riêng**, phụ thuộc phiên bản và kiến trúc.

Không đồng nhất **decentralized EWM** với **kho thuê ngoài**. Kho của doanh nghiệp tự vận hành có thể dùng EWM phân tán; kho 3PL có thể gửi file/EDI/API đến ERP mà không có EWM trong phạm vi dự án. Cũng không coi **TM** là một chế độ của EWM: TM giải quyết các bài toán vận tải và có thể tích hợp độc lập với loại EWM.

### 3.3. Bộ câu hỏi quyết định kiến trúc

1. Bao nhiêu **plants, storage locations, warehouses**, công ty và hệ thống ERP cần phục vụ?
2. Warehouse có **24/7**, scanner/RF, wave picking, HU, batch/serial, automation/MFS hay EWM-specific processes nào?
3. Khi kết nối ERP tạm lỗi, kho cần **tiếp tục làm được những thao tác nào** và những posting nào phải chờ đồng bộ?
4. Tổ chức có một đội vận hành chung ERP–EWM hay quản lý release và capacity độc lập?
5. Điểm **goods receipt/goods issue** nào phát sinh MM/FI và trách nhiệm xử lý khi ERP chưa nhận status?
6. TM quản lý planning từ order, từ delivery hay từ freight unit? **Ai tạo freight order, carrier tender, departure/arrival và freight settlement?**
7. Ai sở hữu master BP/material/warehouse/resource và **mapping** giữa các hệ thống?
8. Có cần xử lý **sự kiện đến trễ, được gửi lại, out-of-order** và xác nhận chính xác-once theo business key?
9. Các yêu cầu **traceability, kiểm toán, segregation of duties** và SLA đối chiếu là gì?

**Đầu ra của giai đoạn xác định phạm vi:** Architecture Decision Record (ADR) ghi lựa chọn, tính năng cần thiết, chủ dữ liệu, danh sách interfaces, monitoring, điều kiện retry, phương án lỗi và người phê duyệt.

## 4. Ma trận trách nhiệm: không đo một hành vi ở hai nơi rồi cộng

| Đối tượng/chức năng | Owner chức năng điển hình | Bên nhận và điểm bàn giao | Kiểm tra chống trùng |
| --- | --- | --- | --- |
| **BP customer/supplier/carrier** | S/4HANA master-data governance hoặc hệ thống master được chỉ định | EWM/TM dùng/mapping partner data | Một legal partner không phát sinh mã trùng do retransmit |
| **Material/batch/UoM** | Master source theo thiết kế, thường S/4HANA | EWM dùng material/batch và quy tắc kho | Quantity cùng base UoM, status/validity đúng |
| **Purchase Order** | S/4 MM | Dữ liệu đến logistics/đối tượng inbound tương ứng | Không GR từ cùng sự kiện hai lần |
| **Inbound Delivery** | Nguồn inbound theo thiết kế S/4/EWM | EWM receipt, putaway và status về ERP | Goods receipt quantity được ghi đúng 1 lần |
| **Bins/HUs/WT/WO** | EWM | RF/scanner, monitoring; có thể gửi thông tin liên quan lên core | Duplicate scanner confirm không giảm/tăng stock lần nữa |
| **Inventory quantity/value** | EWM chi tiết theo bin/HU; S/4 inventory và FI theo phạm vi account/valuation | EWM–ERP goods movement/status handoff | Quantity hai cấp khớp, FI chỉ post theo sự kiện hợp lệ |
| **Sales Order** | SD | Outbound Delivery/transport requirements | SO chưa phải PGI hay FI-AR |
| **Outbound Delivery** | S/4 SD/LE và EWM outbound delivery theo design | EWM picking/packing/loading/PGI status về ERP | Không lấy WT confirmation là một lần PGI cộng thêm |
| **Freight Unit / Freight Order** | TM | EWM/SD/3PL chia sẻ reference, lịch/điểm bốc dỡ | FO không tự tạo delivery/giảm hàng lần hai |
| **Carrier event/POD** | TM/Carrier/3PL theo rule | TM event tracking, customer service, billing nếu phụ thuộc | Time source and event ID, reprocess idempotent |
| **Freight charges/settlement** | TM và bộ phận mua dịch vụ/finance | Invoice/settlement, AP/FI theo kiến trúc | Không ghi cước qua hai nguồn hoặc hai lần phụ phí |
| **Customer billing / credit memo** | S/4 SD/FI | AR, revenue, tax/credit management | Không tạo invoice/credit note hai lần vì một EWM event |
| **Reconciliation and closing** | Finance + Warehouse + Logistics | Stock vs G/L, delivery vs FO, exception log | Phân biệt physical date, ERP receipt date, posting period |

**Owner là khuyến nghị cho thiết kế**, không phải tuyên bố một quy tắc SAP cố định. Ví dụ inbound delivery có thể được tạo theo những quy trình khác nhau; điều quyết định là **có một nguồn phát hành được kiểm soát** và liên kết đầy đủ giữa hai phía.

## 5. Các điểm bàn giao trong ba luồng cơ bản

### 5.1. Inbound: PO → giao hàng → nhận kho → FI

```mermaid
flowchart TD
    A["S/4 MM: PO / supply request"] --> B["Inbound delivery / thông tin giao dự kiến"]
    B --> C["EWM: inbound delivery, check HU/batch"]
    C --> D["EWM: unloading / goods receipt / putaway WT"]
    D --> E["EWM bin + HU stock, task confirmations"]
    D --> F["S/4 MM: goods movement / inventory theo integration"]
    F --> G["FI: stock/GR-IR hoặc account theo valuation"]
    A --> H["S/4 invoice verification"]
    F --> H
    H --> I["AP / GR-IR theo trạng thái và cấu hình"]
```

Đây là **luồng khái niệm**, không mặc định mọi bước phát sinh từ cùng một lệnh. Thời điểm S/4 được cập nhật goods receipt có thể phụ thuộc EWM inbound process và posting mode; **putaway confirmation không mặc định là một lần nhận hàng thứ hai**. Các chứng từ có thể ở cùng hoặc khác hệ thống, cần mapping ID/chứng từ.

**Handoff và bằng chứng:** expected inbound quantity → actual GR quantity → EWM HU/bin quantity → stock category → MM material document → FI valuation; invoice amount/GR-IR phải theo logic đã chấp thuận.

### 5.2. Outbound: SO → pick → PGI → billing

```mermaid
flowchart TD
    A["S/4 SD: Sales Order / credit/ATP"] --> B["S/4 Outbound Delivery / giao nhận"]
    B --> C["EWM Outbound Delivery"]
    C --> D["Warehouse Task / Warehouse Order / RF picking"]
    D --> E["Packing HU / staging / loading"]
    E --> F["Goods Issue được kích hoạt theo quy trình"]
    F --> G["S/4 Delivery: GI status và material/FI posting"]
    G --> H["SD Billing / FI-AR + revenue"]
    B --> T["TM freight requirement"]
    T --> U["Freight Unit → Freight Order"]
    U --> E
    U --> V["Carrier events / arrival / freight settlement"]
```

**Trọng tâm:** thao tác **pick** không tự là **hóa đơn**, và **freight order** không tự chứng minh hàng đã xuất. Billing thường cần trạng thái hợp lệ và quy tắc nghiệp vụ từ SD; thời điểm xuất, thời điểm ERP nhận message và thời điểm khách nhận có thể khác nhau.

### 5.3. Return: hàng trả → kho → tín dụng tài chính

- Return request / return delivery và kiểm tra chứng từ gốc thuộc luồng bán hàng được duyệt.
- EWM hoặc 3PL tiếp nhận **đúng hàng/lô/HU**, xác nhận actual quantity, quality/stock type và putaway.
- S/4 ghi nhận goods movement theo quy trình trả hàng, kiểm tra **đúng trạng thái** và tài khoản hàng tồn/giá vốn liên quan.
- **Credit memo** giảm AR theo điều kiện trả hàng, không mặc định chỉ vì yêu cầu `RT` được gửi tới API.
- Gửi lại **same return reference** phải idempotent: không tạo thêm HU, receipt, material document hoặc credit memo.

**Hàng trả lại không nhất thiết được nhập unrestricted ngay** trong mọi doanh nghiệp. Bài thực hành giả định hàng trả **đủ điều kiện bán**; vẫn phải ghi nguồn/kiểm tra quyết định và tách HU cho hàng trả.

## 6. Dữ liệu master và khóa tích hợp giữa EWM, TM, S/4HANA

### 6.1. Mô hình tổ chức

| Tầng | Cần xác định | Ví dụ áp dụng |
| --- | --- | --- |
| **Company code** | Đơn vị ghi sổ và các tài khoản FI liên quan | `TM01` trong bài tập |
| **Plant/storage location** | Mức Inventory Management quản lý stock/accounting | Xác định plant và sloc phục vụ `K01` theo cấu hình; **không tự suy mã** |
| **Warehouse number** | Phạm vi EWM quản lý bins, processes, resources | `K01` là tên kho nghiệp vụ, **không mặc định chính là SAP warehouse number** |
| **Storage types/bins** | Các vị trí chi tiết | `A01`, `A02` là vị trí trong case; phải mapping tới bin/storage type |
| **Handling Units** | Đơn vị kiện được gắn material, quantity, status | `HU-81`, `HU-82`, `HU-RT08` |
| **Material/batch** | Vật tư, batch, UoM, stock type và điều kiện bảo quản | `HH-08`, batch `L8`, đơn vị **chiếc** |
| **Sales/purchasing orgs** | Phạm vi đặt mua, bán hàng, BP và điều kiện | Mã tổ chức `M01` ở nhánh mua, không coi là warehouse |
| **TM planning org/carrier** | Đơn vị lập kế hoạch, carrier BP, vehicle/resource | `FO-81`, `FO-82` và `VC-02` theo case |
| **Integration identifiers** | ERP delivery ID ↔ EWM delivery ↔ freight unit/order ↔ HU/WT/message | Không dựa chỉ vào ngày hoặc tên material |

Với EWM phân tán, các mã đối tượng có thể **khác nhau giữa ERP và EWM** dù cùng một giao dịch. Cần bảng mapping và correlation keys; với embedded EWM cũng không bỏ qua việc phân biệt **ERP delivery item** và **EWM delivery item**.

### 6.2. Khóa truy vết và tính idempotent

Một thiết kế interface nên bảo toàn:

`Source system + event type + source business document + item + event/document version + quantity/UoM + event time + correlation ID`.

Đây là **mẫu khóa nghiệp vụ/đối chiếu**, không khẳng định khóa vật lý mọi interface SAP. Nếu cùng `DL-82/WT-pick` được scanner gửi lại với cùng **event ID/sequence**, không được trừ kho lần hai. Nếu cùng `RT-08` được gửi lại, không tạo thêm 5 chiếc hoặc thêm credit memo. Nếu có **corrected event** thật, phải có version/correction flow được duyệt; không dùng khóa duplicate để nuốt mọi điều chỉnh hợp lệ.

### 6.3. Hạn chế của tích hợp bất đồng bộ

**Sự kiện có thể đến sau sự kiện nghiệp vụ nhiều giờ.** Cần tách:

- **Physical event timestamp:** thực tế pick, load, depart, GR/PGI.
- **Document/posting date:** ngày ghi chứng từ kho và tác động hạch toán, theo chính sách.
- **ERP receive timestamp:** lúc hệ thống lõi nhận thông tin.
- **Carrier/customer arrival timestamp:** mốc đánh giá giao nhận.
- **Acknowledgment/processing status:** success, pending, failed, duplicate, retried.

Không tự đổi **ngày hàng rời kho** sang ngày ERP nhận file chỉ vì interface trễ, nhưng cũng không backdate tùy ý qua kỳ khóa. Ngày hạch toán phải tuân thủ **posting controls, audit rules và ngoại lệ cuối kỳ**.

## 7. Tình huống `thuong-mai`: phạm vi kho và vận tải

### 7.1. Bối cảnh giả lập

Nguồn thực hành `thuong-mai` là tình huống **TM-08**, công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam. **Chốt sổ 23:59 ngày 30/06/2026**. Sản phẩm **HH-08**, đơn vị **chiếc**, batch **L8**; ca chính bỏ qua thuế, chiết khấu và chênh lệch tỷ giá. Hàng khách trả **đủ điều kiện bán**.

Những điểm chính phục vụ việc xác định EWM/TM/S/4 handoff:

| Document/event | Thời điểm | Quantity/giá trị nguồn | Vai trò cần thiết kế |
| --- | --- | --- | --- |
| `PO-08` | 02/06 | Mua 100 chiếc HH-08 | S/4 MM PO |
| `GR-81` và `IV-81` | 04/06 | Nhận **60 chiếc**, invoice **6.000.000 đồng** | EWM receipt/putaway ↔ MM GR ↔ AP |
| `GR-82` và `IV-82` | 07/06 | Nhận **40 chiếc**, invoice **4.000.000 đồng** | Tiếp nhận remaining PO sau phê duyệt |
| `SO-08` | 09/06 | Bán chịu **75 chiếc**, giá **160.000 đồng/chiếc** | S/4 SD order/credit/process |
| `DL-81` | 10/06 | Giao **50 chiếc** từ `A01` | EWM pick/PGI; TM `FO-81` |
| `DL-82` | 11/06 | Giao **25 chiếc** từ `A02` | EWM pick/PGI; TM `FO-82` |
| `AR-08` | 12/06 **08:00** | Hóa đơn **12.000.000 đồng** cho 75 chiếc | S/4 SD/FI billing |
| `RT-08`/`CM-08` | 12/06 **10:00** | Khách trả **5 chiếc**, giảm AR **800.000 đồng** | EWM return receipt ↔ SD credit memo |
| `IN-08` | 15/06 | Cước **mua** **1.000.000 đồng** | MM/Finance landed cost theo chính sách |
| `RC-08` | 20/06 | Thu khách **8.000.000 đồng** | FI-AR clearing; không phải EWM/TM task |
| `VC-02` | Trong nhánh vận tải | Hóa đơn cước **giao khách** theo case | TM freight settlement/AP, không vào giá nhập |

**Không suy rằng công ty đã có SAP EWM và TM thực tế.** Đây là bài để vạch ranh giới khi triển khai; các mã `HU`, `FO`, `DL` là định danh bài tập. Các nhánh mua, tín dụng, thanh toán, nội bộ và vốn lưu động trong case chỉ dùng làm **điều kiện biên khi cần**, không cộng bừa tất cả số liệu hoặc biến thể vào một luồng kho.

### 7.2. Bài tập phân định trách nhiệm

Hãy tự phân công cho mỗi sự kiện:

1. **Ai tạo kế hoạch/nghĩa vụ?** PO, SO và delivery;
2. **Ai thực hiện dịch chuyển vật lý?** HU putaway, WT pick, warehouse GI;
3. **Ai gán xe, chuyến, carrier, giờ giao?** FO và transport execution;
4. **Ai tạo G/L, AR/AP, COGS và settlement?** Goods movement, billing, invoice;
5. **Ai nhận message và xử lý retry?** Đầu hệ thống phát/nhận theo thiết kế;
6. **Trường hợp nào không được ghi thành lần giao, lần pick hoặc lần giảm công nợ thứ hai?**

Sau đó dùng phần đáp án trong các mục tiếp theo để đối chiếu.

## 8. Inbound: GR-81, GR-82 và điểm bàn giao MM–EWM

### 8.1. Đề bài nhận hàng

`PO-08` có **100 chiếc HH-08**, giá mua ban đầu **100.000 đồng/chiếc**, tổng **10.000.000 đồng**. Đợt nhận:

- **04/06:** `GR-81` nhận **60 chiếc**, batch **L8**, vào **HU-81**, vị trí **A01**; `IV-81` **6.000.000 đồng**, chưa trả.
- **07/06:** `GR-82` nhận **40 chiếc**, **cùng batch L8**, vào **HU-82**, vị trí **A02**; `IV-82` **4.000.000 đồng**.
- Sau ngày **05/06**, hồ sơ NCC-08 bị hạn chế **mua mới** tại tổ chức `M01` do yêu cầu thay đổi tài khoản; **phê duyệt tiếp tục 40 chiếc còn mở của PO-08** không tự mở quyền đặt PO mới.

Phải kiểm xem **kho có thể nhận 40 chiếc còn mở** qua đúng PO/inbound delivery sau phê duyệt, trong khi **mua mới 10 chiếc** từ NCC-08 vẫn bị chặn theo chính sách ca. Đây là giao điểm giữa kiểm soát BP/MM và warehouse execution; EWM không có quyền bỏ qua rule mua mới của core.

### 8.2. Tự đối chiếu

| Kiểm tra | Expected |
| --- | --- |
| PO quantity | **100 chiếc** |
| GR-81 | **60 chiếc**, `HU-81/A01`, batch `L8` |
| PO remaining sau GR-81 | **40 chiếc** |
| GR-82 | **40 chiếc**, `HU-82/A02`, batch `L8` |
| Tổng nhận | **100 chiếc** |
| PO remaining sau GR-82 | **0 chiếc** theo giả định không có return nguồn |
| Tổng invoice NCC-08 | **6.000.000 + 4.000.000 = 10.000.000 đồng** |
| Source-to-target | 60 + 40 trên EWM delivery/stock phải đối chiếu với MM GR và AP invoice theo từng item |

**Không tự xem một HU đã vào bin là hai lần nhận hàng:** receipt vào EWM và putaway transfer là những trạng thái/di chuyển trong chuỗi, có thể cùng liên quan một lô đã được ghi ERP một lần. Với decentralized EWM, nếu ERP chưa nhận GI/GR message, cần status **pending** và queue reconciliation, không tự nhập một GR thủ công không có rule.

## 9. Outbound: từ SO-08 tới picking, PGI và billing

### 9.1. Các bước thực thi kho

Đơn `SO-08` bán **75 chiếc HH-08** cho **KH-08**. Theo tình huống:

- `DL-81` giao **50 chiếc** từ vị trí `A01` (HU-81) ngày **10/06**.
- `DL-82` giao **25 chiếc** từ vị trí `A02` (HU-82) ngày **11/06**.
- Khi scanner xác nhận `DL-82`, cùng **tác vụ pick 25 chiếc** được gửi lại; **không trừ thêm 25 lần nữa**.
- `AR-08` được lập lúc **08:00 ngày 12/06**, **một hóa đơn** cho cả hai lần giao: `75 × 160.000 = 12.000.000 đồng`.

Nếu warehouse và ERP là hai hệ thống khác nhau, mỗi **EWM WT confirmation** cần có reference. Việc nhận lại cùng confirmation là **duplicate**, không phải lượng pick/goods issue mới. Trong embedded EWM vẫn cần kiểm soát scanner event tương tự.

### 9.2. Đối chiếu tồn trước và sau return

Tại thời điểm sau hai lần xuất trước hàng trả:

`100 nhận − 50 DL-81 − 25 DL-82 = 25 chiếc`.

Theo nguồn, hàng còn:

- **HU-81/A01:** `60 − 50 = 10 chiếc`;
- **HU-82/A02:** `40 − 25 = 15 chiếc`;
- **Tổng:** `10 + 15 = 25 chiếc`.

Khi nhận **5 chiếc RT-08**:

`25 + 5 = 30 chiếc`.

Hàng trả được đặt trong **HU-RT08 tại A02** và theo giả định **đủ điều kiện bán**. Cấu trúc cuối:

| Warehouse bin | HU | Batch | Quantity | Ý nghĩa |
| --- | --- | --- | ---: | --- |
| `A01` | **HU-81** | L8 | **10 chiếc** | Hàng từ GR-81 còn lại |
| `A02` | **HU-82** | L8 | **15 chiếc** | Hàng từ GR-82 còn lại |
| `A02` | **HU-RT08** | L8 | **5 chiếc** | Hàng khách trả, HU riêng |
| **Tổng** | | | **30 chiếc** | `100 − 75 + 5` |

**Không gộp HU-RT08 vào HU-82 bằng cách xóa thông tin nguồn** chỉ vì cùng bin/batch. Cần giữ traceability của hàng trả và document reference, dù stock cuối đủ điều kiện bán theo điều kiện bài.

### 9.3. Vì sao pick/pack/load không đồng nghĩa kế toán đã ghi GI?

Một chuỗi có thể gồm **WT pick 25**, **confirm**, **staging**, **loading**, **goods issue**, rồi **ERP delivery status cập nhật**. Nếu chỉ WT đã confirm nhưng PGI chưa thành công hoặc message chưa đến S/4HANA, hai hệ thống có thể thấy trạng thái khác nhau tại một thời điểm. Cần đối chiếu:

`EWM picked quantity → EWM shipped/PGI quantity → S/4HANA delivery GI quantity → inventory movement/COGS → SD billed quantity`.

Ở ca chính, phải bảo đảm **GI thực tế chỉ 75 chiếc** trước return; **return 5** ghi qua quy trình nhận hàng riêng và credit memo, không ghi một GI âm tùy tiện để sửa tổng.

### 9.4. Ba negative tests độc lập về kho

Nguồn `thuong-mai` quy định **đặt lại dữ liệu sau mỗi phép thử**:

1. **Tách HU-82** khi còn **40 chiếc** thành **35 chiếc đạt + 5 chiếc chờ kiểm**: tổng vật lý **40**, nhưng số **khả dụng** khác tùy stock type/QM. Không trừ 5 chiếc khỏi tồn vật lý hoặc coi là đã giao.
2. Yêu cầu pick **25 chiếc**, thực tế chỉ lấy được **23**: giữ **2 chiếc còn mở**, không tự xác nhận đủ 25 hoặc tạo GI 25 nếu hàng thực tế thiếu.
3. Đã pick **25 chiếc** nhưng khách giảm trước xuất còn **20**: **trả 5 chiếc về A02** qua warehouse task/exception hợp lệ rồi chỉ xuất theo quantity đã duyệt. Không đếm 5 này là **return của khách RT-08**.

Các ca này **không cộng dồn với tồn cuối 30 của ca chính**. Chúng dùng để kiểm EWM exception handling, warehouse tasks, stock type và cơ chế sửa kế hoạch khi giao chưa hoàn thành.

## 10. Return RT-08: EWM, SD và FI phải đóng đúng một vòng

### 10.1. Dữ kiện khách trả

Ngày **12/06/2026**:

- `AR-08` lập lúc **08:00** cho 75 chiếc, **12.000.000 đồng**.
- `RT-08` đến lúc **10:00**, trả **5 chiếc** thuộc batch **L8**, lấy từ `DL-82`.
- Kho nhận lại vào **HU-RT08/A02**.
- `CM-08` giảm phải thu **5 × 160.000 = 800.000 đồng**.
- `RT-08` được gửi lại với **cùng mã**; không được ghi receipt hay credit lần hai.

### 10.2. Đối chiếu ba tầng

| Tầng | Sau RT-08 lần đầu | Khi RT-08 gửi lại |
| --- | --- | --- |
| **Kho EWM** | Thêm **5 chiếc** trong **HU-RT08** | **Không thêm** HU/stock mới |
| **MM / inventory** | Return movement theo quy trình, quantity ròng còn **30 chiếc** | Không thêm movement |
| **SD / FI-AR** | Credit memo **800.000 đồng** một lần | Không tạo CM thứ hai |
| **Chứng từ tham chiếu** | `DL-82 → RT-08 → HU-RT08 → CM-08` | Giữ cùng chuỗi và trạng thái đã xử lý |

**Net delivered/sold quantity = 75 − 5 = 70 chiếc.** Doanh thu thuần trong bài, khi bỏ thuế và chiết khấu, là `12.000.000 − 800.000 = 11.200.000 đồng`. Đây là **đối chiếu SD/FI sau một return hợp lệ**, không phải sản lượng warehouse tasks; một return receipt và một credit memo có thể thuộc các thời điểm và bút toán riêng, do đó cần so document references chứ không tạo amount bù thủ công.

Nếu return bị chặn kiểm tra trong dự án thực, EWM cần ghi đúng stock type; ca này giả định hàng đủ điều kiện bán, **không suy áp dụng cho mọi hàng khách trả**.

## 11. TM: freight orders, capacity và thời điểm giao

### 11.1. Dữ liệu vận tải của tình huống

Mỗi chiếc **HH-08 nặng 1 kg**. Xe chở tối đa **50 kg**. Nhu cầu giao trong ca chính chia hai chuyến:

| Freight Order | Delivery | Ngày vận chuyển | Load | Vehicle cap | Đánh giá |
| --- | --- | --- | ---: | ---: | --- |
| **FO-81** | `DL-81` | **10/06** | **50 kg** | **50 kg** | Đúng capacity, đầy tải |
| **FO-82** | `DL-82` | **11/06** | **25 kg** | **50 kg** | Đúng capacity, không đầy tải |

**Không thể ghép cả 75 kg** lên một xe 50 kg trong cùng một chuyến. Để đánh giá một phương án gom chuyến khác, TM cần biết **điểm nhận/giao, time windows, material restrictions và carrier availability**; không chỉ cộng weight.

### 11.2. Phân biệt lịch ban đầu, lịch được duyệt và thời gian thực tế

| FO | Xuất kho thực tế | Hẹn ban đầu | Hẹn đã duyệt | Khách nhận thực tế | ERP nhận phiếu xuất |
| --- | --- | --- | --- | --- | --- |
| **FO-81** | 10/06 **08:00** | 10/06 **10:00** | 10/06 **10:00** | 10/06 **09:50** | 10/06 **08:05** |
| **FO-82** | 11/06 **08:30** | 10/06 **11:00** | 11/06 **11:00** | 11/06 **11:20** | 12/06 **07:30** |

Nguồn cho biết khách đã phê duyệt dời lịch của **FO-82 lúc 09:00 ngày 10/06**.

Định nghĩa **lateness theo lịch đã duyệt gần nhất**:

`Arrival lateness = Actual customer receipt time − Latest approved appointment time`.

- FO-81: `09:50 − 10:00 = −10 phút`: **sớm 10 phút**.
- FO-82: `11/06 11:20 − 11/06 11:00 = +20 phút`: **trễ 20 phút theo lịch mới**.
- Nếu so lịch **ban đầu** của FO-82: `11/06 11:20 − 10/06 11:00 = 24 giờ 20 phút`.
- Độ trễ ERP ghi nhận phiếu xuất `DL-82` từ kho thuê ngoài: `12/06 07:30 − 11/06 08:30 = 23 giờ`.

**23 giờ là độ trễ thông tin kho → ERP**, không phải độ trễ giao khách. Nếu dashboard TM lấy timestamp ERP nhận file thay cho arrival event, chỉ số giao hàng sẽ sai nghiêm trọng.

### 11.3. Điểm bàn giao EWM ↔ TM ↔ S/4HANA theo hai chuyến

| Điểm | EWM/3PL cung cấp | TM xử lý | S/4HANA core xử lý |
| --- | --- | --- | --- |
| **Trước pick** | Warehouse availability, khả năng chuẩn bị HU | Xếp FO, xe 50 kg, appointment | SO/delivery còn mở, credit status |
| **Pick/packing** | WT, quantity thực pick, HU và bin | Nhận planned/confirmed load phù hợp | Cập nhật tham chiếu delivery theo integration |
| **Loading/departure** | Xác nhận hàng lên xe, thực tế rời kho, event time | Theo dõi FO load/departure | GI status và material/FI postings theo quy trình |
| **Khách nhận** | Không tự suy từ WT | Arrival/POD event, độ trễ theo lịch duyệt | Customer service/billing tùy quy tắc |
| **Invoice cước** | Không cộng cước vào kho nếu là delivery freight | Tính/đối chiếu carrier charges và settlement | AP/chi phí bán hàng qua interface được phê duyệt |

FO-82 có phiếu xuất đến ERP **ngày 12/06**, nhưng **xuất vật lý ngày 11/06**. Phải giữ reference `DL-82/FO-82` và event timestamp thật; không sinh FO mới ngày 12/06 chỉ vì nhận message muộn.

### 11.4. Điểm cần xác nhận về cước vận tải trong nguồn thực hành

Dữ kiện vận tải ghi:

- Công thức: **200.000 đồng/chuyến + 8.000 đồng/kg thực giao + phụ phí 50.000 đồng một lần**.
- FO-81 **50 kg**: `200.000 + 50 × 8.000 = 600.000 đồng` **trước phụ phí**.
- FO-82 **25 kg**: `200.000 + 25 × 8.000 = 400.000 đồng` **trước phụ phí**.
- Bài nguồn nêu **VC-02 yêu cầu 1.150.000 đồng**, và **chỉ chấp nhận 1.100.000 đồng sau điều chỉnh**.

**Có chênh lệch nội tại cần xác minh:** theo đúng công thức được mô tả, tổng hai chuyến trước phụ phí là **1.000.000 đồng**, cộng **một** phụ phí 50.000 thành **1.050.000 đồng**, **không phải 1.100.000 đồng**. Vì bài tập không cung cấp một thành phần thêm **50.000 đồng** để giải thích mức chấp nhận 1.100.000, **không tự tạo một loại cước mới**, không sửa dữ liệu thực hành, và **không dùng phép tính này như một expected UAT đã xác nhận** cho freight settlement. Cần business owner xác nhận lại biểu cước, số lần phụ phí và giá trị hóa đơn/phê duyệt. Vẫn giữ nguyên con số **1.100.000 đồng** là **giá trị được mô tả đã chấp nhận trong tình huống**, chờ giải thích của người duyệt.

Bài cũng ghi **cước mua `IN-08` của VC-01 là 1.000.000 đồng** và **cước giao khách VC-02 thuộc chi phí bán hàng**. Hai khoản **khác bản chất**: cước mua có thể được phân bổ cho hàng mua theo chính sách của case, còn cước giao khách **không cộng vào giá nhập HH-08**. TM settlement chỉ là nguồn phát sinh/đối chiếu cước vận tải theo thiết kế, không phải quyền tự sửa bút toán costing.

### 11.5. Negative test về tải xe — nhánh độc lập

Tình huống có bài thử **hai đơn độc lập cùng tuyến**, tải **30 kg** và **25 kg**, tổng **55 kg**. Một xe tối đa 50 kg nên:

`30 + 25 = 55 kg > 50 kg`, **vượt 5 kg**.

Nếu carrier **từ chối chuyến thứ hai**, phải giữ **25 kg chờ phân công** và cập nhật dự kiến, không ghi chúng là đã giao. Đây là nhánh thử riêng, **không ghi thêm 30+25 kg vào 75 kg của FO-81/FO-82** trong ca chính. Không suy rằng hai orders có thể tự động gom chỉ vì cùng tuyến.

## 12. Xử lý messages trễ, gửi lặp và đối chiếu thời điểm

### 12.1. Kịch bản DL-82 nhận muộn

**Timeline có kiểm soát:**

```text
11/06 08:30  DL-82 xuất vật lý 25 chiếc, FO-82 khởi hành.
11/06 11:20  Khách nhận FO-82 (hẹn đã duyệt 11:00).
12/06 07:30  ERP mới nhận phiếu xuất DL-82 từ kho thuê ngoài.
12/06 08:00  AR-08 được lập cho tổng hai chuyến DL-81/DL-82.
12/06 10:00  RT-08 được nhận và xử lý trả 5 chiếc.
```

**Điều kiện kiểm chứng:**

1. Delivery `DL-82` có **physical ship date 11/06**, **ERP receive date 12/06**; hai ngày không được nhập nhằng.
2. ERP nhận message phải liên kết **đúng `DL-82`**; không tạo **delivery/PGI/FO** thứ hai.
3. Trạng thái GI/cost phải phù hợp chính sách posting đã duyệt và kỳ mở; cần giải quyết trường hợp posting date khác event date có kiểm soát.
4. Tại **08:00 ngày 12/06**, hóa đơn `AR-08` căn cứ **cả hai deliveries** đã được công nhận hợp lệ.
5. Lúc **10:00**, `RT-08` được nhận và xử lý **sau hóa đơn**, tạo một credit memo đúng reference.

Một số luồng 3PL dùng file/EDI/API chứ **không phải decentralized SAP EWM**. Trong mọi trường hợp, cần thiết kế **business event ID, sequence, acknowledgment, error/retry và reconciliation**; điều quan trọng là **không mất hoặc nhân đôi giao dịch khi message tới sau**.

### 12.2. Tách ba loại “trễ”

| Loại | Mốc so | Ví dụ trong case |
| --- | --- | --- |
| **Trễ giao khách** | Khách nhận − lịch đã duyệt gần nhất | FO-82 **+20 phút** |
| **Chênh lịch gốc** | Khách nhận − lịch ban đầu | FO-82 **+24 giờ 20 phút** |
| **Độ trễ message kho** | ERP nhận phiếu xuất − xuất vật lý | DL-82 **23 giờ** |

Ba chỉ số này khác nhau về **mục đích kinh doanh và người chịu trách nhiệm**. Không dùng độ trễ ghi nhận ERP để phạt carrier theo SLA giao khách, trừ khi hợp đồng quy định một KPI như vậy và dữ liệu được chứng minh.

### 12.3. Gửi lặp không phải giao dịch mới

- Scanner gửi lại cùng WT pick **25 chiếc của DL-82** → quantity vẫn là **25**, không thành 50.
- API gửi lại **RT-08** → return vẫn là **5 chiếc**, CM vẫn **800.000 đồng một lần**.
- Kho thuê ngoài gửi lại thông tin **DL-82/FO-82** ngày 12/06 → không thêm chuyến, không tăng GI.
- Carrier gửi lại một event arrival/POD → không tính đó là lần nhận thứ hai hoặc thay đổi appointment được duyệt.

**Retry mechanics** phải được thiết kế theo channel đang dùng, như message queues/interfaces/services/IDs. Khi có lỗi truyền, **reprocess chính event với cùng key** và xác nhận downstream status; không tạo một chứng từ mới để “chữa” lỗi. Nếu event sửa thật được gửi, cần version/adjustment rõ ràng thay vì chặn luôn.

## 13. Reconciliation: từ HU và WT đến lượng tồn, SD và FI

### 13.1. So lượng kho theo bốn cấp

| Cấp | Dữ liệu ca chính | Giá trị |
| --- | --- | ---: |
| **Nhập nhận EWM/ERP** | GR-81 60 + GR-82 40 | **100 chiếc** |
| **Hàng xuất** | DL-81 50 + DL-82 25 | **75 chiếc** |
| **Hàng trả** | RT-08 vào HU-RT08 | **5 chiếc** |
| **Tồn ròng** | `100 − 75 + 5` | **30 chiếc** |

Số theo HU/bin: **10 HU-81/A01 + 15 HU-82/A02 + 5 HU-RT08/A02 = 30**. Không tính các **WT internal transfers** như nguồn tăng giảm thêm của tổng tồn kho.

Nếu số EWM cuối **30** nhưng ERP Inventory Management chỉ **25**, một khả năng là **return receipt 5 chưa được post/đồng bộ**; nếu ERP là **55**, có khả năng pick/PGI duplicate 25 hoặc correction chưa giải thích. Đây chỉ là **giả thuyết**: phải truy material documents, stock types và các message statuses mới xác nhận nguyên nhân.

### 13.2. Liên hệ số lượng và giá trị ghi sổ

Tình huống quy định:

- Giá mua ban đầu **100.000 đồng/chiếc**.
- Cước **mua** `IN-08 = 1.000.000 đồng` phân bổ đều cho **100 chiếc**, gồm hàng đã bán.
- Đơn giá vốn theo giả định: `100.000 + 1.000.000/100 = 110.000 đồng/chiếc`.
- Tồn cuối **30 chiếc × 110.000 = 3.300.000 đồng**.
- Giá vốn ròng **70 chiếc × 110.000 = 7.700.000 đồng**.
- Doanh thu thuần **11.200.000 đồng**.
- Lãi gộp **11.200.000 − 7.700.000 = 3.500.000 đồng**.

Đây là **cách tính giá đơn giản được tình huống phê duyệt**. Trong SAP, inventory valuation và purchase freight allocation phụ thuộc price control, Material Ledger, account determination và chính sách phân bổ chi phí. **Không coi EWM warehouse task là nơi tự quyết giá vốn**. EWM xác nhận hiện vật; FI/MM/CO xác nhận giá trị và tài khoản.

Theo case, cước **giao** khách của VC-02 được ghi **chi phí bán hàng riêng**, không cộng vào **110.000 đồng/chiếc**. Số cước chấp nhận **1.100.000 đồng** là tham chiếu của case nhưng **cần làm rõ sai khác với công thức cước** ở mục 11.4 trước khi nghiệm thu tính cước tự động. Không điều chỉnh giá vốn 7.700.000 chỉ để hợp thức hóa một hóa đơn vận tải.

### 13.3. Báo cáo đối chiếu đề xuất

Nên có một **bridge** theo:

`Source reference → EWM document/WT/HU → ERP delivery/material document → TM FO/event → SD billing/credit memo → FI G/L / AP / AR`.

| Kiểm tra | Nguồn đối chiếu | Khi không khớp |
| --- | --- | --- |
| GR quantity | EWM inbound → MM material document | Xem duplicate/failed GR, stock type |
| Bin/HU stock | HU inventory → warehouse stock | Xem WT mở, bin transfer, batch/HU status |
| PGI quantity | EWM outbound status → S/4 delivery GI | Xem WT chưa confirm, message pending, PGI duplicate |
| FO load | TM FO planned/actual load ↔ delivery | Xem load 50/25 và weight/UoM |
| Arrival SLA | TM/Carrier event ↔ appointment approved | Xem giờ khách nhận; không dùng ERP receive time |
| Returns | RT-08/HU-RT08 → return goods movement → CM-08 | Xem tham chiếu và idempotency |
| Inventory value | MM stock value ↔ FI inventory G/L | Xem landed cost allocation, valuation và posting period |
| COGS and revenue | GI, Billing, CM → FI | Xem quantity 70 net, amount và reversal |
| Freight cost | FO/charge calculation → approved invoice/AP | Xem exception giá, phí một lần, currency |
| Open issues | Queues/jobs/monitor logs | Owner, retry key, root cause, SLA |

## 14. Chọn kiến trúc qua kịch bản TM-08

### 14.1. Phương án A: embedded EWM trong S/4HANA

Phương án có thể phù hợp khi doanh nghiệp muốn vận hành **một hệ thống trung tâm S/4HANA** cho TM01/K01 và EWM warehouse tasks, với yêu cầu số kho, HU và picking trong phạm vi chức năng/công suất được hỗ trợ.

Cần kiểm:

- Mapping ERP **plant/storage location** với warehouse number và bins **A01/A02**.
- Material `HH-08`, batch `L8`, HU master và scanner transactions.
- Inbound `GR-81/82` → HU putaway; outbound `DL-81/82` → WT/PGI.
- TM planning có dùng embedded TM hay hệ thống riêng; FO-81/82 vẫn là đối tượng vận tải.
- Kết nối với kho thuê ngoài (nếu có) qua interface; **embedded EWM không loại bỏ độ trễ của nguồn 3PL bên ngoài**.
- Năng lực peak throughput/availability và thời gian khóa hệ thống khi ERP bảo trì.

**Không tuyên bố embedded loại bỏ mọi retry/status consistency problem.** Các thao tác RF, queues, events và PGI/billing vẫn cần nghiệp vụ chặn trùng, kiểm status và audit.

### 14.2. Phương án B: decentralized EWM kết nối S/4HANA

Phương án có thể phù hợp nếu K01 cần môi trường vận hành kho riêng, có nhiều ERP nguồn, yêu cầu kho không phụ thuộc toàn bộ vào nhịp nâng cấp của core, hoặc cần tách tải. Khi đó:

- S/4 phát các yêu cầu delivery hợp lệ sang EWM theo interface được hỗ trợ.
- EWM sở hữu bins, HUs, picking, putaway; đẩy confirmations/GI/GR status về S/4 theo rule.
- Có monitoring cho **message pending, error, retry, reprocessing, order-of-events**, mapping object IDs.
- TM có thể tích hợp với S/4 core hoặc hệ thống riêng; cần thiết kế luồng FO/load/events với EWM/3PL.
- Khi mạng mất kết nối, phải ghi rõ **hoạt động kho nào được tiếp tục**, nghiệp vụ nào không được post vào FI khi ERP chưa nhận, và cách phục hồi để không double count.

**Decentralized không có nghĩa tự ý tạo hóa đơn hoặc quyết định posting period ngoài quy tắc ERP.**

### 14.3. Phương án C: 3PL gửi chứng từ về S/4HANA

Vì `DL-82` trong ca được mô tả là **phiếu xuất của kho thuê ngoài gửi tới ERP trễ 23 giờ**, cần xem đây là một ranh giới **external warehouse interface** bất kể phương án EWM tại K01 là embedded hay decentralized. Một 3PL có thể dùng hệ thống riêng, không nằm trong quyền kiểm soát EWM của doanh nghiệp.

Các yêu cầu then chốt:

- Hợp đồng sự kiện: outbound reference, quantity, HU/batch nếu có, time event, version, người gửi.
- Giữ **physical ship 11/06 08:30** và **received 12/06 07:30**.
- Có cơ chế **idempotency** trên `DL-82`, tránh tạo thêm 25 chiếc xuất và FO thứ hai.
- Đảm bảo `AR-08 12/06 08:00` chỉ được phát sau khi hai deliveries đã đáp ứng điều kiện billing.
- Có kênh đối soát khi file đến ngoài thứ tự hoặc thiếu event.

Một bài thiết kế scope có thể kết luận **hybrid landscape**: embedded EWM cho một kho, 3PL interface cho kho khác và TM planning tập trung. Phải phân loại theo **từng warehouse và event handoff**, không dùng một nhãn EWM duy nhất cho toàn bộ doanh nghiệp.

## 15. UAT: điểm bàn giao, trách nhiệm và sai lệch

| ID | Dữ liệu/điều kiện thử | Kết quả kỳ vọng |
| --- | --- | --- |
| **T01 — Landscape** | Chọn embedded hoặc decentralized cho K01 | Có ADR, warehouse scope và owner, không suy từ tên kho |
| **T02 — S/4 master → EWM** | Material HH-08, batch L8, UoM chiếc | Mapping thành công, đúng plant/sloc/warehouse |
| **T03 — HU/bin master** | HU-81, HU-82, A01, A02 | Xác định đúng đối tượng EWM, không coi bin là G/L account |
| **T04 — PO-08** | Mua 100 chiếc ngày 02/06 | S/4 MM PO là nguồn; EWM xử lý warehouse execution |
| **T05 — Inbound GR-81** | 60 chiếc ngày 04/06 | EWM/ERP GR đúng một lần, HU-81/A01 60 |
| **T06 — Inbound GR-82** | 40 chiếc ngày 07/06 | HU-82/A02 40, batch L8, tổng GR 100 |
| **T07 — Mua mới bị block** | NCC-08 bị chặn mua mới 05/06, PO cũ còn 40 | Không tạo PO mới 10; chỉ xử lý remaining PO theo approval |
| **T08 — Inbound invoice** | IV-81 6m, IV-82 4m | Tổng AP 10m trước payment theo nguồn, không do EWM WT tạo |
| **T09 — Outbound delivery 81** | Pick/PGI 50 từ A01 | HU-81 còn 10, đúng DL-81 và FO-81 |
| **T10 — Outbound delivery 82** | Pick/PGI 25 từ A02 | HU-82 còn 15, đúng DL-82 và FO-82 |
| **T11 — Duplicate scanner** | Gửi lại same pick WT cho DL-82 | Không GI/giảm stock thêm 25 |
| **T12 — Status sequencing** | Picked nhưng chưa PGI | Không mặc định billing/COGS đã post từ WT |
| **T13 — Billing** | AR-08 12/06 08:00 | Một invoice 12m cho tổng 75, có đúng delivery references |
| **T14 — Return RT-08** | Nhận 5 chiếc lô L8 từ DL-82 | HU-RT08/A02 5, tổng stock cuối 30 |
| **T15 — Return duplicate** | Gửi lại RT-08 cùng reference | Không thêm HU, stock hay credit memo |
| **T16 — Credit memo** | CM-08 800k | AR giảm một lần; net sold 70, net revenue 11.2m |
| **T17 — Stock reconciliation** | 100 GR – 75 PGI + 5 return | Tồn 30: A01 10; A02 15+5 |
| **T18 — HU partial/QM** | Nhánh độc lập HU-82 35 đạt/5 chờ | Physical 40; stock eligibility theo QM, không cộng ca chính |
| **T19 — Partial pick** | Nhánh độc lập pick 23/25 | 2 open, không auto PGI 25 |
| **T20 — Pick reduction** | Nhánh độc lập pick25 nhưng trước xuất giảm20 | Trả 5 A02, xuất theo quantity hợp lệ, không là RT-08 |
| **T21 — TM capacity FO-81** | 50 chiếc ×1kg | FO-81 50/50kg, không overload |
| **T22 — TM capacity FO-82** | 25 chiếc ×1kg | FO-82 25/50kg |
| **T23 — Same-route overload** | Nhánh độc lập 30kg+25kg cùng xe 50kg | Không gom thành 55kg; 25kg chờ khi carrier từ chối chuyến hai |
| **T24 — Appointment change** | FO-82 dời lịch được duyệt 10/06 09:00 | Dùng lịch 11/06 11:00 để đo SLA chính |
| **T25 — On-time metric FO-81** | Nhận 09:50 so hẹn 10:00 | Sớm 10 phút |
| **T26 — On-time metric FO-82** | Nhận 11:20 so hẹn 11:00 | Trễ 20 phút; so lịch gốc là 24h20 |
| **T27 — 3PL posting latency** | DL-82 ship 11/06 08:30, ERP nhận 12/06 07:30 | Ghi nhận latency 23 giờ, không thành lỗi arrival SLA |
| **T28 — Late event idempotency** | Gửi lại DL-82 ngày 12/06 | Không thêm PGI, FO hoặc billable quantity |
| **T29 — Purchase freight** | IN-08 1m phân bổ cho 100 chiếc | +10k/chiếc theo case, không cộng vào delivered freight |
| **T30 — Stock/COGS** | 30 tồn, 70 net sold, cost 110k/chiếc | Stock 3.3m, COGS 7.7m theo case |
| **T31 — Carrier freight settlement** | Invoice 1.15m, case nêu accepted 1.1m | Ghi **data exception**: tariff formula cho 1.05m; chỉ chốt UAT sau business clarification |
| **T32 — Integration outage** | Decentralized/3PL không gửi được status | Pending/retry/monitoring, không tạo chứng từ song song thủ công |
| **T33 — Cutoff period** | Physical event và receive timestamp khác nhau | Quy tắc posting date có approval, không backdate tùy ý |
| **T34 — TM vs EWM ownership** | FO arrival event và EWM WT confirm | Hai sự kiện khác nhau, không nhân đôi delivery/stock |
| **T35 — Revenue/FI** | Billed 12m, return credit 0.8m | AR/revenue 11.2m net trước thu tiền; không nhận từ FO |
| **T36 — Regression** | Sau sửa interface, chạy lại main và 3 nhánh riêng | Không duplicate, totals và document trails vẫn đúng |

**Mỗi UAT cần lưu:** solution/landscape, SAP version, company/plant/warehouse, material/batch/HU/bin, source delivery and EWM document IDs, WT/WO, order/FO/freight unit, timestamps kèm timezone, event/message ID, UoM/quantity, ERP material/FI references, expected/actual, queue/job status, owner và approver.

**T31 là ca phát hiện dữ liệu nguồn không tự nhất quán**, không phải ca chứng minh SAP freight calculation sai. Không tự chuẩn hóa expected từ 1.100.000 thành 1.050.000 hoặc ngược lại mà thiếu phê duyệt.

## 16. Vận hành, go-live và xử lý lỗi xuyên hệ thống

### 16.1. Quy trình điều tra nhanh theo điểm tách đầu tiên

1. **Kiểm dữ liệu gốc:** PO/SO/delivery/FO nào, quantity, batch, HU, event time?
2. **Kiểm ranh giới xuất/nhập kho:** EWM delivery, WT/WO, actual pick, putaway, GI/GR và open tasks.
3. **Kiểm trạng thái interface:** message đã gửi, nhận, xử lý, lỗi hoặc retry; cùng event có đến hai lần không?
4. **Kiểm TM:** reference giữa delivery–FO, capacity, appointment thay đổi và POD/arrival time.
5. **Kiểm S/4HANA:** stock quantity/value, SD billing, AR/CM, AP/freight expense, posting period.
6. **Kiểm discrepancy đúng tầng:** thiếu hàng thật, thiếu chứng từ, message trễ, sai UoM/weight, duplicate, sai cấu hình, hay KPI lấy nhầm timestamp?
7. **Sửa bằng cơ chế được duyệt**, rồi chạy regression. Không sửa trực tiếp bảng EWM/MM/FI hoặc post lại cùng quantity chỉ để “khớp”.

### 16.2. Những lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm |
| --- | --- | --- |
| EWM còn 30, ERP còn 25 | Return receipt 5 chưa đồng bộ, stock category khác | RT-08, goods movement, interface status |
| EWM còn 5, ERP còn 30 | PGI duplicate 25 hoặc HU/bin query sai | DL-82, WT confirm, GI event ID |
| DL-82 phát sinh hai chuyến | ERP nhận slip muộn và tạo FO mới | FO reference, correlation ID, original event |
| Số picked 50 thay vì 25 | Scanner gửi lặp task DL-82 | WT execution/event log, idempotency |
| Hàng bị xuất dù còn QM hold | Chưa kiểm stock eligibility/quality status | HU82 test branch, QM/stock type |
| AR bị giảm 1.600.000 thay vì 800.000 | RT-08/CM-08 gửi lặp | Return document and credit memo refs |
| FO-82 trễ 24h20 trên báo cáo customer SLA | Dùng original appointment thay latest approved | Event approval timestamp, revised appointment |
| FO-82 trễ 23 giờ trên báo cáo delivery SLA | Dùng ERP receive time thay customer arrival | Carrier POD vs warehouse interface log |
| Cước FO bị tính 2 lần | Duplicate settlement/fee count | Freight charge components, invoice references |
| Giá nhập tăng thêm cước FO-82 | Gộp outbound freight với procurement freight | VC-01 vs VC-02, FI expense vs inventory cost |
| Hóa đơn tạo trước khi FI biết PGI | Trạng thái delivered/posted không đồng bộ | S/4 GI status, billing eligibility, queue |
| Tồn MM đúng nhưng valuation FI sai | Landed cost/config, stock value và accounting document | MM material valuation ↔ FI stock account |
| Không thể tái xử lý status | Thiếu business key, message ID hoặc ownership | Interface contract, audit log, reprocessing design |

### 16.3. RACI tối thiểu cho vận hành

| Vấn đề | Responsible | Accountable/phê duyệt |
| --- | --- | --- |
| Bin/HU/WT mismatch | Warehouse lead/EWM functional | Warehouse owner |
| S/4 stock/FI mismatch | MM/FI functional + finance | Finance controller |
| PO/SO/delivery flow sai | MM/SD functional | Purchasing/Sales owner |
| FO, capacity, appointment | TM planner/TM functional | Transportation manager |
| Cước VC-02/settlement | TM + AP | Transport procurement/Finance |
| Message lỗi/trễ/duplicate | Integration/IT + đầu hệ thống phát/nhận | Integration owner cùng process owner |
| Data exception về tariff | Transport procurement/owner bộ bài | Người duyệt biểu cước, không tự quyết từ SAP UI |
| Go/no-go kho và vận tải | Cutover lead phối hợp các đội | Steering/business owner |

Mỗi lỗi nên có **one accountable owner**, mức ưu tiên, hệ thống nguồn, ID chứng từ, mốc thời gian, root cause, biện pháp tạm và cách đối soát sau xử lý. Không cho mọi đội tự tạo correction ở hệ thống mình vì sẽ làm số liệu lệch thêm.

## 17. Checklist thiết kế phạm vi và câu hỏi tự kiểm tra

### 17.1. Checklist trước nghiệm thu

- [ ] Đã chốt **embedded hay decentralized EWM** theo warehouse scope, volume, hệ thống nguồn, vận hành và license/release thực tế.
- [ ] Đã chốt **TM có tham gia không, nằm ở đâu**, planning từ đối tượng nào và ai chịu trách nhiệm FO/settlement.
- [ ] Có ma trận owner cho **ERP delivery, EWM delivery, HU/bin/WT, freight unit/order, arrival, goods issue, invoice**.
- [ ] Có mapping giữa company/plant/storage location, warehouse, HU/batch/material và tổ chức TM.
- [ ] Có **event contract, correlation ID, timestamp và retry/idempotency rule** cho từng interface, nhất là 3PL.
- [ ] S/4 GR-81/GR-82 tổng **100**, DL-81/DL-82 PGI **75**, RT-08 nhận **5**, tồn cuối **30**.
- [ ] Stock bins/HUs khớp **HU-81/A01 10; HU-82/A02 15; HU-RT08/A02 5**.
- [ ] Duplicate WT của DL-82 và duplicate RT-08 không làm quantity/credit tăng lần hai.
- [ ] FO-81 **50 kg**, FO-82 **25 kg**, một xe **50 kg** không chở quá tải.
- [ ] FO-81 sớm **10 phút**; FO-82 trễ **20 phút theo lịch được duyệt**, không dùng 23 giờ interface lag làm delivery SLA.
- [ ] Sự kiện xuất DL-82 **11/06 08:30** và ERP nhận **12/06 07:30** được lưu thành **hai timestamp** khác nhau.
- [ ] Hóa đơn `AR-08` và credit memo `CM-08` đúng một lần; net sold **70**, revenue **11.200.000 đồng**.
- [ ] Cước mua VC-01 tách khỏi cước giao VC-02; **chênh biểu cước 1.050.000/1.100.000** được đánh dấu chờ người duyệt xác nhận trước UAT settlement.
- [ ] Số lượng kho đối chiếu được với vật tư, FI stock value và COGS; không cộng WT như một lần bán mới.
- [ ] Các phép thử HU split, pick thiếu, pick giảm, quá tải cùng tuyến được **reset độc lập**, không cộng vào ca chính.
- [ ] Có monitoring, cách reprocess, exception owner, sign-off và kiểm thử sau thay đổi.

### 17.2. Câu hỏi tự kiểm tra

1. Vì sao **embedded EWM** và **decentralized EWM** không thể chỉ phân biệt theo số lượng kho lớn hay nhỏ?
2. Nếu EWM scanner xác nhận pick 25 chiếc, có thể kết luận SAP FI đã ghi giá vốn 25 chiếc ngay không? Cần điều kiện gì?
3. **FO-82** và **DL-82** là hai đối tượng khác nhau thế nào? Tại sao một message đến muộn không làm phát sinh chuyến thứ hai?
4. Sau hai GR và hai DL của ca chính, vì sao tồn còn 25 chiếc trước return và 30 chiếc sau return?
5. Tại sao `HU-RT08` phải có reference `RT-08` dù cùng bin A02 và batch L8?
6. Vì sao FO-82 **trễ 20 phút** theo lịch được duyệt nhưng ERP ghi phiếu xuất trễ **23 giờ**?
7. Với hai đơn riêng tải 30 và 25 kg, một xe 50 kg có thể ghép chuyến không? Nếu carrier từ chối chuyến sau thì hệ thống nên ghi trạng thái nào?
8. Nếu biểu cước mô tả dẫn tới **1.050.000 đồng** nhưng bộ bài nêu accepted **1.100.000 đồng**, người làm SAP Functional cần xử lý sự khác biệt đó thế nào?
9. Tại sao không thể dùng số tiền cước giao khách để tăng giá vốn nhập kho của HH-08 nếu chính sách tình huống tách nó thành selling expense?
10. Với kho thuê ngoài, ai chịu trách nhiệm đối chiếu **physical event, ERP receive timestamp, message status và material posting** khi cuối kỳ có chênh lệch?

**Điểm cốt lõi:** EWM quản lý **thực thi kho và vị trí/HU/warehouse tasks**, TM quản lý **tổ chức chuyến vận tải và sự kiện/cước**, còn S/4HANA lõi giữ **quy trình nguồn và hạch toán kế toán** theo thiết kế. Embedded hay decentralized là lựa chọn **kiến trúc tích hợp**, không thay thế câu hỏi ai là nguồn dữ liệu đúng cho mỗi sự kiện. Với `thuong-mai`, phải truy được **GR 100 → DL 75 → RT 5 → tồn 30**, hai freight orders 50/25 kg, timestamps giao khách khác timestamps ERP nhận, và không ghi trùng bất kỳ WT, GI, FO, return hay credit memo nào.
