# Đối chiếu trạng thái delivery giữa ERP và hệ thống kho

## 1. Mục tiêu và bối cảnh

Trong mô hình doanh nghiệp có **SAP ERP hoặc SAP S/4HANA** kết nối với **SAP Extended Warehouse Management (EWM)**, SAP WM hoặc một **Warehouse Management System (WMS)** bên ngoài, cùng một đơn giao/nhận có thể mang trạng thái khác nhau tại cùng một thời điểm. Ví dụ: kho đã hoàn tất **goods issue (GI)** nhưng ERP chưa có material document; ERP báo đã **goods receipt (GR)** nhưng kho vẫn đang **putaway**; hoặc ERP có một outbound delivery nhưng kho đã chia thành nhiều delivery/handling unit để thực hiện.

Người làm **SAP_FUNCTIONAL** cần cấu hình và kiểm chứng quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; khi xuất hiện chênh lệch phải đối chiếu **dữ liệu chủ, chứng từ và bút toán** giữa các phân hệ để xác định đúng nguyên nhân. Trong chương **Đối chiếu tồn kho**, bài này tập trung vào **đối chiếu trạng thái delivery giữa ERP và hệ thống kho**: sự kiện nghiệp vụ, số lượng, trạng thái theo từng lớp, kết nối kỹ thuật và dấu vết hạch toán.

Sau bài, người học có thể:

1. Dựng chuỗi trạng thái **outbound** và **inbound**, phân biệt trạng thái trên ERP với trạng thái tác nghiệp trong kho.
2. Xây dựng khóa ghép delivery giữa hai hệ thống, kể cả trường hợp **split, partial confirmation, batch, HU** và đơn vị tính khác nhau.
3. Đo độ lệch giữa lượng đã giao/nhận thực tế ở kho và **lượng đã hạch toán trên ERP**, đồng thời phân biệt độ trễ tích hợp với sai lệch thực.
4. Chẩn đoán lỗi qua **document flow, warehouse tasks, queue/message, material document, FI/CO document** và ghi nhận cách xử lý an toàn.
5. Định nghĩa ma trận đối chiếu, bộ ca UAT và tiêu chí đóng sự cố có thể kiểm toán.

**Phạm vi và giới hạn:** phần giải thích kỹ nhất dùng mô hình SAP ERP/S/4HANA ↔ **SAP EWM**. Khi kho dùng WMS bên thứ ba, nguyên tắc đối chiếu tương tự nhưng giao tiếp có thể là **IDoc, API, middleware hoặc tệp tích hợp**, với tên trạng thái do từng nhà cung cấp quy định. Với SAP WM tích hợp bên trong ERP, ranh giới trạng thái và cơ chế truyền tin sẽ khác EWM phân tán. Chọn đúng kiến trúc thực tế trước khi áp dụng giao dịch và cách xử lý lỗi trong bài.

## 2. Trạng thái delivery không phải một cờ duy nhất

### 2.1. Năm lớp trạng thái cần tách riêng

| Lớp | Ví dụ trạng thái/câu hỏi | Nơi kiểm tra chính | Ý nghĩa khi đối chiếu |
|---|---|---|---|
| **1. Chứng từ ERP** | Delivery đã tạo, đã phân phối sang kho chưa? Header/item còn mở, bị khóa, bị hủy hay chia tách? | Outbound/inbound delivery, document flow trong ERP | Xác định **đơn vị yêu cầu** và chứng từ nguồn. |
| **2. Tác nghiệp kho** | WT đã tạo, picking/putaway chưa bắt đầu, một phần hay hoàn tất? Đã pack/load? | Warehouse request, warehouse task, HU, bin trong EWM/WMS | Phản ánh **việc xử lý vật lý hoặc tác nghiệp nội bộ**. |
| **3. Goods movement tại kho** | Kho đã post GI/GR, partial hay toàn bộ? Có reversal? | EWM outbound/inbound delivery, warehouse monitor và document flow | Cho biết **sự kiện hàng xuất/nhận được kho xác nhận**. |
| **4. Tích hợp** | Thông điệp xác nhận đã phát, đang chờ, lỗi hay đã được ERP xử lý? | qRFC, IDoc/API, PPF/application log tùy kiến trúc | Xác định **vì sao trạng thái giữa hai hệ thống chưa đồng bộ**. |
| **5. Hạch toán ERP** | ERP đã post GI/GR và tạo material document? Giá vốn/giá trị đã cập nhật? | Delivery document flow, material document, accounting document | **Mốc đối chiếu tồn kho sổ sách** và FI/CO. |

Không nên so sánh trực tiếp nhãn **Completed** ở EWM với nhãn **Completed** ở ERP nếu chúng nói về **hai khía cạnh khác nhau**. Ví dụ **Picking Completed** là hoàn tất nhặt hàng; **Goods Movement Completed** trên ERP liên quan xác nhận GI/GR và chứng từ hàng hóa. Giữa hai mốc có thể còn đóng gói, chất xếp, chất lượng, vận chuyển hoặc thông điệp tích hợp.

### 2.2. Khác biệt giữa trạng thái header và item

Một delivery có nhiều dòng. Header có thể phản ánh trạng thái tổng hợp **Not Started / Partially Completed / Completed**, trong khi từng item ở trạng thái khác nhau. Vì vậy:

- **Item 10** 60 EA đã GI hoàn tất, **item 20** 40 EA chưa GI ⇒ delivery tổng thể có thể vẫn **partial**.
- **Item 10** gồm nhiều batch split hoặc HU ⇒ một phần đã GI, một phần chưa.
- Hai bên có thể cập nhật trạng thái **vào thời điểm khác nhau**; phải đối chiếu bằng thời điểm sự kiện và thời điểm nhận message, không chỉ thời điểm người kiểm thử mở màn hình.

Các chữ mã trạng thái (ví dụ **A/B/C** ở một số trạng thái SAP Logistics) và nơi lưu status phụ thuộc trường cụ thể, header/item, release và solution. **Không tự ánh xạ “A ở ERP = A ở EWM”** khi chưa biết status field.

### 2.3. Mô hình giao tiếp quyết định cách đọc lệch

**EWM phân tán (decentralized):** ERP/S/4HANA thường phân phối thông tin delivery sang EWM. EWM xử lý warehouse requests và xác nhận một số thay đổi, partial GR/GI, split, reversal về ERP. Giao tiếp ERP–EWM trong mô hình chuẩn có thể dùng **qRFC bất đồng bộ**, nên có khoảng thời gian hợp lệ kho đã hoàn tất một bước nhưng ERP chưa cập nhật.

**EWM tích hợp trong S/4HANA (embedded):** quá trình vẫn có đối tượng LE delivery và EWM warehouse request; tùy chức năng có thể dùng xử lý nội bộ hoặc giao tiếp hàng đợi. Cần xem chính xác cấu hình triển khai; không suy ra rằng cùng một instance thì mọi status cập nhật tức thời.

**WMS bên thứ ba:** ERP có thể gửi delivery qua IDoc/API; WMS gửi pick confirmation, GR/GI hoặc shipment confirmation qua middleware. Dấu hiệu trạng thái **“sent”** trên middleware chỉ xác nhận thông điệp đã gửi ở một chặng, **không phải** bằng chứng ERP đã post material document.

**SAP WM cổ điển:** transfer order/picking và delivery quản lý tích hợp khác với EWM warehouse task. Kiểm tra transfer order/confirmation và delivery status theo kiến trúc WM, không tìm /SCWM/PRDO trong một hệ thống chỉ có WM.

## 3. Chuỗi chứng từ và mốc đối chiếu **outbound delivery**

### 3.1. Luồng từ bán hàng đến goods issue

~~~mermaid
flowchart TD
    A["ERP: Sales order / STO hoặc nhu cầu xuất khác"] --> B["ERP: Outbound delivery"]
    B --> C["Phân phối delivery sang EWM/WMS"]
    C --> D["Kho: outbound delivery order / warehouse request"]
    D --> E["Kho: tạo warehouse tasks / picking"]
    E --> F["Kho: xác nhận picking, packing, loading"]
    F --> G["Kho: post goods issue"]
    G --> H["Thông điệp GI confirmation về ERP"]
    H --> I{"ERP xử lý xác nhận thành công?"}
    I -->|Có| J["ERP: goods movement completed + material document"]
    I -->|Chưa/Lỗi| K["ERP vẫn mở hoặc partial; tra queue/log"]
    J --> L["Kiểm tài khoản/giá vốn khi hạch toán liên quan"]
