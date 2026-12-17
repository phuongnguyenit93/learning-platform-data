# Đối chiếu tồn kho giữa lớp quản lý số lượng, vị trí và giá trị

## 1. Mục tiêu và bài toán nghiệp vụ

Trong chương **Đối chiếu tồn kho** của SAP, câu hỏi “còn bao nhiêu hàng trong kho?” thường có **ba câu trả lời khác nhau nhưng phải giải thích được mối liên hệ**:

1. **Lớp quản lý số lượng (Inventory Management – IM):** hệ thống ghi nhận bao nhiêu theo vật tư, nhà máy, storage location, loại tồn và các đối tượng đặc biệt?
2. **Lớp quản lý vị trí (Warehouse Management – WM/EWM):** số lượng đang nằm ở bin, handling unit (HU), khu vực nhận hàng, khu vực xuất hàng hoặc trạng thái tác vụ kho nào?
3. **Lớp giá trị (MM Valuation / FI/CO):** phần hàng **do doanh nghiệp ghi nhận và có định giá** đang mang bao nhiêu giá trị, thuộc valuation area/loại định giá, tài khoản và kỳ kế toán nào?

Ba lớp không có cùng mức chi tiết, thời điểm cập nhật hoặc phạm vi quản lý. Nếu chỉ nhìn màn hình stock overview rồi so ngay với số dư tài khoản tồn kho, nhân viên SAP Functional có thể kết luận “lệch kho” dù thực tế chỉ đang so **hai phạm vi dữ liệu khác nhau**.

Bài học hướng đến công việc **SAP_FUNCTIONAL**: cấu hình và kiểm chứng quy trình nghiệp vụ SAP, đối chiếu dữ liệu chủ, chứng từ vật tư, tác vụ kho và bút toán FI/CO để khoanh vùng sai lệch. Người học cần làm được:

- Xác định **khóa đối chiếu, kỳ chốt và nguồn chứng từ** ở từng lớp.
- Chuyển đổi dữ liệu về cùng **đơn vị, đối tượng sở hữu, loại tồn kho và thời điểm**.
- Phân biệt chênh lệch **số lượng thực**, **vị trí**, **đồng bộ hệ thống** và **giá trị kế toán**.
- Tính được ảnh hưởng của một bút toán chênh lệch kiểm kê theo **giả định định giá rõ ràng**.
- Thiết kế kiểm thử và bằng chứng để chẩn đoán lỗi trong chuỗi **MM – WM/EWM – FI/CO**.

**Phạm vi hệ thống:** Dùng SAP MM-IM, SAP WM hoặc SAP EWM và định giá vật tư/FI làm mô hình tham chiếu. Tùy SAP ERP, SAP S/4HANA, embedded/decentralized EWM, public cloud, phương pháp định giá và kiến trúc giao diện, tên ứng dụng, loại chứng từ và trình tự cập nhật sẽ khác. Mọi số liệu trong bài là **dữ liệu học tập giả lập**; không có quy tắc rằng mọi chuyển động vị trí hoặc kiểm kê đều tự sinh bút toán FI.

## 2. Ba lớp quản lý và mức độ chi tiết

| Lớp | Câu hỏi chính | Khóa dữ liệu thường gặp | Bằng chứng tiêu biểu | Cạm bẫy |
|---|---|---|---|---|
| **IM – quản lý số lượng** | Còn bao nhiêu tại plant/storage location và thuộc loại tồn gì? | Material, plant, storage location, batch (nếu có), stock type, special-stock indicator/owner | Stock overview, material document, lịch sử goods movement | Tổng stock của IM có thể gồm hàng đang ở quality inspection, blocked, transfer hoặc stock đặc biệt; không phải tất cả đều được phép xuất bán. |
| **WM/EWM – quản lý vị trí** | Hàng nằm tại warehouse/bin/HU nào và có tác vụ kho đang mở không? | Warehouse number, storage type, storage bin, quant/HU, stock type/category, owner/entitled party, batch/serial tùy thiết kế | Warehouse monitor, quant/bin stock, warehouse task, warehouse order, HU, warehouse difference | Bin “trống” về sổ nhưng hàng có thể đang trên xe nâng, trong khu staging hoặc ở bin khác khi task chưa xác nhận. |
| **MM valuation / FI** | Tồn kho có giá trị bao nhiêu và trên tài khoản/kỳ nào? | Valuation area, material, valuation type (nếu split valuation), currency, price control, valuation class, G/L account | Material valuation, material ledger/costing, accounting document, G/L balance, báo cáo reconciliation | FI thường ở cấp tài khoản và đơn vị kế toán; giá trị không nhất thiết tách theo bin hoặc storage location. |

**Ranh giới quan trọng:** Storage location là đơn vị tổ chức của IM; **storage bin** là vị trí quản lý kho trong WM/EWM. Một storage location có thể liên kết với một hoặc nhiều cách quản lý kho tùy cấu hình, và không phải storage location nào cũng dùng WM/EWM. Không được mặc định **mỗi storage location ứng với một bin**.

Trong kiến trúc có EWM, một số trạng thái như hàng trong receiving zone, picking/staging, kho tạm hoặc task chưa hoàn tất vẫn thuộc phạm vi cần giải thích khi đối chiếu. Số lượng tồn “trên bin lưu trữ chính” vì thế có thể khác tổng lượng quản lý trong warehouse.

### 2.1. Sơ đồ luồng chứng từ

~~~mermaid
flowchart TD
    A[PO / Production order / Sales order / Transfer] --> B[Goods movement trong IM]
    B --> C[Material document: material, plant, sloc, qty, stock type]
    B --> D[Warehouse delivery / warehouse request, nếu tích hợp]
    D --> E[Warehouse task / HU / bin movement]
    E --> F[Confirmed quant và vị trí EWM/WM]
    B --> G{Movement có tác động giá trị?}
    G -->|Có, theo định giá| H[Accounting document và MM valuation]
    G -->|Không hoặc chỉ vị trí| I[Không tự sinh giá trị FI]
    C --> J[Đối chiếu số lượng theo mốc thời gian]
    F --> J
    H --> K[Đối chiếu giá trị / tài khoản]
    J --> L[Định danh loại chênh lệch và xử lý]
    K --> L
~~~