~~~

**Outbound Delivery** của ERP/S/4HANA là chứng từ yêu cầu giao cho người nhận. EWM có thể tạo **outbound delivery request (ODR)** và **outbound delivery order (ODO)** để tổ chức xử lý trong kho; **outbound delivery** phía EWM phục vụ giao hàng và xác nhận GI theo cơ chế cụ thể. Những chứng từ này có thể có **số nội bộ khác nhau**.

Các mốc chính:

1. **Delivery created:** ERP có yêu cầu giao hàng, chưa chứng minh kho đã nhận message.
2. **Distributed/received:** EWM/WMS đã nhận và tạo warehouse request tương ứng; chứng từ đang được xử lý là một bằng chứng, chưa phải hàng đã được lấy.
3. **Picking planned/in progress/partial/complete:** WT được tạo/xác nhận theo lượng thực nhặt. **Picking Complete không tự tạo material document GI**.
4. **Packed/staged/loaded:** HU và bãi tập kết/xe đã được cập nhật. Một số bước là tùy chọn, hoặc không được gửi về ERP ngay.
5. **GI posted in warehouse:** kho ghi nhận sự kiện xuất hàng; ở giải pháp tích hợp, thông tin được truyền về ERP để tạo/cập nhật GI.
6. **ERP GI posted:** ERP đã nhận và post đúng sự kiện; document flow có material document và thay đổi tồn IM. Đây là bằng chứng chốt phần **book inventory** của nghiệp vụ này.
7. **PGI reversal:** nếu hủy GI, phải kiểm xem **reversal event** đã thực hiện và đồng bộ **ở cả hai phía** hay chưa, đồng thời đối chiếu chứng từ đảo/hạch toán liên quan.

Ví dụ: **ERP thấy picking chưa completed** trong khi EWM đã confirmed toàn bộ WT, nhưng GI chưa post. Đây có thể là khác biệt về **chính sách update trạng thái picking** ở ERP và thời điểm xác nhận; chưa phải bằng chứng thiếu hàng hoặc lỗi tài khoản. Ngược lại, **EWM đã post GI** nhưng **ERP chưa có GI material document** sau thời hạn đồng bộ là vấn đề tích hợp/hạch toán cần truy vết.

### 3.2. Bảng ánh xạ trạng thái tham chiếu outbound

| Trạng thái nghiệp vụ chuẩn hóa | ERP có thể thấy | EWM/WMS có thể thấy | Điều kiện cần xác minh |
|---|---|---|---|
| **OB-01 – Chờ phân phối** | Outbound delivery created | Chưa tìm được ODO | Kiểm routing, warehouse assignment, message outbound, mapping số. |
| **OB-02 – Đã phân phối** | Delivery chưa GI | ODO đã tạo, chưa picking | Cặp document reference đúng, item/quantity khớp. |
| **OB-03 – Đang picking** | GI chưa post; trạng thái picking có thể chưa đồng bộ | WT open/partial confirmed | Lượng WT planned, confirmed, exception/pick denial. |
| **OB-04 – Picking hoàn tất** | GI có thể vẫn chưa post | WT picking complete, pack/load có thể chưa hoàn tất | Không dùng picking completed để suy GI. |
| **OB-05 – Kho đã GI, ERP chờ** | Chưa có material document GI mới | GI posted/confirmed | Kiểm gửi/nhận confirm, queue, lỗi chứng từ. |
| **OB-06 – GI đối chiếu xong** | GI posted; document flow và material document hợp lệ | GI posted cùng lượng | Đối chiếu item, batch, UoM, số lượng và thời điểm. |
| **OB-07 – GI từng phần** | Partial GI hoặc delivery split/backorder theo cơ chế | Một số item/HU đã GI, phần còn lại mở | Tổng quantity **theo cùng đơn vị** và quan hệ split. |
| **OB-08 – Hủy GI đang đồng bộ** | GI chưa đảo hoặc đã có chứng từ đảo | GI reversal đã bắt đầu/hoàn tất | Đối chiếu reversal chain; không tạo GI mới tùy tiện. |

Các mã **OB-01...OB-08 là nhãn phân tích do bài học đặt ra**, không phải status code của SAP. Từng dòng là **kỳ vọng theo nghiệp vụ**, không phải quy tắc chuyển trạng thái một-một cho mọi release.

### 3.3. Những biến thể outbound phải tính đến

- **Short pick/pick denial:** lượng nhặt thực tế thấp hơn delivery. WMS có thể gửi yêu cầu giảm lượng giao, báo ngoại lệ hoặc chia phần giao còn lại theo quy trình. Không tự đánh dấu ERP completed cho toàn bộ lượng ban đầu.
- **Batch split/handling units:** một item ERP có thể tương ứng nhiều subitem/HU hoặc nhiều đường xuất kho; phải tổng hợp đúng quan hệ.
- **Delivery split:** từ một delivery ERP có thể phát sinh những chứng từ liên hệ sau thao tác split tại kho. Ghép số ERP ban đầu với một số WMS duy nhất dễ tạo “delivery thất lạc” giả.
- **STO và chuyển kho:** outbound có thể là xuất chuyển nội bộ; hạch toán GI, stock in transit và inbound ở nơi nhận khác quy trình bán hàng.
- **Loading/transportation:** trạng thái loaded/leave yard **không đồng nghĩa** đã PGI trên ERP nếu quy trình không đặt GI đúng tại mốc đó.
- **Shipment/billing:** PGI và billing là nghiệp vụ khác nhau; billing có thể có điều kiện riêng hoặc ở một số kịch bản đặc biệt diễn ra trước GI. Không kết luận trạng thái giao hàng chỉ từ hóa đơn.

## 4. Chuỗi chứng từ và mốc đối chiếu **inbound delivery**

### 4.1. Luồng nhập kho cơ bản

~~~mermaid
flowchart TD
    A["ERP: PO/ASN hoặc chứng từ nhập"] --> B["ERP: Inbound delivery"]
    B --> C["Phân phối inbound delivery/notification sang kho"]
    C --> D["EWM: inbound delivery nhận được"]
    D --> E["Xe đến, dỡ hàng, kiểm quantity/batch/HU"]
    E --> F["EWM: GR từng phần hoặc toàn bộ"]
    F --> G["Thông điệp GR confirmation về ERP"]
    G --> H{"ERP xử lý GR thành công?"}
    H -->|Có| I["ERP: material document GR và cập nhật IM"]
    H -->|Chưa/Lỗi| J["ERP chưa ghi nhận đủ: tra queue/log"]
    F --> K["EWM: WT putaway tới bin cuối"]
    I --> L["Đối chiếu GR theo chứng từ và trạng thái tồn"]
    K --> L
~~~

**Inbound Delivery** là cơ sở cho hàng nhận từ nhà cung cấp, từ nhà máy khác hoặc một nguồn nghiệp vụ được hỗ trợ. EWM có thể nhận **inbound delivery notification**, tạo inbound delivery và post **GR toàn bộ hoặc từng phần**. Theo thiết kế quy trình, GR có thể thực hiện ở cửa kho, trên delivery, HU, warehouse monitor hoặc được kích hoạt từ một bước xác nhận WT.

Phải tách hai câu:

- **Đã nhận hàng vào kho về mặt GR chưa?** Đối chiếu GI/GR event và material document ERP.
- **Đã putaway xong chưa?** Đối chiếu WT đưa hàng tới bin đích và trạng thái putaway tại EWM.

Một inbound delivery có thể **GR completed** nhưng **putaway incomplete**. Điều này thường hợp lệ: hàng đã được nhận và hạch toán nhưng còn ở receiving area hoặc staging/bin tạm. Tương tự, một inbound có GR một phần thì phần còn lại vẫn mở dù HU đầu tiên đã cất vào bin.

### 4.2. Bảng ánh xạ trạng thái tham chiếu inbound