Mũi tên thể hiện **quan hệ logic**, không khẳng định goods movement và warehouse task luôn phát sinh đúng thứ tự như nhau trong mọi kiến trúc. Ví dụ EWM có thể xác nhận tác vụ trước khi hệ thống ERP nhận được thông điệp cập nhật; thời điểm logistics và thời điểm hạch toán có thể lệch.

## 3. Xác định đúng phạm vi đối chiếu trước khi so số

### 3.1. Sáu chiều bắt buộc

| Chiều | Cần ghi rõ | Ví dụ làm sai kết luận |
|---|---|---|
| **Thời điểm** | Ngày hạch toán (*posting date*), thời điểm xác nhận WT, ngày tạo chứng từ, giờ chụp snapshot và kỳ FI | Lấy IM tại 23:59 ngày 31/12 nhưng EWM ở 00:15 ngày 01/01 sau khi xuất hàng. |
| **Vật tư và đơn vị** | Material, base UoM, conversion theo vật tư; serial/HU nếu có | IM đếm 48 EA còn EWM báo 4 BOX × 12 EA; tưởng lệch 44. |
| **Tổ chức** | Company code, plant, valuation area, storage location, warehouse number, bin | Tổng IM của toàn plant bị so với chỉ một warehouse. |
| **Loại tồn** | Unrestricted-use, quality inspection, blocked, transfer/in-transit, returns và các stock category EWM tương ứng | “Available stock” bị so với tất cả các stock type đang sở hữu. |
| **Sở hữu/đặc biệt** | Own stock, vendor consignment, sales-order/project stock, subcontracting, customer-owned hoặc third-party | Hàng của nhà cung cấp có mặt vật lý nhưng không nằm trong giá trị tồn kho sở hữu của doanh nghiệp. |
| **Định giá/tiền tệ** | Valuation area, valuation type, price control, currency, ledger và kỳ, material ledger nếu dùng | Đòi giá trị theo từng bin dù G/L ghi nhận ở cấp valuation area. |

**Một số stock đặc biệt có thể có giá trị hoặc cơ chế hạch toán riêng**, chẳng hạn valuated sales-order stock, project stock hoặc tồn kho chuyển nhà máy; phải nhận diện theo cấu hình. **Vendor consignment trước khi rút dùng** thường không là tồn kho có giá trị thuộc sở hữu doanh nghiệp, nhưng vẫn có số lượng vật lý/được quản lý. Không gán quy tắc sở hữu cho mọi special-stock indicator.

### 3.2. Công thức đối chiếu nền tảng

Với cùng vật tư, phạm vi và mốc thời gian:

~~~text
IM Closing Qty
  = IM Opening Qty
  + Posted Receipts
  - Posted Issues
  +/- Posted Transfers, adjustments and reversals

WM/EWM Explained Qty
  = Confirmed bin/HU quantities within scope
  + quantities in valid intermediate/staging/other warehouse states
  +/- explicitly reconciled unconfirmed or interface differences

Physical Difference
  = Counted Physical Qty - Book Qty at approved count cut-off

Valuation Reconciliation Difference
  = Inventory Value per MM valuation / valuation ledger
  - Comparable inventory value from FI inventory G/L,
    after agreed scope, posting-date, account and currency adjustments
~~~

Công thức **WM/EWM Explained Qty** là một **khung phân loại trạng thái**, không phải phép cộng máy móc: một HU và quant thuộc HU đó có thể là **hai cách nhìn cùng một số lượng**. Không được cộng trùng bin quantity, HU quantity và warehouse task quantity. WT đang mở có thể đại diện cho **dự kiến di chuyển**, không phải stock mới sinh ra.

**Nguyên tắc chốt:** nếu không biết **ngày giờ, phạm vi stock và trạng thái giao dịch** thì không thể chứng minh chênh lệch. Ảnh chụp hai màn hình ở hai thời điểm chỉ cho biết hai số khác nhau, chưa đủ chứng minh sai dữ liệu.

## 4. Lớp IM: đối chiếu số lượng và lịch sử goods movement

### 4.1. Các trường cần kiểm tra

Trong IM, bắt đầu ở mức:

~~~text
Material
  └── Plant
       └── Storage Location
            ├── Stock Type: unrestricted / quality / blocked / ...
            ├── Batch / Serial handling, nếu áp dụng
            └── Special Stock / Owner, nếu áp dụng
~~~

Ở hệ thống SAP GUI có thể gặp **MMBE** (stock overview), **MB52** (warehouse stocks on hand), **MB51** (material document list), **MB5B** (stock on posting date) hoặc các ứng dụng Fiori/báo cáo thay thế. Màn hình hiển thị và mức chi tiết theo kỳ phụ thuộc môi trường; **MB52 tại thời điểm hiện tại** không tự cho tồn đầu kỳ hay tái hiện chính xác mọi trạng thái lịch sử.

Đối chiếu một khoản lệch lượng phải kiểm tra:

1. **Tồn đầu kỳ / thời điểm đầu** theo material, plant, storage location và loại tồn tương ứng.
2. **Goods receipt:** PO, production receipt, nhập chuyển kho, trả về hoặc điều chỉnh tăng; có chứng từ vật tư đã hạch toán chưa?
3. **Goods issue:** xuất sản xuất, xuất bán, chuyển kho ra, scrap và điều chỉnh giảm.
4. **Transfer posting / stock-type transfer:** chuyển unrestricted ↔ quality/blocked hoặc chuyển storage location; phần nào là **tăng giảm theo phạm vi** chứ không thay đổi tổng ở cấp lớn hơn?
5. **Reversal / cancellation:** chứng từ đảo, ngày hạch toán, tài liệu tham chiếu và trạng thái đã đảo hay chưa.
6. **Posting date và entry timestamp:** chứng từ ghi nhận lùi kỳ có thể làm số tồn “as-of” khác màn hình hiện tại.
7. **UoM:** đối chiếu số lượng theo base UoM; tuyệt đối không cộng “EA” với “BOX” khi chưa quy đổi.

Ví dụ chuyển **10 EA từ storage location S001 sang S002** trong cùng plant: S001 giảm 10, S002 tăng 10; **tổng plant có thể không đổi**. Đặc tính FI của chuyển kho này phụ thuộc valuation area, ownership và nghiệp vụ thực tế; không tự tạo **doanh thu** từ chuyển kho nội bộ.

### 4.2. Không nhầm quantity với availability

IM có thể ghi nhận **on-hand** nhưng không đồng nghĩa toàn bộ lượng có thể cấp phát. Availability còn chịu reservation, ATP, trạng thái chất lượng, blocked stock, ownership và chiến lược cấp hàng. Vì thế:

- So **unrestricted stock** với **unrestricted stock**, đừng so với **available-to-promise**.
- Nếu lô kiểm tra đang ở **quality inspection**, phải truy tới QM usage decision/stock posting trước khi kết luận chưa đưa hàng lên kệ là sai.
- Nếu có **stock in transit** hoặc chuyển kho giữa plant, đối chiếu cả đầu gửi, đầu nhận và loại stock tương ứng thay vì đòi lượng xuất bằng lượng nhập cùng ngày.

## 5. Lớp WM/EWM: đối chiếu vị trí, HU và tác vụ kho

### 5.1. Đơn vị kiểm tra là gì?

Với WM/EWM, số liệu có thể đi qua:

~~~text
Warehouse Number
  ├── Storage Type
  │    ├── Storage Bin
  │    │    ├── Quant / Warehouse Stock
  │    │    └── Handling Unit, Batch / Stock Attribute nếu có
  │    └── Interim / Staging / Work Center / Receiving Area
  └── Warehouse Task / Warehouse Order / Delivery Status
~~~

Trong EWM, **stock category**, **entitled party/owner**, HU, batch, serial, các trạng thái warehouse process và storage type có thể quyết định một lượng hàng thuộc nhóm nào khi làm báo cáo. Một quant có thể đã vào vị trí nhận hàng nhưng chưa putaway xong. Nếu bỏ vùng tạm, số lượng “trên kệ” sẽ ít hơn IM dù hàng không hề thất thoát.

### 5.2. Các tình trạng kho dễ gây lệch giả

| Tình trạng | IM / warehouse thường thể hiện ra sao | Hướng xử lý |
|---|---|---|
| **Open warehouse task (WT)** | Chứng từ di chuyển chưa confirmed; bin nguồn/đích hoặc vùng tạm có thể chưa đồng bộ theo thực tế di chuyển | Xem task ID, source/destination, reserved quantity, trạng thái và ai xác nhận |
| **Goods receipt đã ghi nhưng chưa putaway** | Hàng có thể ở GR/staging/interim area thay vì bin lưu trữ cuối | Đối chiếu warehouse delivery/WT, HU và tổng warehouse stock theo stock type |
| **Picking/packing đang diễn ra** | Hàng có thể rời bin lấy hàng nhưng chưa hoàn thành goods issue ở IM | Xem picking WT, staging, outbound delivery và PGI status |
| **Interface/queue lỗi hoặc chậm** | ERP/IM và EWM khác snapshot, có tài liệu chưa xử lý ở một phía | Kiểm tra queue và monitoring theo cơ chế tích hợp, xử lý lỗi có kiểm soát rồi đối chiếu lại |
| **HU bị chuyển bin nhưng chưa confirm** | Tổng warehouse theo HU có thể không đổi trong khi bin vật lý lệch hệ thống | Không cộng HU lặp với bin; xác nhận đúng WT, tránh tạo chứng từ nhập kho giả |
| **Khác owner/stock category** | Nhìn đúng vật tư nhưng so sai phân loại sở hữu hoặc quality status | Chuẩn hóa stock mapping và party entitled trước khi tổng hợp |
| **Physical inventory difference** | Kho thực có thừa/thiếu so với stock record | Kiểm kê lại nếu cần, phê duyệt và post difference theo quy trình |

**Tách ba mức so sánh:** (a) tổng lượng warehouse theo scope, (b) tổng theo storage type/bin/HU và (c) lượng **đếm thực địa**. Nếu (a) bằng IM nhưng (b) lệch theo từng bin, vấn đề nằm ở **vị trí/tác vụ** nhiều hơn ở lượng ghi sổ kế toán.

### 5.3. Công cụ kiểm chứng

- **SAP EWM:** Warehouse Monitor (ví dụ /SCWM/MON ở những hệ thống hỗ trợ), danh sách WT, warehouse order, HU, stock by bin/product, inbound/outbound delivery, queue/integration monitoring.
- **SAP WM cổ điển:** báo cáo stock/bin và transfer order, chẳng hạn LS24, LX03 nếu hệ thống còn dùng; kiểm tra transfer requirement/transfer order và trạng thái confirm.
- **Liên kết IM–WM/EWM:** tra cùng **material, plant/sloc ↔ warehouse number**, lot/batch, stock type, chứng từ nguồn và thời điểm đối chiếu.

Tên trường và giao dịch chính xác thay đổi theo sản phẩm/phiên bản/quyền; không xem danh sách này là yêu cầu mọi dự án phải triển khai WM/EWM.

## 6. Lớp giá trị: từ số lượng MM sang FI/CO

### 6.1. Valuation area, stock account và price control

Định giá hàng tồn kho thường được quản lý ở **valuation area** (ví dụ cấp **plant** trong nhiều hệ thống), **material**, **valuation type** nếu có split valuation, **price control** và **currency**. FI/G/L thường tổng hợp theo **company code, account, ledger và kỳ**; phải đối chiếu phạm vi trước khi kỳ vọng hai báo cáo bằng nhau.

| Khái niệm | Điều cần hiểu |
|---|---|
| **Standard price (S)** | Giá chuẩn được duy trì cho vật tư; chênh lệch giữa giá thực tế và chuẩn có thể xử lý theo tài khoản chênh giá/cơ chế material ledger tùy cấu hình. |
| **Moving average price (V)** | Giá bình quân di động có thể thay đổi theo giao dịch và điều kiện định giá; lấy số lượng × **giá hiện tại** để tái tính lịch sử là không an toàn. |
| **Split valuation** | Cùng material có thể có các valuation type khác nhau với giá khác nhau; tổng lượng phải ánh xạ đúng valuation type trước khi nhân giá. |
| **Material Ledger / actual costing** | Có thể có giá và giá trị theo kỳ, currency/valuation view khác nhau, điều chỉnh cuối kỳ; không đồng nhất với một cột giá thời điểm hiện tại. |
| **Inventory G/L account** | Có thể tổng hợp nhiều vật liệu, valuation class, valuation area; mapping tài khoản qua cấu hình xác định tài khoản. |
| **Special/third-party stock** | Hàng đang ở kho thực tế không nhất thiết thuộc giá trị tồn kho của công ty; kiểm tra quyền sở hữu và valuation. |