| Trạng thái chuẩn hóa | ERP có thể thấy | EWM/WMS có thể thấy | Phân biệt bằng gì? |
|---|---|---|---|
| **IB-01 – Đã tạo, chưa phân phối** | Inbound delivery created | Chưa có inbound request/notification | Message outbound, warehouse routing, document mapping. |
| **IB-02 – Đã nhận yêu cầu** | Chưa GR | Inbound delivery đã tạo, chờ arrival/unloading | Đúng vật tư, số lượng, plant, batch, UoM. |
| **IB-03 – GR từng phần** | Partial GR sau khi ERP nhận confirmation | Một phần HU/quantity đã GR | So GR cumulative, open qty và thông điệp partial. |
| **IB-04 – Kho GR hoàn tất, ERP chờ** | Chưa có material document GR tương ứng | GR posted đầy đủ ở EWM | Queue/event GR confirmation đã xử lý hay lỗi? |
| **IB-05 – ERP GR đầy đủ** | GR completed; material document tồn tại | EWM GR completed | So document items, accepted qty, loại tồn và ngày hạch toán. |
| **IB-06 – Putaway còn mở** | ERP GR có thể đã completed | WT putaway open/partial | **Không đồng nhất** putaway incomplete với GR chưa hạch toán. |
| **IB-07 – GR đảo/điều chỉnh** | GR reversal document có thể đang chờ | EWM đã reverse/correct GR | Kiểm reversal sequence và lượng ròng. |

Nhãn **IB-01...IB-07** chỉ để lập báo cáo đối chiếu. Không ghi chúng vào hệ thống như mã SAP chuẩn.

### 4.3. Kiểm soát riêng cho inbound

**Partial GR:** Giả sử delivery dự kiến **120 EA**, kho nhận hai đợt **80 EA** và **40 EA**. Nếu thiết kế gửi từng lần, ERP có thể lần lượt ghi **80** rồi **40**. Nếu thiết kế gửi một lần sau khi hoàn tất, ERP sẽ chưa phản ánh partial trong khoảng thời gian hợp lệ. Luôn xác nhận **cấu hình thời điểm xác nhận GR** trước khi gắn nhãn lỗi.

**GR theo HU:** Khi kho đăng nhận theo handling unit, một số HU đã GR và HU khác chưa; lượng đã nhận phải lấy từ sự kiện GR thực tế, **không phải** chỉ từ số HU đã có trên delivery.

**Receipt vs putaway:** ERP có thể phản ánh goods receipt ở khu vực **Received on Dock (ROD)**, sau đó EWM chuyển tới **Available for Sale (AFS)** nếu doanh nghiệp triển khai hai storage location; trường hợp này có thêm posting change/stock transfer liên quan. Không coi chênh vị trí hoặc stock type là GR bị thiếu khi lượng tổng đã đúng.

**Trả hàng và sản xuất:** Inbound từ customer return hoặc sản xuất có thể có tham chiếu khác PO/ASN và quy tắc quality/stock khác. Phải xác định **loại inbound** trước khi so với receipt dự kiến.

## 5. Chọn đúng **khóa ghép** trước khi so trạng thái

Kết quả đối chiếu chỉ đáng tin khi hai dòng thực sự nói về **cùng một lượng vật tư và cùng giao dịch nghiệp vụ**.

| Thuộc tính | Dùng làm gì | Nguyên nhân ghép sai thường gặp |
|---|---|---|
| **ERP delivery number + item** | Khóa chứng từ nguồn của ERP | Chỉ ghép header làm mất item partial. |
| **EWM document ID + document category + item** | Nhận diện ODR/ODO/inbound delivery của kho | Một reference có nhiều loại đối tượng EWM, số nội bộ khác ERP. |
| **ERP reference/external reference** | Nối các đối tượng qua hệ thống | Kho có delivery split, một ERP delivery ↔ nhiều chứng từ kho. |
| **Predecessor/successor/document flow** | Truy từ SO/STO/PO, delivery, GI/GR, split, reversal | Sai lệch giả do không theo quan hệ chứng từ phát sinh. |
| **Material/product + plant + storage location/warehouse** | Đúng vật tư, đúng nơi quản lý | Một mã vật tư tồn ở nhiều plant, nhiều kho hoặc hệ thống định danh khác. |
| **Batch / serial / HU / subitem** | Đối chiếu số lượng/định danh chi tiết | Batch split và HU split làm nhân bản dòng nếu join sai. |
| **Base UoM và conversion factor** | Chuẩn hóa lượng từ BOX/PALLET sang EA/KG... | Đơn vị thay thế và rounding gây lệch số giả. |
| **Event type + posting status + timestamp** | Phân biệt pick confirm, GR/GI, reversal, message sent/received | Gộp nhiều event cùng delivery thành một trạng thái không xác định. |
| **Movement/material document + item + year** | Bằng chứng IM đã post trên ERP | Status “completed” không đủ để đối chiếu đã ghi sổ. |

### 5.1. Quy tắc ghép

1. **Ghép theo khóa tham chiếu công bố trong giao diện**, rồi kiểm **document flow** trên cả hai hệ thống. Khi EWM tạo ODO riêng, dùng **ERP delivery reference** để nối, không đoán số EWM phải bằng số ERP.
2. **Ghép ở mức item** sau khi xử lý **batch split, delivery split, HU split** và các trường hợp item ERP có nhiều item kho.
3. **Chuẩn hóa đơn vị** sang **base UoM** đã xác minh; ghi conversion factor cụ thể và làm tròn nhất quán.
4. **Phân biệt quantity field**: requested/delivery qty, open qty, WT planned, WT confirmed picked, posted GI/GR, reversed GI/GR và received/issued **net qty**.
5. **Đối chiếu cùng time cutoff**. Nếu EWM ghi lúc **16:00:00** nhưng ERP nhận queue lúc **16:00:18**, ảnh chụp ERP **16:00:10** không phải lỗi đối chiếu vĩnh viễn.
6. **So tổng lượng theo cùng nhóm tham chiếu** rồi drill down tới item/batch/HU khi có mismatch; không cộng các bản sao do join một-nhiều.

### 5.2. Cách tính lượng đã hạch toán và độ lệch

Đối với một nhóm item đã ghép hợp lệ, ở **cùng thời điểm chốt**:

~~~text
Kho_GI_ròng = Tổng GI đã post ở kho - Tổng GI reversal ở kho
ERP_GI_ròng = Tổng GI đã post ERP - Tổng reversal GI đã post ERP
Lệch_GI     = Kho_GI_ròng - ERP_GI_ròng

Kho_GR_ròng = Tổng GR đã post ở kho - Tổng GR reversal ở kho
ERP_GR_ròng = Tổng GR đã post ERP - Tổng reversal GR đã post ERP
Lệch_GR     = Kho_GR_ròng - ERP_GR_ròng

ERP_GI_còn_thiếu_theo_kho = max(0, Kho_GI_ròng - ERP_GI_ròng)
ERP_GR_còn_thiếu_theo_kho = max(0, Kho_GR_ròng - ERP_GR_ròng)
~~~

Công thức trên là **phép so sánh sự kiện cùng nghiệp vụ**, không phải công thức so tồn tổng của toàn plant. Với một số luồng đặc thù **GR được post ở ERP trước rồi gửi EWM**, chiều nguồn sự kiện sẽ đảo; xác định **posting owner** trước khi gọi “lệch”. Giá trị âm nghĩa ERP ghi nhiều hơn sự kiện đã xác minh ở kho; cần kiểm tra **đảo chứng từ, duplicate, khác cutoff, mapping thiếu hoặc posting không qua WMS**, không tự kết luận thừa hàng thực tế.

### 5.3. Không dùng “delivery quantity – picked” như lượng đã GI

Ví dụ delivery **100 EA**, kho đã pick **90 EA**, đã pack **90 EA**, nhưng **chưa post GI**:

~~~text
Requested delivery quantity = 100 EA
Picked quantity            =  90 EA
Warehouse GI posted        =   0 EA
ERP GI posted              =   0 EA
Lệch GI theo posting       =   0 EA
Phần chưa pick             =  10 EA
~~~

Đây là **thiếu hoàn tất tác nghiệp**, **không phải lệch hạch toán GI**. Đối chiếu đúng phải báo hai chỉ số khác nhau: **10 EA chưa pick** và **0 EA lệch GI**.

## 6. Ba tình huống tính toán và truy vết

### 6.1. Outbound: kho đã xuất nhưng ERP chưa nhận đủ GI

**Dữ liệu mô phỏng, độc lập với các ví dụ khác:** ERP có outbound delivery **OD-7001**, item **10**, vật tư **FG-01**, plant **VN01**, base UoM **EA**, quantity **100 EA**. EWM xử lý một phần và có hai xác nhận GI ở cùng item gốc:

| Sự kiện | Quantity (EA) | Trạng thái tại thời điểm đối chiếu | Bằng chứng |
|---|---:|---|---|
| ERP delivery yêu cầu | 100 | Created/distributed | ERP delivery item 10. |
| EWM pick confirm | 90 | Picking partial | WT confirmed; còn 10 EA chưa pick. |
| EWM GI lần 1 | 70 | GI posted | Warehouse GI event **GI-W1**. |
| EWM GI lần 2 | 20 | GI posted | Warehouse GI event **GI-W2**. |
| ERP nhận GI-W1 | 70 | Posted | ERP material document **MD-E1**. |
| ERP nhận GI-W2 | 0 | Thông điệp thứ hai còn lỗi/chờ | Queue/message log tham chiếu **GI-W2**. |

Tại cùng thời điểm chốt:

~~~text
EWM GI ròng         = 70 + 20 = 90 EA
ERP GI ròng         = 70      = 70 EA
Lệch GI             = 90 - 70 = 20 EA
Chưa pick           = 100 - 90 = 10 EA
Chưa GI tại kho     = 100 - 90 = 10 EA
~~~

**Hai vấn đề tách biệt:** **20 EA** là lượng GI đã có bằng chứng ở kho nhưng chưa được ERP post; **10 EA** là phần delivery vẫn chưa xuất kho. Không được gọi cả **30 EA** là “GI bị mất”. Nếu có delivery split hoặc partial confirmation, cần kiểm cặp event/item mới và cách ERP ghi lượng còn mở; ví dụ ở trên dùng tổng theo tham chiếu **OD-7001/item 10** sau chuẩn hóa.

**Hướng điều tra:**

1. Trong ERP, kiểm document flow, item status và material document **MD-E1** để xác nhận đã ghi 70 EA; không chỉ đọc header “Partial”.
2. Trong EWM, kiểm GI-W1 và GI-W2 đã **post thực sự** và chưa bị reversal; so batch/UoM và ERP reference.
3. Theo message/queue của GI-W2 sang ERP, đọc lỗi xử lý hoặc trạng thái chờ. Nếu chặn bởi dữ liệu item/batch/serial, sửa nguyên nhân theo quy trình rồi **retry đúng message** có kiểm soát.
4. Sau khi ERP xử lý thành công, phải có GI ròng ERP **90 EA**, khi đó **Lệch GI = 0**. Phần **10 EA** vẫn mở/chờ xử lý theo quyết định giao bổ sung, backorder, giảm lượng hoặc split được phê duyệt.

**Không** cố sửa status ERP thành Complete hoặc tạo một goods issue thủ công **20 EA** chỉ để “khớp số”; thao tác đó có thể gây posting trùng khi thông điệp cũ được gửi lại.

### 6.2. Inbound: GR partial và putaway partial là hai trạng thái hợp lệ

**Tình huống khác:** ERP có inbound delivery **ID-3101**, item **10**, vật tư **RM-02**, plant **VN01**, số lượng dự kiến **120 EA**. EWM nhận hàng thành hai đợt. Tại mốc đối chiếu **T1**, kho đã GR **80 EA**, mới putaway **50 EA**; còn **40 EA** chưa đến. GI/GR confirmation cho 80 EA chưa xử lý ở ERP do queue đang lỗi.

| Chỉ số tại T1 | EWM | ERP | Đánh giá |
|---|---:|---:|---|
| Inbound delivery yêu cầu | 120 EA | 120 EA | Khớp yêu cầu. |
| GR đã post ròng | **80 EA** | **0 EA** | **Lệch GR = 80 EA**, tra thông điệp GR. |
| Lượng chưa GR | 40 EA | ERP chưa có thông tin GR đã hạch toán | Phần hàng chưa đến, không được tự nhập 40 EA. |
| Putaway vào bin cuối | 50 EA | Không nhất thiết có status tương đương trên ERP | Chỉ số kho, không dùng để tính GR đã post. |
| Đã GR nhưng chưa putaway | **30 EA** | Không quy trực tiếp về lệch GR | 80 − 50 = **30 EA** đang ở staging/bin tạm (theo giả định). |

Sau khi xử lý **message GR 80 EA** thành công, ERP có material document tương ứng **80 EA**, **Lệch GR = 0** tại thời điểm T1; delivery còn mở **40 EA**, kho còn putaway **30 EA**. Đây là trạng thái hợp lệ và có thể tồn tại đến khi đợt hàng tiếp theo đến.

Tại T2, EWM post thêm GR **40 EA** và ERP đã nhận đủ, tổng GR ròng của hai phía đều **120 EA**. Nếu EWM mới putaway tổng **90 EA** thì inbound GR có thể đã Completed trong khi **30 EA vẫn chưa putaway**; không coi trạng thái putaway chưa completed là thiếu GR.

### 6.3. Reversal: trạng thái hai phía lệch vì thông điệp đảo còn chờ

**Tình huống độc lập:** outbound delivery **OD-7002**, item 10 đã GI 50 EA ở cả ERP và EWM. Sau đó EWM đảo **10 EA** theo quy trình được hỗ trợ, nhưng ERP chưa xử lý reversal:

~~~text
EWM GI ròng = 50 - 10 = 40 EA
ERP GI ròng = 50 -  0 = 50 EA
Lệch GI     = 40 - 50 = -10 EA
~~~

Kết quả âm **không tự chứng minh ERP đã giao thừa vật lý**. Trước tiên cần kiểm reversal document ở EWM, thông điệp ngược về ERP, thời điểm hạch toán và có hay không bước billing/cancel billing liên quan. Sau khi reversal được ERP ghi nhận **10 EA**, lượng ERP GI ròng còn **40 EA** và lệch về **0**.

**Lưu ý nghiệp vụ:** không phải mọi kịch bản cho phép đảo riêng một phần GI tùy ý. Nếu nhiều delivery được post trong một material document hoặc có quy tắc all-or-nothing, phạm vi đảo sẽ bị giới hạn. Bài toán dùng quantity 10 EA để giải thích **phép đối chiếu ròng**, không yêu cầu người học cố thực hiện partial reversal trong hệ thống không hỗ trợ.

## 7. Công cụ và bằng chứng kiểm chứng theo hệ thống

### 7.1. SAP ERP / SAP S/4HANA

| Mục cần kiểm | Giao dịch/công cụ phổ biến | Bằng chứng lấy ra |
|---|---|---|
| Outbound delivery | **VL03N**, trạng thái header/item, document flow; app Fiori tương đương | Delivery/item, quantity, plant, shipping point, picking/GI status, split references. |
| Inbound delivery | **VL33N** hoặc app phù hợp | Inbound/item, PO/ASN reference, GR status, lượng đã nhận. |
| Material document | Từ **document flow**, **MB51** ở hệ thống hỗ trợ, hoặc ứng dụng xem material documents | Material document number, **fiscal year**, item, posting date, movement, quantity, material/plant/SLoc/batch. |
| Bản ghi delivery trên tầng dữ liệu | Thường gặp **LIKP** (header), **LIPS** (item), luồng chứng từ **VBFA** khi áp dụng | Chỉ dùng đọc/đối chiếu theo quyền và định nghĩa release; tránh join làm nhân số lượng. |
| Trạng thái trong ECC/S/4HANA | Trường status trong app/API; các bảng/trường cũ như **VBUK/VBUP** (ECC) và cách lưu mới trong S/4HANA | **Xác định status field đúng release**; không dùng một truy vấn bảng cũ cho mọi hệ thống. |
| FI/CO liên quan | Accounting document gắn material document, màn hình display phù hợp | Giá trị/tài khoản/posting date và reversal, khi phát sinh hạch toán. |

**Điểm mấu chốt:** material document, posting date và quantity của movement là bằng chứng ERP đã post. Trạng thái “processing completed” của một activity hoặc việc message đã được nhận chưa đủ để chứng minh GI/GR đã đi vào **Inventory Management (IM)**.

### 7.2. SAP EWM