Ví dụ nhận một vật liệu có **standard price 50.000 VND/EA**. Một movement giảm tồn 1 EA, nếu là movement có ảnh hưởng giá trị và không có ngoại lệ, thường làm giảm giá trị kho **50.000 VND** theo chuẩn. Nhưng **không** có kết luận rằng mọi nghiệp vụ giảm một EA đều tạo bút toán FI như thế: chứng từ nội bộ chuyển bin trong cùng kho có thể **không ảnh hưởng giá trị**, còn movement theo stock/sở hữu khác có cơ chế riêng.

### 6.2. Nhóm chứng từ để đối chiếu

| Lớp nguồn | Dấu vết cần lấy | Vì sao cần |
|---|---|---|
| **IM goods movement** | Material document, movement type, quantity + UoM, posting date, plant/sloc, stock type, reversal reference | Chứng minh **lượng hạch toán** tăng/giảm khi nào |
| **Material valuation** | Material/valuation area/type, stock value, price control, valuation currency, kỳ | Chứng minh giá trị thuộc vật tư và phạm vi nào |
| **FI accounting** | Accounting document, G/L account, debit/credit, amount/currency, company code, ledger, fiscal period | Chứng minh ảnh hưởng trên sổ cái |
| **MM–FI reconciliation** | Báo cáo inventory-to-G/L reconciliation, stock account mapping, số dư đã giải thích | Phân biệt lệch tổng tài khoản với lệch một vật liệu |
| **CO / production** | Production order, cost center, goods issue, activity confirmation, variance/scrap nếu có | Phân biệt tồn kho giảm do sử dụng thật với sai lệch kiểm kê |

Trên SAP GUI có thể gặp **MB5L** để so tài khoản tồn kho, một số báo cáo material valuation/stock history, và trong S/4HANA có dữ liệu material document/accounting tương ứng (ví dụ mô hình **MATDOC** và **ACDOCA**). Sử dụng báo cáo và ứng dụng được cung cấp tại hệ thống thực tế; không tự ghép trực tiếp bảng kỹ thuật với nhau nếu chưa hiểu khóa và điều kiện định giá/ledger.

### 6.3. Những khoản dễ bị đưa vào phép so sai

- **GR/IR clearing** là tài khoản trung gian của quy trình mua hàng; không mặc nhiên là tài khoản tồn kho cần khớp với stock value.
- **Price difference** có thể vào tài khoản chênh lệch riêng, đặc biệt khi vật tư theo giá chuẩn; không lấy mọi dòng chênh giá cộng trực tiếp vào unrestricted stock quantity.
- **Hàng đang chuyển plant hoặc thuộc vendor** có thể thay đổi quyền sở hữu, stock type và valuation area; cần phân tích chính sách hạch toán của trường hợp cụ thể.
- **Bin-level transfer** thường chỉ đổi vị trí và không tạo giá trị FI khi không đổi đối tượng định giá/sở hữu; không dùng nghiệp vụ điều chỉnh giá trị để giải quyết lỗi địa chỉ bin.
- **Material ledger closing**, bút toán điều chỉnh kỳ và các loại định giá bổ sung có thể làm giá trị FI thay đổi mà không có quantity movement tương ứng.

## 7. Phương pháp đối chiếu ba lớp theo một mốc chốt

### 7.1. Chuẩn hóa trước khi so

Tạo một bảng đối chiếu với khóa và dữ liệu tối thiểu:

| Trường | Ví dụ dùng trong bài |
|---|---|
| Reconciliation ID | RECON-P100-2026-12 |
| Cut-off posting date/time | 16/12/2026 17:00 (mốc giả định, cùng timezone) |
| Company code / plant | C100 / P100 |
| Storage location / warehouse | S001 / W01 |
| Material / base unit | RM-PACK-01 / EA |
| Batch/valuation type | Không dùng trong ví dụ cơ sở; nếu dùng phải ghi rõ |
| Stock scope | Hàng sở hữu, unrestricted-use, tại S001 |
| Price control / currency | Standard price S = 50.000 VND/EA |
| Sources | Material document list, IM stock snapshot, warehouse stock/WT snapshot, FI stock value |

Quy trình làm việc:

1. **Khóa mốc thời gian** và ghi chính xác điều kiện lọc, bao gồm timezone và ý nghĩa “as-of”. Nếu không thể dừng giao dịch, dùng cơ chế snapshot hoặc báo cáo lịch sử có kiểm soát để tái hiện cùng mốc.
2. **Lấy IM:** tồn đầu + movement tăng/giảm đến cut-off, tách stock type/owner, điều chỉnh chứng từ đảo và backposting theo quy tắc kỳ.
3. **Lấy WM/EWM:** stock theo bin/HU/storage type và vùng tạm; chọn stock category/owner tương ứng, đánh dấu WT/delivery/interface chưa hoàn tất **mà không cộng trùng**.
4. **Đối chiếu quan hệ tổ chức:** map plant/sloc sang warehouse/scope thực, xác định lượng không thuộc warehouse đã chọn.
5. **So quantity:** IM vs tổng warehouse có giải thích; warehouse book vs physical count; lưu riêng **lệch vị trí** và **lệch tổng lượng**.
6. **So value:** lấy valuation theo phạm vi tương ứng và FI inventory G/L theo kỳ/ledger/currency; xử lý mapping tài khoản, split valuation và các bút toán điều chỉnh.
7. **Truy chứng từ gốc:** mở movement, WT/warehouse delivery, HU, accounting document, user/timestamp, reason code, reversal.
8. **Đưa ra kết luận có chứng cứ:** chênh lệch tại tầng nào, nguyên nhân, phương án sửa đúng tầng, ai phê duyệt, và lần đối chiếu lại sau xử lý.

### 7.2. Không so hai “ảnh chụp” khác giờ

Giả sử IM vừa ghi xuất 10 EA lúc **16:59** nhưng EWM WT nhận xác nhận lúc **17:02**, còn báo cáo EWM chụp lúc **16:58**. Sự khác biệt của hai ảnh chụp không chứng minh hàng thất thoát. Cần đối chiếu **chuỗi sự kiện** gồm document timestamp, posting date và trạng thái tích hợp. Nếu tiếp tục lệch sau khi đã xử lý hết tài liệu và cân bằng cut-off, mới phân loại khả năng thiếu hoặc lỗi giao diện.

## 8. Ví dụ xuyên suốt: đồng nhất IM, bin và giá trị

### 8.1. Dữ liệu ban đầu và phát sinh

Giả sử nhà máy **P100**, storage location **S001**, warehouse **W01**, vật tư bao bì **RM-PACK-01** (base UoM **EA**). Đây là hàng **sở hữu doanh nghiệp, unrestricted-use**, không có batch/split valuation, định giá **standard price 50.000 VND/EA**. Mỗi movement được hạch toán trong cùng kỳ và cùng phạm vi. Bỏ qua thuế, price difference, FX, chi phí vận chuyển, điều chỉnh material ledger và các loại hạch toán khác trong phép tính đào tạo.

| Giao dịch | Số lượng | Tác động IM (EA) | Tác động giá trị tồn kho giả định |
|---|---:|---:|---:|
| Tồn đầu | 0 | 0 | 0 VND |
| **GR-001** – nhập mua hàng, đã hạch toán | 100 EA | +100 | +5.000.000 VND |
| **GI-001** – xuất dùng sản xuất, đã hạch toán | 60 EA | -60 | -3.000.000 VND |
| **Tồn sổ tại cut-off** | | **40 EA** | **2.000.000 VND** |

Warehouse W01 đã xử lý các tác vụ kho tương ứng và ghi nhận:

| Storage type / bin | Book quantity (EA) | Trạng thái |
|---|---:|---|
| A01 / BIN-01 | 25 | Confirmed, unrestricted-use |
| A01 / BIN-02 | 15 | Confirmed, unrestricted-use |
| Vùng tạm/staging cùng scope | 0 | Không có hàng chờ |
| **Tổng W01 đúng scope** | **40** | Bằng IM |

~~~text
IM closing qty     = 0 + 100 - 60 = 40 EA
WM/EWM explained   = 25 + 15 + 0 = 40 EA
Quantity delta     = 40 - 40 = 0 EA
Inventory value    = 40 × 50.000 = 2.000.000 VND
Comparable FI value (giả định đã ghi đúng)
                    = 2.000.000 VND
Value delta        = 0 VND
~~~

**Diễn giải:** hai tầng số lượng khớp và giá trị MM/FI giả định khớp. Nhưng vẫn phải kiểm tra stock đúng **owner, loại tồn và kỳ**; hai số 40 ngẫu nhiên bằng nhau không phải bằng chứng nếu phạm vi khác.

### 8.2. Kiểm kê thấy thiếu một đơn vị

Trong ca kiểm kê độc lập trên **chính bộ tồn đã nêu**, người kiểm kê đếm thực:

| Bin | Book (EA) | Physical (EA) | Count difference |
|---|---:|---:|---:|
| BIN-01 | 25 | **24** | **-1** |
| BIN-02 | 15 | **15** | **0** |
| **Tổng** | **40** | **39** | **-1** |

Trước khi post điều chỉnh:

- **IM book quantity:** 40 EA.
- **WM/EWM book quantity:** 40 EA.
- **Physical count:** 39 EA.
- **Difference chưa post:** 1 EA thiếu, giá trị theo chuẩn **50.000 VND** nếu được xác nhận là inventory loss và xử lý theo nghiệp vụ có ảnh hưởng giá trị.

Không được tự động sửa IM xuống 39 ngay khi nhập kết quả đếm. Cần **khóa/kiểm soát luồng di chuyển**, xem có WT chưa confirmed, kiểm đếm lại theo ngưỡng hoặc chính sách và được phê duyệt posting difference.

**Sau khi chênh lệch được duyệt và post đầy đủ qua luồng kho–IM–FI** trong giả định này:

~~~text
IM closing qty     = 40 - 1 = 39 EA
WM/EWM book qty    = 39 EA (sau điều chỉnh hợp lệ)
Inventory value    = 2.000.000 - 50.000
                   = 1.950.000 VND
Physical qty       = 39 EA
~~~

Bút toán đối ứng của 50.000 VND có thể vào tài khoản chênh lệch kiểm kê/chi phí theo **movement type, account determination, reason code và chính sách FI/CO** đã cấu hình. **Không** mặc định một cặp tài khoản Nợ/Có hoặc movement type cố định cho mọi giải pháp EWM/WM.

Nếu warehouse đã post difference nhưng tài liệu cập nhật IM hoặc accounting document chưa hoàn tất vì giao diện, có thể tạm thời thấy WM/EWM = 39, IM = 40. Phải tra document flow và queue; **không post lại một điều chỉnh tay** khiến giảm tồn hai lần.

### 8.3. Lệch vị trí mà không lệch tổng lượng

Một tình huống khác **độc lập** với tình huống thiếu hàng: tổng IM và warehouse book vẫn là **40 EA**, nhưng 10 EA đã được di chuyển vật lý từ BIN-01 sang BIN-02 trong lúc **WT chưa confirm**.

| Bin | Book (EA) | Physical (EA) | Lệch theo bin |
|---|---:|---:|---:|
| BIN-01 | 25 | 15 | -10 |
| BIN-02 | 15 | 25 | +10 |
| **Tổng** | **40** | **40** | **0** |

**Kết luận:** không có bằng chứng thiếu 10 EA ở tổng kho. Cần xử lý đúng WT, xác minh nguồn/đích và confirm theo thực tế sau khi kiểm tra. Việc tạo một goods receipt 10 EA hoặc goods issue 10 EA ở IM chỉ để “khớp bin” có thể làm sai cả số lượng và giá trị.

### 8.4. Giá trị lệch dù lượng khớp

Tình huống **độc lập thứ ba**: IM = WM/EWM = **40 EA** và material valuation theo phạm vi giả định = **2.000.000 VND**, nhưng báo cáo tổng hợp FI lọc theo tài khoản/đơn vị đang trả về **2.050.000 VND**.

~~~text
MM comparable value = 2.000.000 VND
FI observed value   = 2.050.000 VND
Observed difference = -50.000 VND  (MM - FI)
~~~

Chưa thể kết luận “FI dư 50.000 vì một EA bị nhập thừa”. Trước hết cần xác minh:

1. Có đang so **cùng phạm vi tài khoản, plant/valuation area và company code** không? G/L có chứa vật tư khác không?
2. FI cùng **ledger, currency, period, posting date** với material valuation không?
3. Có posting thủ công, bút toán điều chỉnh, price difference, material ledger closing hoặc transaction chưa liên kết vào reconciliation report không?
4. Hệ thống có split valuation hoặc valuation type mà báo cáo đang bỏ lọt không?
5. Có chênh lệch chỉ do **số dư tài khoản tổng hợp** bị so với **một material** không?