| Mục cần kiểm | Giao dịch/công cụ phổ biến | Cần chụp/ghi lại |
|---|---|---|
| Outbound delivery order | **/SCWM/PRDO**; ODR/FD khi quy trình sử dụng | ERP reference, ODO/item, warehouse number, quantity, GI status, split. |
| Inbound delivery | **/SCWM/PRDI**; notification khi dùng | ERP reference, inbound item, GR status, HU/batch và quantity. |
| Warehouse Monitor | **/SCWM/MON** hoặc app tương đương | Delivery/ODO, WT open/confirmed, stock, bin, HU, exception và thời điểm. |
| Picking / putaway | Warehouse tasks và warehouse orders, confirmation log | Planned/confirmed quantity, bin nguồn/đích, partial/exception. |
| Packing / loading | HU, TU, loading status, document flow | Hàng đã pack/load chưa; số HU và batch. |
| Goods movement | Giữa delivery, document flow, warehouse/posting status, reversal | Sự kiện GI/GR có thật, quantity ròng, số tham chiếu gửi ERP. |
| Thông điệp tích hợp | qRFC message/queue, PPF action, application log theo release | Source event, message ID/queue, trạng thái truyền, lỗi, lần xử lý. |

Giao diện **/SCWM/PRDO** thường cho outbound delivery order, **/SCWM/PRDI** cho inbound delivery; **/SCWM/MON** phục vụ drill down tới WT/HU/stock. Ở release hoặc triển khai dùng Fiori, tên và đường dẫn chức năng có thể khác. Một số đối tượng như **outbound delivery request**, **outbound delivery order** và **outbound delivery** là các document category **khác nhau** trong EWM; ghi đúng loại trên bằng chứng.

### 7.3. Giao tiếp ERP ↔ kho: qRFC, PPF, IDoc, API

| Tích hợp | Kiểm tra ở đâu | Cách giải thích |
|---|---|---|
| **qRFC chuẩn cho EWM phân tán** | **SMQ1** (outbound queue), **SMQ2** (inbound queue) ở **đúng hệ thống gửi/nhận** | LUW/message đang chờ, lỗi ứng dụng, tắc hàng đợi hay đã xử lý. Kiểm cả hai chiều ERP→EWM và EWM→ERP. |
| **PPF/application processing** | PPF action/log trong delivery EWM, **SPPFP** hoặc công cụ quản trị thích hợp, **SLG1** khi ứng dụng có ghi log | Hệ thống đã lên lịch/thực thi hành động gửi xác nhận hay chưa, lỗi tại bước nào. |
| **IDoc/ALE với WMS bên thứ ba** | **WE02/WE05**, công cụ xử lý **BD87** khi phù hợp và có quyền | IDoc đã được tạo/gửi/nhận/xử lý ở bên nào; mã trạng thái IDoc cần được giải thích đúng. |
| **API/middleware** | Monitor tích hợp được triển khai: SAP Integration Suite, middleware hoặc ứng dụng WMS | Correlation ID, request/response, HTTP status, retry, xử lý business object ở phía đích. |
| **Kho nội bộ WM / embedded EWM** | Monitor tác nghiệp và cơ chế log phù hợp của release | Xác định có hay không bước truyền liên hệ thống trước khi quy lỗi cho qRFC/IDoc. |

**Không dùng thành công ở một chặng để suy thành công toàn tuyến.** Ví dụ middleware trả HTTP thành công chỉ cho biết request được tầng nào đó chấp nhận. Phải có bằng chứng đối tượng delivery được cập nhật hoặc material document được post ở ERP.

### 7.4. Thứ tự truy vết một giao dịch sai lệch

~~~mermaid
flowchart TD
    A["Delivery ERP và item có số lượng/plant đúng?"] --> B{"Tìm được document liên hệ trong kho?"}
    B -->|Không| C["Kiểm phân phối, queue/IDoc/API, routing và mapping số"]
    B -->|Có| D{"Kho đã thực hiện GR/GI hay mới pick/putaway?"}
    D -->|Chưa GR/GI| E["Điều tra nghiệp vụ, WT, HU, batch, block/exception"]
    D -->|Đã GR/GI| F{"ERP có material document tương ứng?"}
    F -->|Không| G["Theo confirmation message, queue, PPF/log, lỗi post"]
    F -->|Có| H{"Lượng ròng + batch/UoM + posting time khớp?"}
    H -->|Không| I["Kiểm partial, split, reversal, duplicate và đơn vị"]
    H -->|Có| J["Kiểm status cập nhật sau post, FI/CO và đóng đối chiếu"]
~~~

**Quy tắc an toàn khi sửa lỗi:** giải quyết nguyên nhân ở chứng từ hoặc interface owner; chỉ retry/reprocess **đúng message id** khi đã xác minh đích **chưa post** giao dịch ấy, interface có xử lý idempotent hoặc có hướng dẫn replay an toàn, và có người chịu trách nhiệm phê duyệt. Không xóa queue, sửa trực tiếp status database, tạo lại delivery hay post tay để ép hai hệ thống khớp mà bỏ qua lịch sử.

## 8. Phân loại sai lệch và hướng xử lý

| Dấu hiệu | Nhóm nguyên nhân có thể | Cách kiểm tra ưu tiên | Hành động được cân nhắc |
|---|---|---|---|
| ERP có delivery, EWM không thấy | Chưa phân phối, mapping warehouse, queue outbound lỗi, loại chứng từ không nằm trong phạm vi | ERP document flow/distribution và queue/message ERP→EWM | Sửa phân phối hoặc dữ liệu nguồn, tái xử lý có kiểm soát. |
| EWM có ODO nhưng ERP không có số tương ứng trong bộ lọc | ODO dùng số nội bộ khác, delivery split, lọc thiếu warehouse/date | ERP reference, document flow và split relationship | Sửa khóa ghép/bộ lọc đối chiếu. |
| EWM Picking Completed, ERP GI Open | Chưa post GI, hoặc thông tin picking không đồng bộ theo quy trình | EWM GI event, GI/ERP material document | Tiếp tục nghiệp vụ GI nếu đủ điều kiện; chưa coi là lỗi hạch toán. |
| EWM GI Completed, ERP GI Open | Confirmation queue chưa gửi/nhận, lỗi post ở ERP, trễ đồng bộ | EWM GI event, qRFC/PPF, ERP material document | Sửa lỗi interface, retry theo hướng dẫn rồi đối chiếu lại. |
| ERP GI partial, EWM GI complete | Một số event còn chờ, delivery/batch split chưa map, đảo/điều chỉnh khác ngày | Cộng lượng GI ròng theo tất cả item/split và message | Phân biệt mismatch thật với dữ liệu join thiếu; xử lý từng event. |
| ERP GI Completed, EWM vẫn còn WT open | WT ngoại lệ, item khác, status stale hoặc ERP được post ngoài luồng | ERP material doc, EWM WT/HU, source event | Kiểm lỗi luồng và có thể cần kiểm soát bù trừ; không đóng WT giả. |
| ERP inbound GR chưa có, EWM GR posted | GR confirmation lỗi/chờ, cấu hình gửi theo partial/full | EWM GR document, queue sang ERP, tính thời điểm gửi | Kiểm cấu hình confirmation và event; xử lý message nếu cần. |
| ERP GR Completed, EWM Putaway Open | GR hạch toán xong nhưng chưa cất vào bin cuối | EWM WT putaway và stock/bin | Theo dõi việc cất hàng, không điều chỉnh GR nếu lượng khớp. |
| ERP 100 EA, WMS 10 BOX | UoM/conversion khác, pack spec, làm tròn | Material base UoM, conversion 1 BOX = ? EA | Chuẩn hóa lượng và kiểm packaging/master data. |
| Số item ERP ít hơn EWM | Batch split, HU split, delivery split, subitem | Parent reference, item category và document flow | Aggregate theo parent + batch khi cần. |
| ERP hơn WMS 10 EA sau reversal | Event reversal ở kho chưa gửi hoặc ERP còn posting gốc | Chứng từ đảo, queue reversal, material doc đôi | Đồng bộ đúng chuỗi đảo, kiểm hạch toán. |
| Hai hệ thống đều “Completed” nhưng lượng lệch | Trạng thái tổng hợp che partial/split, dữ liệu master sai hoặc posting trùng | Quan hệ item, movement ròng, thời điểm | Điều tra tại mức movement/event; status chỉ là tín hiệu phụ. |
| Thông điệp lặp/duplicate | Retry sau timeout, không có correlation/idempotency hoặc replay sai | Message ID, ERP material document references, execution log | Ngừng replay tùy tiện; xác nhận giao dịch đã post trước khi xử lý lại. |