Chỉ điều chỉnh bút toán khi xác định **chứng từ sai cụ thể**, tài khoản/đối tượng đúng và phê duyệt của Finance. Không tạo goods movement thay thế để ép IM xuống 39 hoặc lên 41 trong tình huống lượng đã khớp.

## 9. Nhận diện chênh lệch theo tầng

| IM | WM/EWM book | Physical | MM value / FI | Hướng điều tra ưu tiên |
|---|---|---|---|---|
| Khớp | Khớp | Khớp | Khớp | Đối chiếu đạt theo phạm vi/cut-off đã khai báo |
| Khớp | Khớp tổng, lệch theo bin | Khớp tổng | Khớp | Open WT, HU, confirm hoặc di chuyển vật lý sai vị trí |
| Khớp | Khớp | Thấp hơn book | Chưa có difference posting | Chứng cứ kiểm kê, luồng pending, recount, phê duyệt chênh lệch |
| Khác | Khác | Có thể chưa xác định | Chưa kết luận | Mapping plant/sloc/warehouse, tồn tạm, interface/queue, thời điểm |
| Khớp | Khớp | Khớp | Lệch | Valuation, tài khoản, ledger/currency, giá, chênh lệch cuối kỳ |
| Chỉ unrestricted lệch | Tổng các stock type khớp | Khớp | Có thể khớp | QM/blocked/transfer status, stock mapping |
| Giá trị phù hợp nhưng lượng không khớp | Có hoặc không | Có hoặc không | Cần phân tích | Non-valuated/consignment/special stock, UoM, scope hoặc quá trình đã post một phần |

**Không dùng chỉ số “số lượng × giá hiện tại” làm chuẩn tuyệt đối để đối chiếu FI**, đặc biệt với moving average price, material ledger, split valuation, special stock và báo cáo as-of quá khứ. Phải lấy báo cáo valuation/ledger đáng tin cậy theo cùng kỳ và phạm vi.

## 10. Phân tích sai lệch theo kịch bản thường gặp

### 10.1. IM cao hơn lượng bin “trên kệ”

Kiểm tra theo thứ tự:

1. Storage location đang ánh xạ tới warehouse nào? Có **non-WM-managed stock** cùng phạm vi không?
2. EWM có stock ở **goods receipt zone, staging, work center, transit/interim storage type** không?
3. HU có mặt nhưng filter stock category, batch, owner bị sai không?
4. Có warehouse delivery/WT chưa confirm hoặc queue cập nhật ERP–EWM chưa xử lý không?
5. Báo cáo IM và EWM có cùng cut-off không?
6. Nếu vẫn thiếu, thực hiện kiểm kê vật lý và xử lý chênh lệch theo quyền, không tự tăng bin để khớp.

### 10.2. EWM cao hơn IM

Có thể do nhập kho vật lý/EWM đang chờ posting ERP, khác stock category/owner, lệch mốc thời gian, tồn trong kho không thuộc valuation/IM scope được chọn hoặc message bị lỗi. Kiểm tra **document flow và trạng thái goods receipt/goods issue** ở cả hai hệ thống; **không coi mọi lượng EWM là unrestricted stock đã ghi sổ IM**.

### 10.3. Tổng lượng đúng nhưng batch/HU/serial sai

Tổng 100 EA có thể bằng nhau trong khi 20 EA được ghi nhầm batch, HU hoặc serial. Ở môi trường có batch traceability, đây là lỗi nghiêm trọng dù **quantity delta = 0**.

- So theo **material + plant/sloc + batch + stock type + owner** và các thuộc tính bắt buộc.
- Nếu có serial number profile, kiểm tra trạng thái serial và quan hệ với material document/HU.
- Không dùng posting chuyển tồn chung khi cần điều chỉnh **thuộc tính truy xuất nguồn gốc** theo chức năng được phép.

### 10.4. Ngày sổ cái khác ngày di chuyển thực tế

Một hàng xuất khỏi bin ngày 30/12 nhưng goods issue FI/IM được post ngày 02/01: báo cáo physical và accounting cuối tháng 12 có thể không khớp nếu chỉ so snapshot thô. Phải ghi lại:

- Physical execution/confirmation timestamp.
- Material document **posting date**, **document date**, creation timestamp.
- FI document/fiscal period và trạng thái reversal.
- Các chứng từ outbound delivery, PGI, WT và interface queue.

Đây là **vấn đề cut-off và completeness**; hướng xử lý phải theo quy trình kế toán/kho được phê duyệt. Không tự backdate/chỉnh posting period chỉ để làm số đẹp.

## 11. Quy trình đối chiếu cuối ngày/cuối kỳ

### 11.1. Chuẩn bị

1. Chọn **phạm vi:** company code, plant, valuation area, storage location, warehouse, material group/material, stock type, owner, kỳ.
2. Chốt **cut-off** và cơ chế kiểm soát giao dịch tiếp diễn; thống nhất timezone và phương pháp tái hiện ảnh chụp.
3. Lập danh sách **mapping:** IM sloc ↔ warehouse stock scope ↔ FI stock accounts/valuation area, kể cả loại trừ đã duyệt.
4. Chỉ định người phụ trách từ **Warehouse, MM, QM/PP nếu liên quan, Finance và IT tích hợp**.

### 11.2. Thực hiện

~~~mermaid
flowchart TD
    A[Chốt scope và cut-off] --> B[Lấy IM qty, material documents]
    A --> C[Lấy WM/EWM stock, HU, WT, queue]
    A --> D[Lấy MM valuation và FI stock G/L]
    B --> E[Chuẩn hóa UoM, stock type, owner, plant/sloc]
    C --> E
    E --> F{IM so warehouse có lệch?}
    F -->|Có| G[Khoanh vùng mapping / transit / task / queue / kiểm kê]
    F -->|Không| H[Kiểm tra bin, batch, HU, stock type]
    G --> I[Phê duyệt xử lý và post đúng nghiệp vụ]
    H --> J{MM value so FI có lệch?}
    D --> J
    J -->|Có| K[Điều tra valuation, tài khoản, ledger, period, posting]
    J -->|Không| L[Ghi PASS với bằng chứng scope/cut-off]
    I --> M[Đối chiếu lại các lớp]
    K --> M
    M --> N[Lưu hồ sơ chênh lệch và trạng thái]
    L --> N
~~~