### 8.1. Phân biệt năm loại lệch khi báo cáo

1. **Timing mismatch:** hai bên phản ánh cùng một event nhưng khác thời điểm; chưa vượt ngưỡng SLA đồng bộ đã thỏa thuận.
2. **Processing mismatch:** picking/putaway, pack/load và GI/GR là các bước khác nhau nên tên trạng thái có vẻ lệch nhưng nghiệp vụ đúng.
3. **Mapping mismatch:** số delivery, item, batch, HU, UoM hoặc split làm dữ liệu đối chiếu sai.
4. **Integration mismatch:** event ở nguồn đã được post nhưng thông điệp chưa hoàn tất ở hệ đích.
5. **Posting mismatch:** hai phía thực sự khác lượng ròng đã hạch toán; có thể là reversal thiếu, duplicate, posting bypass, dữ liệu chứng từ sai hoặc mất event.

**Mỗi sự cố nên được gắn đúng một nguyên nhân chính** sau khi có chứng cứ; nếu có nhiều nguyên nhân độc lập, tách ticket. Không nên ghi “ERP/WMS lệch status” làm root cause vì đó mới là triệu chứng.

### 8.2. Ngưỡng và thời điểm đối chiếu

Thiết kế job đối chiếu cần có:

- **Time cutoff:** ví dụ cùng một thời điểm chụp dữ liệu và quy tắc xử lý event gần cutoff; dùng múi giờ chuẩn (UTC hoặc múi giờ nhà máy) để so.
- **Synchronization grace period:** khoảng trễ hợp lệ do kiến trúc/đặc thù vận hành xác nhận; **không tự đặt 5/15 phút cho mọi hệ thống**.
- **Business SLA:** ưu tiên các delivery đã ship/PGI và các sự kiện GR/GI liên quan chốt ca, chốt ngày hoặc kỳ kế toán.
- **Mức nghiêm trọng:** chênh số lượng đã hạch toán khác 0, message lỗi lâu hơn SLA, hoặc reversal chưa đồng bộ trước kỳ khóa sổ thường cần xử lý ưu tiên.
- **Ngày tạo, ngày post và ngày nhận message:** ba thời điểm khác nhau. Delivery tạo hôm qua, GI hôm nay và ERP post ngày hôm sau có thể lệch reporting period.

Một báo cáo đối chiếu tốt có cột **as-of timestamp, source event timestamp, destination posting timestamp, age**, để người kiểm toán phân biệt tồn đọng thực với ảnh chụp khác thời điểm.

## 9. Mẫu bảng đối chiếu đủ để tái hiện

### 9.1. Cấu trúc hàng dữ liệu

Mỗi dòng nên đại diện **một nhóm tham chiếu rõ ràng**: ERP delivery/item hoặc nhóm split đã chuẩn hóa, theo một chiều inbound/outbound.

| Trường | Ví dụ | Vai trò |
|---|---|---|
| Direction / ERP system / warehouse | OUT / ERP01 / WH01 | Xác định chiều và hệ. |
| ERP delivery/item | OD-7001 / 10 | Khóa truy về ERP. |
| Warehouse document(s)/item(s) | ODO-W1 / 10; split ODO-W2 / 20 | Tập các đối tượng liên hệ trong kho. |
| Material/plant/batch/UoM | FG-01 / VN01 / B-01 / EA | Điều kiện ghép và đơn vị. |
| Requested delivery qty | 100 EA | Lượng yêu cầu ban đầu tại mốc đang xét. |
| WT picked/putaway qty | 90 EA | Chỉ số tác nghiệp, **không** dùng như lượng GI/GR. |
| EWM GR/GI net | 90 EA | Lượng sự kiện được kho post ròng. |
| ERP GR/GI net | 70 EA | Lượng có material document ở ERP sau trừ reversal. |
| Delta net | +20 EA | Phần sự kiện kho đã có nhưng ERP chưa phản ánh. |
| Warehouse status / ERP status | GI posted / GI partial | Status từng phía, kèm cấp header/item. |
| Message id / queue / error | GI-W2 / queue đang lỗi | Dấu vết điều tra. |
| Posting/material document | MD-E1; chưa có cho GI-W2 | Bằng chứng ERP. |
| Event/cutoff timestamps | T_event, T_cutoff | Kiểm soát khác mốc thời gian. |
| Owner / cause / next action | Integration / queue lỗi / kiểm repair | Phân công và đóng issue. |

### 9.2. Pseudocode đối chiếu lượng theo sự kiện

~~~text
input: ERP deliveries + ERP material documents
       WMS/EWM delivery references + posted GR/GI/reversal events
       mapping ERP item <-> warehouse item/split
       conversion table to base UoM
       as_of_time

for each ERP delivery item included in scope:
    related_warehouse_items = resolve_document_flow_and_splits(ERP item)

    normalize_units(ERP events, related_warehouse_items)
    remove_duplicate_event_records_by_stable_event_id()

    ewm_net = sum(posted_warehouse_GR_or_GI_at_or_before_cutoff)
              - sum(posted_warehouse_reversals_at_or_before_cutoff)
    erp_net = sum(posted_ERP_GR_or_GI_at_or_before_cutoff)
              - sum(posted_ERP_reversals_at_or_before_cutoff)

    delta = ewm_net - erp_net
    if no_related_warehouse_items:
        classify = "UNMAPPED_OR_UNDISTRIBUTED"
    else if warehouse_event_not_posted:
        classify = "BUSINESS_PROCESS_PENDING"
    else if delta == 0:
        classify = "NET_QUANTITY_MATCHED"
        check_other_statuses_and_open_tasks_separately()
    else if destination_message_pending_and_within_SLA:
        classify = "PENDING_INTEGRATION_WITHIN_SLA"
    else:
        classify = "INVESTIGATE_DELTA"

    emit(ERP key, warehouse refs, requested qty, ewm_net, erp_net,
         delta, status_by_level, timestamps, message ID, evidence)
~~~

Đây là **pseudocode nghiệp vụ**, không phải SQL chạy trực tiếp trên LIKP/LIPS hoặc bảng EWM. Một số giải pháp không lưu cùng loại event ở ERP và EWM; cần thiết kế **extractor/semantic view** theo kiến trúc thật. Đặc biệt, không truy vấn bảng SAP rồi tự ghi update vào status hoặc material document.

### 9.3. Báo cáo KPI nên tách khỏi số lượng tồn kho sổ sách

| KPI | Công thức minh họa | Giải thích |
|---|---|---|
| **Tỷ lệ delivery mapping đủ** | Delivery items có warehouse reference hợp lệ / delivery items trong scope × 100% | Phản ánh coverage của đối chiếu. |
| **Tỷ lệ GI/GR quantity match** | Nhóm item có delta ròng = 0 / nhóm có event posted đủ điều kiện × 100% | Chỉ đo sau khi xử lý split/UoM/reversal. |
| **Unposted confirmation amount** | Tổng lượng kho GR/GI ròng đã post nhưng ERP chưa post, trên các item delta dương | Phát hiện rủi ro chốt sổ; cần tách inbound/outbound. |
| **Queue aging** | Cutoff timestamp − thời điểm event/message đang chờ | So với SLA nội bộ, không suy “quá hạn” nếu chưa có SLA. |
| **Warehouse activity aging** | Cutoff − thời điểm WT đang open hoặc delivery tạo | Theo dõi tồn đọng tác nghiệp, không nhầm với chênh lệch IM. |

Trong dữ liệu vận hành có cả **delta dương và âm**, không cộng dấu để tạo “net total” chung rồi kết luận sạch lệch; hai sai lệch ngược chiều có thể triệt tiêu tổng nhưng mỗi item vẫn lỗi.

## 10. Bộ kiểm thử chức năng (UAT) ERP ↔ WMS/EWM

Thực hiện trong **DEV/QA** hoặc môi trường đào tạo, với **chứng từ test riêng** cho mỗi ca. Trước khi chạy, ghi rõ warehouse, plant, communication model, master data, mapping, luật split, base UoM, cách tạo GR/GI, cơ chế reversal và độ trễ chấp nhận.

| Test ID | Đầu vào/sự kiện | Kết quả ERP | Kết quả WMS/EWM và kỳ vọng đối chiếu |
|---|---|---|---|
| **U01 – Outbound phân phối** | Tạo outbound 100 EA và gửi sang kho | Delivery chưa PGI | ODO tạo đúng reference, item, plant và 100 EA; delta GI = 0. |
| **U02 – Pick partial** | Confirm WT 60/100 EA, chưa GI | GI vẫn open | Picking partial 60 EA; **delta GI = 0**. |
| **U03 – Pick complete** | Confirm đủ 100 EA, chưa GI | GI chưa post | Picking complete, GI open; delta GI = 0. |
| **U04 – GI complete** | Kho post GI 100 EA, thông điệp thành công | Material document 100 EA, status GI phù hợp | Warehouse GI 100 EA; delta GI = 0. |
| **U05 – GI confirmation lỗi** | Kho post GI 100 EA, chặn nhận message trong test có kiểm soát | Chưa có GI material document 100 EA | GI 100 EA, delta = +100 EA; queue/log xác định lỗi, retry chuẩn đưa delta về 0. |
| **U06 – Pick short** | Delivery 100 EA, chỉ pick 90 EA | Chứng từ còn mở/được điều chỉnh/split theo quy trình | Không tự cộng 10 EA thiếu vào “unposted GI”; test tiếp logic short pick. |
| **U07 – Delivery split** | Một ERP delivery tách thành hai phần kho 70+30 EA | Có quan hệ split và quantity phù hợp | Tổng các related items 100 EA; không đếm 2 lần. |
| **U08 – Inbound partial GR** | Inbound 120 EA, GR trước 80 EA | ERP nhận partial 80 EA nếu rule gửi từng phần | EWM GR 80 EA, còn 40 EA; delta GR = 0 khi message đã processed. |
| **U09 – GR complete, putaway open** | Kho nhận đủ 120 EA nhưng mới putaway 50 EA | ERP GR posted 120 EA | EWM GR 120 EA, putaway 50 EA; GR match dù putaway partial. |
| **U10 – Reversal** | Đã GI hoặc GR, tiến hành reverse theo khả năng hỗ trợ | Reversal material document xuất hiện sau confirm | Hai bên tính net posting bằng nhau sau đồng bộ. |
| **U11 – UoM khác** | ERP 100 EA, kho ghi 10 BOX, 1 BOX = 10 EA theo master | Cùng lượng 100 EA | Sau conversion, delta = 0; log conversion factor. |
| **U12 – Batch/HU split** | Một item gồm 2 batch/HU, giao đủ lượng | Material doc và batch đúng | Tập item/HU cộng đủ, không nhân bản qua join một-nhiều. |
| **U13 – Message duplicate** | Gửi lại cùng một confirmation trong test có kiểm soát | Không được tạo thêm posting trùng | Kiểm message identity, xử lý idempotency/duplicate và chứng từ thực tế. |
| **U14 – ERP/WMS status khác tên** | EWM pick complete nhưng GI chưa post | ERP GI open | Được phân loại **Processing mismatch hợp lệ**, không báo lệch hạch toán. |
| **U15 – Close period** | Event kho trước cutoff, ERP material doc sau cutoff | Report chốt kỳ thể hiện đúng thời gian post | Đánh giá sự kiện treo theo accounting period và policy cutoff; không đổi posting date tùy tiện. |

Với U05/U13, chỉ mô phỏng lỗi/truyền lại trong **môi trường test có điều kiện rollback và giám sát rõ ràng**. Không tạo queue lỗi hoặc gửi duplicate vào hệ thống sản xuất để kiểm chứng.

### 10.1. Mẫu biên bản UAT

~~~text
Case ID:
ERP release / EWM release / model (embedded, decentralized, 3PL):
System/client/plant/storage location/warehouse number:
ERP delivery + item:
Warehouse delivery/request + item + parent split reference:
Material / batch / serial / HU / base UoM:
Expected qty / delivered qty / picked or putaway qty:
EWM posted GI/GR net + reversal references:
ERP posted GI/GR net + material document + fiscal year:
Delta after UoM conversion:
ERP status (header/item) / WMS status (document/item/activity):
Event time / message time / ERP posting time / cutoff:
Message ID / queue / application log / error:
FI/CO document check (if relevant):
Expected / actual / PASS-FAIL:
Owner / root cause / action / closure evidence:
~~~

## 11. Quy trình vận hành đối chiếu và xử lý sự cố

### 11.1. Checklist theo thứ tự

1. **Xác nhận phạm vi:** inbound/outbound, hệ thống nguồn, warehouse-managed SLoc, plant, delivery type và thời điểm cutoff.
2. **Lấy chứng từ ERP:** delivery header/item, quantity, GI/GR status, document flow, material documents, reversal và accounting document liên quan.
3. **Lấy chứng từ kho:** ODO/inbound delivery, ERP reference, warehouse tasks, HU, batch, warehouse posted GI/GR, reversal và thời điểm.
4. **Ghép document flow:** giải quyết split, batch subitem, UoM và duplicate trước khi tính delta.
5. **Tính delta ròng:** so cùng nghiệp vụ, item và cutoff; báo riêng pending picking/putaway với pending GI/GR.
6. **Tra giao tiếp cho delta:** queue, IDoc/API, PPF/application log; ghi message ID, lỗi và hệ thống chịu trách nhiệm.
7. **Chọn thao tác khắc phục:** sửa master/quantity/document mapping hoặc lỗi interface theo người sở hữu; retry có kiểm soát và bảo toàn thứ tự message.
8. **Đối chiếu sau sửa:** material document, status, quantity và các posting reversal; xác định FI/CO được phản ánh nếu có.
9. **Đóng issue:** có bằng chứng delta = 0 hoặc ngoại lệ được giải thích/phê duyệt, thời điểm closed và biện pháp ngăn tái diễn.

### 11.2. Nguyên tắc an toàn về chứng từ và tồn kho

- Chỉ dùng **thao tác nghiệp vụ được SAP/WMS hỗ trợ** để sửa quantity, reverse posting, đổi delivery hoặc điều chỉnh stock. Không sửa trực tiếp status fields hay tables nhằm “sửa báo cáo”.
- Nếu thông điệp **đã được ERP post** nhưng WMS/middleware chưa nhận acknowledgement, gửi lại mù quáng có thể tạo duplicate nếu interface thiếu idempotency; xác minh document trước.
- Nếu chứng từ nằm ở **kỳ kế toán đã khóa**, cần phối hợp FI/CO và chủ quy trình kho trước khi reversal/repost; không tự backdate.
- Nếu vật tư quản lý **batch, serial, QM, HU, hàng đặc biệt hoặc giá trị**, kiểm các thuộc tính này trước khi giải phóng stock/re-post, tránh đúng tổng lượng nhưng sai tồn thực tế.
- Khi ERP và EWM dùng **hai storage location** cho received-on-dock và available-for-sale, đối chiếu thêm stock type/posting changes; một tổng stock khớp chưa chắc mọi phân loại tồn đều khớp.

### 11.3. Trách nhiệm liên phòng ban

| Vai trò | Cần xác nhận |
|---|---|
| **Kho / WMS operations** | Hàng đã pick/putaway/GI/GR thực tế, HU, batch, exception và reversal. |
| **SAP MM/SD/PP Functional** | Chứng từ ERP, quantity, delivery type, GR/GI status, process design và master data. |
| **SAP EWM/WM Functional** | ODO/inbound delivery, WT, activity status, warehouse exception, split và stock type. |
| **Integration/Basis** | qRFC/IDoc/API, queue/log, connectivity, retry/idempotency và message order. |
| **FI/CO** | Material/accounting document, valuation, posting date và ảnh hưởng chốt sổ. |
| **Process owner** | Quyết định xử lý giao thiếu, nhập thiếu, đổi batch, đổi kế hoạch hoặc hủy giao dịch. |

**Yêu cầu đóng sự cố tốt:** chứng minh thông điệp nguồn và chứng từ đích đã cùng phản ánh đúng nghiệp vụ, không chỉ xác nhận “queue giờ đã trống”.

## 12. Bài tập tự kiểm tra

### Đề bài