Với từng lệch, ghi **mã vấn đề, phạm vi, độ lệch (EA/đơn vị + tiền), nguồn báo cáo, chứng từ/timestamp liên quan, nguyên nhân xác nhận, người chịu trách nhiệm, bút toán hoặc task khắc phục, thời điểm recheck**. Chênh lệch hợp lý do interface latency vẫn phải có **bằng chứng pending và thời hạn xử lý**, không để “giải thích tạm” vô thời hạn.

### 11.3. Trạng thái phân loại cần thống nhất

| Trạng thái đối chiếu | Ý nghĩa | Bằng chứng tối thiểu |
|---|---|---|
| **Matched** | Cùng scope/cut-off và các lớp phù hợp | Snapshot đã chuẩn hóa, nguồn báo cáo và khóa đối chiếu |
| **Explained timing difference** | Khác do tác vụ/posting/interface có chứng cứ, chưa đến trạng thái hoàn tất | Chứng từ nguồn, WT/queue, posting date, ETA hoặc trạng thái được xác nhận trong hệ thống |
| **Physical difference pending** | Kiểm kê thực khác book, đang chờ kiểm/duyệt | Count sheet, recount nếu cần, difference document |
| **Posting pending** | Quyết định đã có nhưng movement/ERP/FI chưa hoàn tất | Document flow, trạng thái posting, lỗi tích hợp |
| **Value mismatch under investigation** | Lượng khớp nhưng MM valuation/FI chưa giải thích được | Tài khoản, kỳ, valuation type, chứng từ có khả năng liên quan |
| **Adjusted and rechecked** | Đã post xử lý và đối chiếu lại đạt | Material/warehouse/accounting documents, snapshot sau xử lý |

Không chỉ lưu một dấu **PASS**: kết luận phải cho phép người kiểm toán hoặc SAP Functional khác **tái hiện được** phép so và điểm chốt.

## 12. Kiểm thử tích hợp và các trường hợp biên

Tạo dữ liệu thử trên hệ thống kiểm thử với các đối tượng và giá đã được xác nhận. Kỳ vọng dưới đây dựa trên **bộ dữ liệu của mục 8**, trừ nơi ghi rõ điều kiện khác.

| ID | Tình huống | Kết quả cần kiểm chứng |
|---|---|---|
| **TC01** | GR 100 EA, GI 60 EA, bin 25 + 15 EA | IM 40 EA; warehouse 40 EA; MM value 2.000.000 VND; FI cùng scope khớp theo giả định |
| **TC02** | Kiểm kê BIN-01 chỉ có 24 EA | Book 40, physical 39; difference -1 EA, chưa tự thay IM/FI trước posting |
| **TC03** | Difference 1 EA được phê duyệt và post hoàn tất | IM = WM/EWM = 39 EA; value 1.950.000 VND nếu movement định giá theo 50.000/EA như giả định |
| **TC04** | 10 EA vật lý chuyển BIN-01 → BIN-02, WT chưa confirm | Tổng vẫn 40 EA; chênh vị trí ±10; không điều chỉnh tổng IM/FI |
| **TC05** | Hàng ở staging/GR zone chưa putaway, nhưng chỉ lọc storage bin chính | Giải thích được lượng thiếu trên kệ bằng warehouse stock ở vùng tạm, không kết luận mất hàng |
| **TC06** | Giao diện IM/EWM có document pending/queue lỗi | Có document flow và trạng thái lỗi; sau xử lý interface phải recheck, không post tay trùng |
| **TC07** | Thêm hàng consignment của vendor vào warehouse report | Có tách ownership/valuation; không cộng nhầm hàng vendor-owned vào FI inventory của doanh nghiệp |
| **TC08** | 48 EA ở IM, 4 BOX × 12 EA ở EWM | Sau conversion = 48 EA, quantity delta = 0 |
| **TC09** | Unrestricted 30 EA + quality 10 EA tại cùng sloc | Khi so tổng owned stock = 40; khi so unrestricted chỉ 30; không suy mất 10 |
| **TC10** | Cùng material, chênh stock giữa hai bin nhưng tổng 40 | Phát hiện bin/WT mismatch, không tạo movement thay đổi tổng giá trị |
| **TC11** | Split valuation: hai valuation type với giá khác nhau | Chia quantity/value theo valuation type trước khi cộng; không nhân toàn bộ với một giá duy nhất |
| **TC12** | IM = EWM = 40 EA nhưng FI tổng trả 2.050.000 VND | Điều tra scope, G/L, period, ledger, price difference, posting trước khi điều chỉnh |
| **TC13** | Chứng từ được post lùi ngày hoặc cancel sau cut-off | Tái hiện lịch sử theo posting date và reversal, không so với current stock |
| **TC14** | Outbound đã pick/confirm nhưng chưa PGI | Tách vật lý/staging khỏi goods issue hạch toán; giải thích bằng delivery/status |
| **TC15** | Cùng tổng số lượng nhưng batch/serial không khớp | FAIL ở cấp truy xuất nguồn gốc dù tổng EA = 0 chênh |
| **TC16** | Reconcile theo tháng có actual costing/Material Ledger | Dùng số liệu valuation/ledger/currency đúng kỳ, giải thích closing adjustment độc lập quantity |

Mỗi test case cần **ít nhất một ảnh/bản trích nguồn có khóa lọc và thời gian**, số chứng từ nguồn/đích, trạng thái trước/sau, kết quả kỳ vọng và thực tế. Các ca có khác biệt do queue hoặc cut-off không được đánh đồng với lỗi mất hàng vật lý.

## 13. Bài thực hành tự giải

Mỗi tình huống dưới đây là **một bài độc lập**, không cộng dồn giao dịch của các tình huống.

### Đề bài A – Đối chiếu ba lớp

Một vật tư **RM-X01**, plant P100, sloc S001, warehouse W01, base UoM EA, giá chuẩn **80.000 VND/EA**, own unrestricted stock, không có split valuation, không có backposting hay material ledger adjustment trong kỳ:

| Giao dịch | Lượng |
|---|---:|
| Opening IM | 20 EA |
| Goods receipt đã hạch toán | +50 EA |
| Goods issue đã hạch toán | -30 EA |

Warehouse book: BIN-A = 12 EA; BIN-B = 18 EA; vùng receiving = 10 EA. Tất cả 40 EA đều đã được warehouse ghi nhận và cùng stock scope. FI inventory G/L thuộc đúng phạm vi báo cáo là **3.200.000 VND**.