Một doanh nghiệp bán thành phẩm **FG-X** ở plant **VN01**, base UoM **EA**, qua SAP ERP và một kho EWM phân tán. ERP có delivery **D-8100**, item **10**, quantity **200 EA**. Khi xuất kho, EWM chia công việc thành ba HU với số liệu:

| HU | Picked (EA) | GI đã post trong EWM (EA) | GI xác nhận đã post ERP (EA) |
|---|---:|---:|---:|
| HU-A | 80 | 80 | 80 |
| HU-B | 70 | 70 | 0 |
| HU-C | 30 | 0 | 0 |
| **Tổng** | **180** | **150** | **80** |

Được biết thông điệp GI của **HU-B** đang ở inbound queue ERP với lỗi nghiệp vụ; HU-C đã nhặt hàng nhưng chưa làm GI. **20 EA** cuối chưa được pick. Chưa có reversal, không có batch split ngoài các HU nêu trên và các quantity đều cùng EA.

**Câu hỏi:**

1. Tính **lượng pick còn thiếu**, **lượng đã pick nhưng chưa GI**, **GI ròng EWM**, **GI ròng ERP**, và **delta GI**.
2. Trong bảng đối chiếu, phải phân loại HU-B và HU-C là lỗi/trạng thái gì? Có được kết luận delivery đã GI Completed vì tổng picking là 180 EA không?
3. Nếu xử lý thành công queue GI của HU-B mà HU-C vẫn chưa GI, delta mới là bao nhiêu? ERP đã thể hiện bao nhiêu EA GI?
4. Tên những chứng từ/log phải đính kèm khi đóng issue và lý do không được tự post GI thủ công 70 EA trên ERP.
5. Nếu một báo cáo chỉ đọc **header status** và bỏ qua HU/message, báo cáo ấy có thể đưa ra kết luận sai nào?

### Gợi ý tự đối chiếu

~~~text
Lượng chưa pick                    = 200 - 180 = 20 EA
Lượng đã pick nhưng chưa GI ở kho  = 180 - 150 = 30 EA
EWM GI ròng                        = 80 + 70 = 150 EA
ERP GI ròng                        = 80 EA
Lệch GI                            = 150 - 80 = +70 EA

Sau xử lý thành công queue HU-B:
ERP GI ròng = 80 + 70 = 150 EA
Lệch GI     = 150 - 150 = 0 EA
Phần đã pick nhưng chưa GI vẫn = 30 EA
Phần chưa pick vẫn = 20 EA
~~~

**Phân loại:** HU-B là **integration mismatch** (kho đã GI 70 EA, ERP còn lỗi xác nhận). HU-C là **warehouse activity pending** (đã pick 30 EA, chưa GI). **20 EA** là lượng chưa nhặt. Không được tự cộng cả ba lượng thành “lệch GI 120 EA”. Sau khi queue thành công, ERP GI **150 EA**, không mặc nhiên Completed toàn bộ delivery **200 EA**; phần còn lại phải tiếp tục nghiệp vụ hoặc điều chỉnh delivery theo phê duyệt.

**Bằng chứng:** D-8100/item 10 và document flow; EWM ODO/ERP reference, WT/HU-A/HU-B/HU-C, GI event HU-A/HU-B; ERP material document 80 EA và document mới 70 EA sau khi xử lý; queue/message id HU-B và log lỗi đã sửa; bảng delta trước/sau có cutoff. Tự post thêm 70 EA bên ERP có nguy cơ tạo **GI duplicate** khi queue được replay.

## 13. Những nguyên tắc cần nhớ

1. **Delivery status** là khái niệm nhiều lớp: delivery ERP, warehouse activity, GR/GI, integration message và IM/FI posting.
2. **Picking hoàn tất ≠ GI hoàn tất**; **GR hoàn tất ≠ putaway hoàn tất**. Hai hệ thống có thể đang báo đúng về hai mốc khác nhau.
3. Ghép theo **ERP delivery/item → warehouse references/split**, chuẩn hóa batch/HU/UoM rồi mới so quantity. Không dùng số delivery EWM làm khóa ERP khi chưa chứng minh quan hệ.
4. Đối chiếu GI/GR phải tính **lượng post ròng sau reversal**, so trong cùng phạm vi và cutoff. Mismatch có thể do timing, process, mapping, integration hoặc posting.
5. Khi **kho đã post nhưng ERP chưa có material document**, kiểm đường xác nhận và queue/log trước khi cân nhắc bất kỳ movement nào.
6. **Material document và accounting document** là bằng chứng quan trọng cho tồn kho sổ sách; không tự đồng nhất trạng thái kho với bút toán ERP.
7. Chỉ đóng issue khi **nguyên nhân đã được xác minh, action có dấu vết, hai phía đối chiếu lại và business owner chấp nhận kết quả**.

## Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của SAP để đối chiếu khái niệm; cần xem đúng **release và kiến trúc triển khai** trước khi sử dụng một lựa chọn chức năng cụ thể.

1. SAP Help Portal – [Communication from EWM to SAP S/4HANA](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/65cecb53ad377114e10000000a174cb4.html): giao tiếp theo delivery, inbound/outbound, xác nhận và qRFC bất đồng bộ.
2. SAP Learning – [Setting Up Delivery Document Integration](https://learning.sap.com/courses/customizing-core-processes-in-sap-s-4hana-ewm/setting-up-delivery-document-integration_a2094d95-539f-49ef-8be2-144c1a397b63): phân phối delivery, thay đổi chứng từ, giới hạn chỉnh trực tiếp khi đã phân phối.
3. SAP Help Portal – [Goods Issue](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/c4c8cb53ad377114e10000000a174cb4.html): chuỗi ODO, WT picking/packing/loading và post GI.
4. SAP Help Portal – [Updating the Outbound Delivery Order in the GI Process](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/63c9cb53ad377114e10000000a174cb4.html): cập nhật trạng thái picking planning/picking/loading trong EWM.
5. SAP Help Portal – [Processing of Inbound Deliveries](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/04cdcb53ad377114e10000000a174cb4.html): GR partial/complete, xác nhận ERP và cập nhật inbound.
6. SAP Learning – [Processing Goods Receipt](https://learning.sap.com/courses/processes-in-sap-s-4hana-ewm/processing-goods-receipt): GR qua EWM, IM/FI document và phân biệt received-on-dock với putaway.
7. SAP Help Portal – [Goods Receipt Posting](https://help.sap.com/docs/SAP_EXTENDED_WAREHOUSE_MANAGEMENT/3d97bec9bf1649099384bb8167df3cf2/c1525fb2-eae0-4f2e-80bb-49ba119b1ed2.html): xử lý GR toàn bộ/từng phần và quantity theo HU/WT.
8. SAP Help Portal – [User Interfaces in Delivery Processing](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/dc8e3ce481cc493aad2145b99e6c53eb/a2cccb53ad377114e10000000a174cb4.html): /SCWM/PRDI, /SCWM/PRDO và các loại document EWM.
9. SAP Help Portal – [Communication of Goods Movements from EWM to SAP ERP](https://help.sap.com/docs/SAP_SUPPLY_CHAIN_MANAGEMENT/ce32eae1b3db423fb4625f3d692cae6f/9df36e12019b499fa616a2314edf0c1a.html): phân biệt delivery message với goods movement message và stock comparison.
10. SAP Help Portal – [Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/82391b566b1c4d9ea5d4c131e95ba1d8.html): vai trò outbound delivery EWM, GI và giới hạn đảo khi nhiều delivery dùng chung material document.
11. SAP Help Portal – [OUTBOUND SCENARIOS](https://help.sap.com/docs/SUPPORT_CONTENT/erpscm/3362168846.html): ví dụ queue GI confirmation, delivery split, pick denial, batch split và partial receipts.
12. SAP Help Portal – [Warehouse Outbound Delivery Order Item](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/c1b03d08c49646b3a8ac46401f37c0e4.html): dữ liệu item-level picking, open warehouse tasks và trạng thái warehouse processing.

> **Giới hạn kết luận:** Ví dụ số, delivery ID, HU và mã phân loại trong bài đều là dữ liệu giả định để học và kiểm thử. Không sử dụng chúng làm mẫu hạch toán hoặc thay đổi chứng từ thực tế khi chưa có phân tích process design, hệ thống nguồn và hướng dẫn thao tác của doanh nghiệp.