**Câu hỏi:** Tính IM closing quantity, warehouse explained quantity, expected inventory value và phân loại kết quả đối chiếu. Nếu chỉ nhìn BIN-A + BIN-B thì nhận ra điều gì?

### Đề bài B – Kiểm kê thiếu

Dùng tồn sổ **40 EA** của đề A nhưng ở **một lần kiểm kê độc lập**, warehouse book có 40 EA và tổng đếm thực là **38 EA**. Chưa có WT/queue lỗi; kiểm đếm lại xác nhận thiếu 2 EA. Quản lý đã phê duyệt xử lý chênh lệch đúng nghiệp vụ và movement có tác động giá trị theo giá chuẩn.

**Câu hỏi:** Giá trị thiếu là bao nhiêu? Nêu trạng thái **trước khi post** và **sau khi post hoàn tất** ở IM, warehouse và giá trị tồn kho. Vì sao không sửa FI trước khi điều chỉnh quantity?

### Đề bài C – Giá trị lệch nhưng lượng đúng

Một vật liệu khác có IM = WM/EWM = physical = **60 EA**; material valuation theo đúng phạm vi và kỳ là **4.800.000 VND**, còn báo cáo FI lọc G/L hiển thị **4.900.000 VND**. Không có dữ liệu chứng minh ghi thiếu/thừa vật tư.

**Câu hỏi:** Giá trị lệch theo chiều **MM – FI** là bao nhiêu? Nêu ít nhất **bốn kiểm tra** trước khi đề xuất sửa chứng từ.

### Đề bài D – Số lượng chuyển vị trí

Kho ghi tổng 100 EA ở hai bin: BIN-01 = 70 EA, BIN-02 = 30 EA. Kiểm kê thực tại cùng cut-off: BIN-01 = 50 EA và BIN-02 = 50 EA. Một open WT chuyển **20 EA** từ BIN-01 sang BIN-02 có bằng chứng vật lý đã di chuyển nhưng chưa được xác nhận.

**Câu hỏi:** Tổng chênh lệch kho là bao nhiêu? Cần xử lý document nào trước? Có cần tạo goods issue 20 EA để “sửa” BIN-01 không?

### Đáp án tự đối chiếu

| Bài | Kết quả | Lý do |
|---|---|---|
| **A** | IM = **20 + 50 - 30 = 40 EA**; warehouse = **12 + 18 + 10 = 40 EA**; expected value = **40 × 80.000 = 3.200.000 VND**; khớp ba lớp | Nếu chỉ cộng hai bin lưu trữ (30 EA) sẽ bỏ sót **10 EA ở receiving**, tạo lệch giả |
| **B – trước post** | Book IM = 40 EA; warehouse book = 40 EA; physical = 38 EA; difference = **-2 EA** tương ứng **160.000 VND** theo giả định | Count difference chưa là bút toán đã ghi sổ |
| **B – sau post** | IM = warehouse = 38 EA; expected inventory value = **3.040.000 VND** | 3.200.000 - 160.000; điều chỉnh đúng quy trình phải liên kết chứng từ kho, MM và FI |
| **C** | **4.800.000 - 4.900.000 = -100.000 VND** | Cần kiểm tra scope G/L, valuation area, currency/ledger/kỳ, split valuation/price control, material ledger, posting thủ công và mapping trước khi kết luận |
| **D** | Tổng chênh lệch = **0 EA**; lệch theo bin lần lượt -20 và +20 EA | Kiểm tra/confirm WT chuyển 20 EA theo quy trình; **không tạo goods issue** vì tổng hàng không mất |

Nếu kết quả trên hệ thống khác đáp án mô phỏng, kiểm tra lại **đơn vị cơ sở, trạng thái giao dịch, thời điểm cut-off và cách định giá** trước khi thay dữ liệu chủ hoặc bút toán.

## 14. Mẫu biên bản đối chiếu dùng trong dự án

~~~text
RECON_ID:
As-of date/time + timezone:
Posting date range / fiscal period / ledger:
Company code / valuation area / plant:
Storage location / warehouse:
Material / base UoM / valuation type / currency:
Stock type / owner / special stock / batch:

IM opening:
IM posted receipts / issues / transfers / reversals:
IM closing quantity:

WM/EWM stock by bin/type/HU (avoid double count):
Open warehouse tasks / warehouse deliveries:
Staging / interim / pending queue:
WM/EWM explained quantity:
Physical count (if conducted):
Quantity difference by scope and by bin:

MM comparable stock value:
FI inventory G/L comparable balance:
Value difference and account mapping:

Evidence: material document / WT / HU / UD / accounting document:
Root cause classification:
Proposed handling / approval / document to post:
Reconciliation after posting:
Owner / timestamp / status:
~~~

Biên bản này giúp đội kho, MM, QM, FI/CO và IT tích hợp xem **cùng một khoản lệch** với cùng phạm vi. Nên lưu cả phương pháp chuyển đổi UoM và cách loại trừ stock không thuộc sở hữu, cùng lý do các dòng pending được xem là chênh lệch thời điểm.

## 15. Ghi nhớ cho SAP Functional

- **IM** quản lý **số lượng theo tổ chức và stock type**; **WM/EWM** quản lý **vị trí, tác vụ và HU**; **MM/FI** quản lý **giá trị theo đối tượng định giá và tài khoản**.
- Chênh lệch phải được so trên **cùng material, plant/sloc ↔ warehouse scope, owner, stock type, UoM, cut-off**; giá trị cần thêm **valuation area, ledger, currency và kỳ**.
- **Lệch bin không đồng nghĩa lệch tổng kho; lệch tổng warehouse không tự động đồng nghĩa thiếu hàng vật lý; lệch FI không tự động đồng nghĩa sai quantity**.
- Không cộng trùng quant, HU và WT; truy trạng thái **open task, staging, queue, GI/GR chưa hoàn tất** trước khi post bút toán điều chỉnh.
- Kiểm kê thiếu chỉ thay đổi IM/warehouse và giá trị **sau khi đã được xác minh, phê duyệt và hạch toán đúng luồng**; luôn đối chiếu lại sau posting.
- Với SAP_FUNCTIONAL, điểm kết thúc điều tra là **chứng từ nguồn, nguyên nhân đã xác minh và phép đối chiếu lại có thể tái hiện**, không phải việc ba màn hình tình cờ hiển thị cùng một con số.
