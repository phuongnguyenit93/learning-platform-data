# Kiểm tra luồng nhận hàng, putaway, picking và xác nhận xử lý trong kho

## 1. Mục tiêu và vai trò trong đối chiếu tồn kho

Trong hoạt động kho trên SAP, **nhận hàng (receiving)**, **cất hàng (putaway)**, **lấy hàng (picking)** và **xác nhận thao tác kho (warehouse task confirmation)** là các bước khác nhau. Một chứng từ giao nhận có thể đã được ghi nhận tại **Inventory Management (MM-IM)** nhưng hàng còn ở khu tiếp nhận; một *warehouse task* (WT) có thể đã được xác nhận lấy hàng nhưng **Post Goods Issue (PGI)** chưa hoàn thành. Nếu đọc mọi trạng thái như nhau, báo cáo tồn kho dễ báo sai hoặc bỏ sót hàng đang nằm trong luồng di chuyển.

Đây là bài học thuộc chương **Đối chiếu tồn kho** của nghiệp vụ **SAP Functional**. Tư vấn cần **cấu hình và kiểm chứng quy trình mua hàng, bán hàng, logistics, kiểm soát chi phí và luồng chứng từ**, đồng thời **đối chiếu dữ liệu chủ, chứng từ và bút toán giữa MM-IM, SD/LE, Warehouse Management (WM/EWM) và FI** để phát hiện sai lệch. Trọng tâm bài này là xác định **bước xử lý nào đã hoàn tất trên chứng từ**, **vị trí vật lý nào đang giữ hàng** và **lượng nào đã được hạch toán tồn kho**.

Sau bài học, người học có thể:

1. Phân biệt đúng thời điểm nhận hàng, *goods receipt* (GR), putaway, picking và *goods issue* (GI).
2. Đọc liên kết từ PO/inbound delivery hoặc sales order/outbound delivery đến WT, xác nhận, material document và trạng thái tích hợp.
3. Đối chiếu lượng theo đúng sản phẩm, plant, storage location, warehouse, storage bin, stock type, batch, handling unit và thời điểm.
4. Phân biệt lệch số lượng thực sự với **WT đang mở**, hàng ở khu staging, chuyển động nội bộ chưa hoàn thành hoặc thông điệp đang chờ đồng bộ.
5. Đề xuất xử lý có kiểm soát, tránh tạo chứng từ trùng hoặc sửa sai dữ liệu tồn kho.

> **Phạm vi triển khai:** Các ví dụ chính dùng **SAP Extended Warehouse Management (SAP EWM)**, có thể là embedded EWM trong S/4HANA hoặc decentralized EWM. **SAP WM/Stock Room Management** dùng một số đối tượng khác, chẳng hạn *transfer order* (TO) thay vì EWM WT; luồng chính tương tự nhưng giao dịch và quan hệ cập nhật khác. Không suy từ ví dụ EWM rằng mọi transaction, stock type, ứng dụng RF hoặc cơ chế tự động post đều có ở mọi hệ thống. Dữ liệu và mã chứng từ trong bài là giả định phục vụ học tập.

## 2. Mô hình đầu cuối: chứng từ kinh doanh, thao tác kho và bút toán tồn kho

### 2.1. Ba lớp cần đọc song song

| Lớp | Đối tượng ví dụ | Câu hỏi phải trả lời |
|---|---|---|
| **Nghiệp vụ nguồn** | Purchase order (PO), stock transport order (STO), inbound delivery, sales order, outbound delivery | Có yêu cầu nhận/xuất bao nhiêu, từ đâu, cho ai, theo ngày nào? |
| **Thực thi kho** | EWM inbound/outbound delivery, warehouse request, WT, warehouse order (WO), HU, storage bin | Hàng đã được đưa đến đâu? WT đã tạo, đang thực hiện, xác nhận hay ghi nhận thiếu? |
| **Tồn kho và kế toán** | GR/GI material document, MM-IM stock, EWM stock, FI/Universal Journal nếu có hạch toán giá trị | Lượng nào đã post? Đến kỳ nào? Giá trị và stock type nào đang được ghi nhận? |

**Warehouse task (WT)** là đơn vị công việc di chuyển hoặc xử lý hàng cụ thể tại kho EWM, ví dụ chuyển 40 EA từ khu nhận đến bin lưu trữ. **Warehouse order (WO)** nhóm một hoặc nhiều WT để giao cho nhân viên/nguồn lực thực thi. **Handling unit (HU)** là đơn vị đóng gói hoặc xếp hàng được định danh; HU có thể chứa một hay nhiều sản phẩm/batch tùy quy tắc.

Một **WT đã tạo** không đồng nghĩa với **WT đã xác nhận**. **Xác nhận WT** không luôn có nghĩa đã hạch toán GI hoặc GR vào MM-IM: một số quy trình cho phép cấu hình post đồng thời theo bước xác nhận, trong khi luồng khác yêu cầu một bước *Post Goods Movement* riêng. Luôn kiểm tra cấu hình của chính kịch bản được đối chiếu.

### 2.2. Sơ đồ luồng nhập và xuất

```mermaid
flowchart TD
    A["PO / ASN / Inbound Delivery"] --> B["EWM: Inbound Delivery / Warehouse Request"]
    B --> C["Receive / Unload / Kiểm tra số thực nhận"]
    C --> D["Post GR theo cấu hình"]
    D --> E["Staging / GR area / Stock theo trạng thái"]
    E --> F["Tạo WT putaway"]
    F --> G["Di chuyển hàng thực tế và xác nhận WT"]
    G --> H["Hàng ở storage bin đích"]
    H --> I["Outbound Delivery / EWM Outbound Delivery Order"]
    I --> J["Tạo WT picking"]
    J --> K["Xác nhận thực lấy + ghi ngoại lệ"]
    K --> L["Packing / Staging / Loading nếu áp dụng"]
    L --> M["Post GI"]
    M --> N["MM-IM và kế toán cập nhật theo luồng tích hợp"]
```

Sơ đồ trên là luồng chuẩn để giải thích **checkpoint kiểm tra**, không áp đặt thứ tự bất biến cho mọi kho. Chẳng hạn, một số kịch bản nhận hàng có thể **xác nhận WT làm phát sinh GR tự động**; một số luồng có deconsolidation hoặc quality inspection trước putaway; một số nơi GI được cấu hình tự động khi xác nhận bước kho nhất định. Điều cần đối chiếu là **sự kiện thực tế của hệ thống** với **quy trình đã được duyệt**.

### 2.3. Phân biệt năm con số thường gây nhầm lẫn

| Chỉ tiêu | Ý nghĩa | Không thể thay thế cho |
|---|---|---|
| **Expected quantity** | Số lượng dự kiến trên PO/delivery | Số thực nhận hoặc thực xuất |
| **Received/GR quantity** | Lượng nhận/ghi nhận GR theo chứng từ hợp lệ | Lượng đã đặt vào bin cuối cùng |
| **Putaway confirmed quantity** | Lượng WT đã xác nhận vào nơi đích | Lượng hàng mới tăng thêm ở cấp plant |
| **Picked confirmed quantity** | Lượng WT đã xác nhận lấy để thực hiện giao hàng | Lượng đã PGI |
| **Posted GI quantity** | Lượng đã thực sự post GI theo material document | Lượng đã được đặt lên xe nếu loading là bước riêng |

Đối với putaway và picking, **WT là sự di chuyển giữa các vị trí trong kho**, do đó không được tự cộng xác nhận WT như một lần tăng/giảm tồn kho MM-IM mới. GR/GI là mốc tồn kho kế toán tương ứng trong quy trình có hạch toán giá trị.

## 3. Dữ liệu chủ và khóa đối chiếu

### 3.1. Cấu trúc địa điểm

Trong S/4HANA, **plant** và **storage location (SLoc)** được dùng trong MM-IM. Trong EWM, hàng có thêm cấu trúc **warehouse number → storage type → storage section/bin**, cùng *activity area*, *work center*, *door*, *staging area* khi áp dụng. Một warehouse có thể quản lý nhiều SLoc hoặc từng SLoc được ánh xạ đến một warehouse. Cần lấy mapping **đã cấu hình**, không suy ra từ tên giống nhau.

Ví dụ giả định: plant **VN01**, SLoc **E001** liên kết warehouse **WH01**; vật tư **RM-110** ở storage bin **A-01-02**. Báo cáo **MM-IM** có thể hiển thị tổng lượng ở SLoc E001 trong khi **EWM** hiển thị nhiều bin, HU và stock type. Không so một bin duy nhất với toàn SLoc rồi kết luận chênh lệch.

### 3.2. Khóa chuẩn cho báo cáo đối chiếu

| Cấp kiểm tra | Khóa/trường cần giữ | Vì sao quan trọng |
|---|---|---|
| Chứng từ nguồn | System/client, PO/STO/order, item, delivery + item, reference | Nối đúng yêu cầu mua/bán với chứng từ kho |
| Vật tư và đơn vị | Material/product, UoM, alternative UoM conversion, batch/serial nếu quản lý | Tránh so BOX với EA hoặc khác batch |
| Cấu trúc tổ chức | Plant, SLoc, warehouse number, storage type, bin, owner/entitlement nếu áp dụng | Khác cấp tổng hợp gây lệch giả |
| Tình trạng tồn kho | Available/unrestricted, quality inspection, blocked, stock type/availability group, special stock | Hàng có thể đã nhận nhưng chưa sẵn sàng picking |
| Đơn vị chứa | HU ID, packing quantity, HU status; TU/door nếu dùng | Theo dõi đúng kiện khi tách/gộp hoặc chuyển vị trí |
| Công việc kho | WT/WO ID, warehouse process type, source/destination bin, planned/confirmed qty, exception code, status | Chứng minh di chuyển thực tế đã được xác nhận |
| Hạch toán | Material document + item, movement type, posting date, reversal reference, value/currency nếu có | Xác nhận MM-IM/FI đã cập nhật |
| Tích hợp | Message/queue ID, timestamp, processing status, source/target doc ref | Phân biệt lỗi truyền với lỗi vận hành |

Ở hệ thống có **batch management**, tồn kho cùng material nhưng khác batch **không thay thế được** nếu quy tắc kiểm tra lô, hạn dùng hoặc định danh giao hàng không cho phép. Với hàng có **serial number**, số lượng tổng khớp nhưng serial thực nhận/thực giao sai vẫn là ngoại lệ. Với HU, cần xác minh **nội dung thực tế của HU** và các tác vụ tách/gộp, tránh đếm cả HU cha lẫn hàng bên trong hai lần.

### 3.3. Chốt ảnh chụp và phép quy đổi

Trước khi so sánh, ghi rõ **ngày giờ**, **múi giờ**, **posting date**, hệ thống/client, phạm vi và tình trạng các interface. Chỉ so dữ liệu cùng một thời điểm logic: nếu có queue đang chờ từ EWM sang S/4HANA, chụp một bên trước khi xử lý queue và bên kia sau đó có thể tạo chênh lệch tạm thời.

Nếu sản phẩm quản lý bằng **EA**, còn chứng từ PO ghi **BOX**, phải dùng conversion master data có hiệu lực, ví dụ **1 BOX = 10 EA**, và giữ cả lượng gốc/chuẩn. Không tự suy số từ đóng gói HU nếu HU có thể chứa lượng thay đổi.

## 4. Kiểm tra inbound: từ dự kiến đến ghi nhận nhận hàng

### 4.1. Những mốc cần phân biệt

Luồng thường gặp của mua hàng có nhận kho:

1. **PO/STO hoặc ASN** tạo yêu cầu; tạo hoặc tiếp nhận **inbound delivery** và truyền/khởi tạo dữ liệu EWM theo kiến trúc.
2. Kho **nhận thực tế**, xác minh xe/kiện, item, HU, batch, serial, số lượng, điều kiện chất lượng.
3. **Post GR** tại mốc được quy trình quy định; ghi lại material document, movement type, posting date và lượng thực post.
4. Hàng đang ở **GR area, staging hoặc khu kiểm tra**, không mặc định đã cất vào bin chọn hàng.
5. EWM tạo **warehouse task putaway** (có thể nhiều bước, nhiều HU/bin); công nhân thực hiện và **xác nhận WT**.
6. Hoàn tất kiểm tra hàng ở **destination bin** và các stock type/quality status. Nếu có tác vụ còn mở, phải hiển thị rõ hàng đang ở đâu và vì sao chưa hoàn tất.

Với GR tham chiếu PO, **movement type 101** thường dùng trong kịch bản mua hàng chuẩn; **102** thường là đảo GR. Nhưng movement type thực tế phụ thuộc loại nghiệp vụ (STO, returns, consignment...) và cấu hình. Không áp dụng một mã cho mọi luồng.

### 4.2. Bảng mốc đối chiếu inbound

| Checkpoint | Bằng chứng | Dấu hiệu chưa hoàn tất |
|---|---|---|
| **I0 – Nguồn** | PO/STO, inbound delivery, số lượng yêu cầu, UoM, vật tư, batch | Delivery thiếu dòng hoặc sai dữ liệu chủ |
| **I1 – EWM nhận lệnh** | Warehouse request/inbound delivery, delivery reference, message status | Không tạo warehouse request; lỗi tích hợp |
| **I2 – Tiếp nhận vật lý** | Scan HU, goods receipt work center/door, biên bản thiếu/hỏng | Thực nhận khác expected, chưa phân loại ngoại lệ |
| **I3 – Hạch toán GR** | Goods movement status, material document, net GR quantity | Chưa post GR, GR lỗi, chứng từ bị đảo |
| **I4 – Lập công việc putaway** | WT/WO, quantity, source GR bin, target storage bin | WT chưa tạo, sai strategy/bin, stock không được phép cất |
| **I5 – Xác nhận putaway** | WT status confirmed, actual quantity, bin/HU thực tế, exception | WT open/partially completed, hàng còn staging hoặc bin sai |
| **I6 – Sẵn sàng sử dụng** | Stock ở bin cuối, đúng stock type, không bị hold/QM nếu cần | Đã cất hàng nhưng vẫn bị chặn picking hoặc quality inspection |

**Điểm đọc bắt buộc:** Lúc I3 đã post GR nhưng I5 chưa hoàn tất, MM-IM có thể đã phản ánh lượng nhận trong khi EWM vẫn giữ hàng ở khu tiếp nhận hoặc đang di chuyển theo mô hình stock riêng. Đây thường là **chênh lệch tiến độ thao tác**, chưa phải chênh lệch lượng toàn kho.

### 4.3. Trường hợp received khác planned

Ví dụ inbound delivery yêu cầu 100 EA nhưng kho thực nhận 96 EA. Cần ghi rõ **4 EA thiếu hàng ở thực tế**, cập nhật số nhận theo chính sách và kiểm tra các phần tử delivery còn mở. Không tạo GR 100 EA chỉ để làm báo cáo khớp với PO. Nếu có hàng hỏng cần cách ly, ghi batch, stock type/quality status, quyết định QA và cách hạch toán. Nếu 100 EA đã được GR nhưng đếm vật lý chỉ 96 EA, phải điều tra nguyên nhân và chứng từ điều chỉnh được phê duyệt; không đồng nhất tự động “thiếu giao hàng” với “mất mát tồn kho”.

## 5. Kiểm tra putaway: từ khu nhận tới bin đích

### 5.1. WT, WO và xác nhận thực hiện

Trong EWM, *putaway strategy* xác định bin đích phù hợp dựa trên storage type/section, product master, capacity, mixing và những quy tắc kho được cấu hình. Một inbound delivery có thể sinh nhiều WT, ví dụ:

- WT cho **unloading** hoặc chuyển sang **deconsolidation**.
- WT chuyển hàng/HU từ **GR area** đến **high rack/bin trung gian**.
- WT chuyển đến **final storage bin**.

Không cộng số lượng qua mọi bước WT để xác định lượng hàng đã nhận: một kiện 20 EA đi qua ba WT vẫn là **20 EA**, không phải 60 EA. Khi xác nhận, đối chiếu **planned versus actual quantity** của đúng WT, **source/destination bin**, HU, batch, exception code, người thực hiện và timestamp. Nếu cùng một HU được chuyển tiếp, đọc chuỗi di chuyển theo ID và vị trí cuối tại thời điểm chụp.

### 5.2. Điều kiện hoàn tất putaway

Một đợt putaway được coi hoàn tất theo tiêu chí nghiệp vụ khi:

1. Những WT có liên quan được **confirmed hoặc xử lý bằng ngoại lệ được phê duyệt**; không còn công việc chưa giải thích được.
2. Toàn bộ **lượng có trách nhiệm cất** đã được phân bổ vào vị trí hợp lệ hoặc khu ngoại lệ/quality được chỉ định, không bị đếm trùng qua bin tạm.
3. Vật tư, batch, serial, HU và stock type tại **bin thực tế** đúng yêu cầu.
4. Các bước **posting change/stock type change** được xử lý đúng (nếu được cấu hình khi xác nhận WT hoặc ở bước khác).
5. Bằng chứng tồn tại từ inbound delivery → WT → actual confirmation → stock hiện tại.

Lưu ý: **đã confirmed WT** có thể chưa có nghĩa hàng *available for picking*. Stock type có thể vẫn ở **quality inspection** hoặc **blocked**; cũng có mô hình chuyển stock type tự động khi hàng đến final bin. Cần kiểm tra trạng thái thực tế, không chỉ vị trí bin.

### 5.3. Những sai lệch phổ biến ở putaway

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| GR đã post, bin lưu trữ còn 0 | Hàng ở GR/staging, WT chưa confirm, bin khác | Truy WT open, source/destination bin và stock ở khu nhận |
| WT confirmed 30 EA nhưng bin đích chỉ 25 EA | Chuyển tiếp 5 EA, ghi nhầm HU/bin, movement khác hoặc lệch đếm | Xem WT tiếp theo, change history, physical count, HU content |
| WT không tạo được | Thiếu storage bin, capacity, strategy, warehouse process type, dữ liệu chủ | Log xác định bin/WT và product/warehouse master |
| WT xác nhận sai batch/HU | Scan nhầm, tách/đổi HU chưa cập nhật, batch không khớp | Liên kết HU, batch, serial, task confirmation và đối chiếu vật lý |
| Hàng đã ở bin nhưng không pick được | Quality/blocked stock, availability group, reservation hoặc stock chưa được release | Xem stock type, quality decision, allocation và rule picking |

**Cảnh báo về cân đối lượng:** Putaway là chuyển vị trí nội bộ; không dùng lượng “putaway confirmed” để cộng thêm vào **GR** khi tính số dư tồn kho MM-IM. Nó dùng để phân bổ hàng **đã nhận** về trạng thái vị trí.

## 6. Kiểm tra outbound: picking, packing, loading và goods issue

### 6.1. Luồng outbound điển hình

Một lệnh bán hàng, lệnh điều chuyển hoặc yêu cầu xuất có thể sinh **outbound delivery**; trong EWM, đơn vị điều khiển thực thi thường là **outbound delivery order (ODO)** hoặc warehouse request tương ứng. Một luồng phổ biến:

1. **Tạo và phân phối yêu cầu xuất:** S/4HANA gửi delivery/relevant request, EWM nhận và tạo ODO theo kiến trúc.
2. **Kiểm tra stock có thể lấy:** hệ thống áp dụng *stock removal strategy*, batch/serial, bin, HU, stock type, lượng sẵn có và các quy tắc đã cấu hình.
3. **Tạo WT picking:** ghi rõ số lượng dự kiến, product, source bin, đích di chuyển (pick HU, packing work center, staging bin...).
4. **Thực lấy và xác nhận:** nhân viên quét hoặc chọn đúng nguồn, batch/HU, nhập **actual picked qty**, ghi *exception code* khi thiếu, hỏng, chọn sai bin hoặc phải tách hàng.
5. **Packing và staging/loading nếu dùng:** xác nhận pack/HU, staging và nhiệm vụ loading; sự hoàn tất của các bước này có thể tách biệt khỏi picking.
6. **Post Goods Issue (PGI):** ghi nhận xuất hàng theo delivery và tạo **material document** / cập nhật MM-IM. EWM truyền sự kiện cho S/4HANA theo thiết kế tích hợp.
7. **Đối chiếu cuối:** quantity đã PGI, chứng từ, trạng thái delivery, tồn kho SLoc/warehouse và chứng từ vận chuyển/khách nhận nếu phạm vi yêu cầu.

Đối với outbound delivery bán hàng, **movement type 601** thường gặp trong nghiệp vụ chuẩn; movement type cho STO, sản xuất, tiêu dùng hoặc luồng đặc biệt có thể khác. Không gắn cứng 601 cho mọi xuất kho.

### 6.2. Phân biệt picked với posted GI

Ví dụ một outbound delivery yêu cầu 75 EA:

| Mốc | Lượng | Ý nghĩa |
|---|---:|---|
| Delivery demand | 75 EA | Lượng cần giao theo chứng từ |
| WT picking planned | 75 EA | Công việc được giao cho kho |
| WT picking confirmed | 68 EA | Lượng thực tế đã lấy và xác nhận |
| Outstanding to pick | 7 EA | Phần chưa lấy; cần quyết định xử lý |
| Posted GI | 0 EA tại thời điểm này | Chưa ghi nhận giảm tồn kho qua PGI |

**Không báo “đã giao 68 EA” chỉ vì WT picking đã confirmed 68 EA.** Lượng có thể đang ở staging/packing, còn kiểm soát loading, PGI, lệnh vận chuyển hoặc bước phân phối thông điệp ERP chưa hoàn tất. Hàng trong staging vẫn có thể thuộc tồn kho tại phạm vi plant/SLoc cho đến khi GI được post, tùy mô hình quản lý.

Nếu kho quyết định **pick bổ sung 7 EA**, tạo WT tiếp và xác nhận; sau khi giao đủ, PGI 75 EA khi đủ điều kiện. Nếu doanh nghiệp cho phép **giảm delivery còn 68 EA** với phê duyệt, cần cập nhật đúng số lượng và xử lý **7 EA còn thiếu** ở đơn đặt hàng/đợt giao sau; chỉ PGI số thực giao. Việc giảm delivery hoặc ghi *picking difference* không được che giấu mất mát vật lý nếu thực tế bin đang thiếu hàng.

### 6.3. Xác nhận picking khác hoàn thành delivery

Trong EWM, trạng thái **Picking Planning**, **Picking/Partially Picked/Completed** hoặc **Goods Issue** có thể tiến triển riêng theo điều kiện và cấu hình. Packing, staging và loading cũng có thể có status riêng. Phải đọc **status ở header và item**, vì một delivery có nhiều item có thể một phần hoàn thành, một phần còn lỗi.

Nếu picking thiếu:

- **Thiếu do chưa xử lý hết công việc:** còn WT mở, có thể phát sinh WT bổ sung.
- **Thiếu do kho không tìm thấy hàng:** cần xác nhận quantity thực có, exception code, cycle count và xử lý chênh lệch theo phân quyền.
- **Thiếu do batch/stock type không đáp ứng:** còn tổng stock trong kho nhưng không được phép lấy cho delivery này; kiểm tra batch determination, quality status, allocation.
- **Thiếu do điều chỉnh đơn giao hợp lệ:** lượng delivery cuối cùng đã được duyệt giảm; lưu lịch sử chỉnh sửa và tiếp tục xử lý phần đơn gốc còn mở.

Khi PGI lỗi, phải tách **warehouse process complete** khỏi **ERP goods movement status**; không tạo material document thủ công chỉ để làm bằng lượng nếu điều đó bỏ qua liên kết delivery/warehouse.

## 7. Xác nhận thao tác trong kho: đọc đúng trạng thái và ngoại lệ

### 7.1. Những gì cần lưu từ WT confirmation

| Trường | Kiểm tra |
|---|---|
| Warehouse / WT / WO | Đúng kho, đúng công việc, đúng nhóm công việc được giao |
| Reference document + item | WT gắn với inbound delivery, outbound delivery hoặc internal movement nào |
| Product/batch/serial/HU | Đúng định danh hàng được dịch chuyển |
| Planned quantity & actual quantity | Lượng giao việc và lượng thực hiện khác nhau thế nào |
| Source bin & destination bin | Đã chuyển từ đâu tới đâu; đích có thể là staging/packing chứ chưa phải final bin |
| Warehouse process type | Di chuyển để putaway, picking, replenishment, posting change hay khác |
| WT status | Open, in process, confirmed, canceled hoặc ngoại lệ theo hệ thống |
| Confirmation time / user / device | Bằng chứng thời điểm và nguồn thao tác |
| Exception/difference code | Lý do thực tế thiếu, hỏng, sai bin, thay đổi đích, hoạt động thất bại |
| Follow-on document | WT bổ sung, posting change, physical inventory difference hoặc goods movement liên quan |

**Xác nhận phải dựa trên di chuyển thực tế.** Không confirm một WT giả để “làm sạch backlog”. Việc hủy và tạo lại WT, thay đích, chấp nhận thiếu hàng hoặc dùng exception code có thể có **quyền và quy tắc riêng**. Khi có khác biệt so planned, cần tra cấu hình exception handling và chứng từ nối tiếp.

### 7.2. Ví dụ đối chiếu trạng thái từng đối tượng

| Đối tượng | Hiện trạng | Kết luận hợp lý |
|---|---|---|
| Inbound delivery | Goods receipt posted | Có bằng chứng nhận vào tồn theo GR; chưa chứng minh cất xong |
| Putaway WT-001 | Confirmed | Tác vụ cụ thể đã được xác nhận; tra actual destination |
| Putaway WT-002 | Open | Chưa cất hết theo kế hoạch; kiểm tra hàng đang nằm ở đâu |
| Outbound delivery order | Picking completed | Hoàn thành picking theo quy tắc delivery; chưa chắc đã PGI |
| Loading WT | Open | Chưa có bằng chứng loading hoàn tất |
| ERP outbound delivery | GI not posted | Hạch toán GI chưa hoàn thành; cần kiểm tra đồng bộ nếu EWM đã post |
| Material document | Posted, không bị reversal | Bằng chứng hàng đã ghi nhận tăng/giảm tồn tại kỳ post tương ứng |

Không đánh đồng **open WT** với *lost stock*. WT mở chỉ nói chưa ghi nhận công việc hoàn tất, không xác định lượng thiếu về vật lý. Với WT qua nhiều bước, kiểm tra hàng tại vị trí cuối cùng được xác nhận.

### 7.3. Hàng đang di chuyển và vị trí tạm

Trong kho có **process-oriented** hoặc **layout-oriented storage control**, một HU có thể đi theo chuỗi bin: **GR → deconsolidation → high rack**, hoặc **storage bin → packing → staging → door/loading**. Khi một WT ở giữa chuỗi đã confirmed và WT sau còn mở, stock có thể đang ở bin trung gian; điều này là hợp lệ nếu nằm trong thời gian xử lý và có người chịu trách nhiệm.

Các chỉ số theo dõi nên bao gồm **tuổi WT chưa xác nhận**, **lượng tồn staging qua ca**, **số exception chưa xử lý**, **số delivery đã PGI nhưng interface chưa hoàn tất**, bên cạnh chênh lệch tồn cuối kỳ.

## 8. Phép đối chiếu tồn kho giữa MM-IM và EWM

### 8.1. Chọn đúng phạm vi, đơn vị và thời điểm

Để đối chiếu **tồn tổng theo MM-IM/SLoc** với **tồn theo EWM**, cần áp dụng mapping plant/SLoc/warehouse và phạm vi stock ownership/stock type. Không so:

- Tồn **unrestricted-use** ở MM-IM với tổng mọi stock type EWM có cả quality/blocked.
- Tồn riêng **một storage bin** với tổng SLoc.
- Stock của **batch A** với vật tư cùng mã nhưng **batch B**.
- Kho EWM đã post GI nhưng S/4HANA chưa xử lý xong thông điệp, nếu không ghi nhận trạng thái **đang đồng bộ**.
- Tồn hàng thuộc nhà cung cấp/khách hàng hoặc special stock với hàng thuộc sở hữu doanh nghiệp.

Với một phạm vi đã chuẩn hóa, phép kiểm tra tổng quát:

\[
Q_{\text{closing}} =
Q_{\text{opening}}
+Q_{\text{net GR}}
-Q_{\text{net GI}}
+Q_{\text{other net movements}}
+Q_{\text{authorized inventory adjustments}}.
\]

Trong đó *net GR* và *net GI* phải trừ các chứng từ đảo/hoàn theo quan hệ thực, quy đổi cùng base UoM và kỳ chụp. *Other movements* gồm điều chuyển qua biên phạm vi báo cáo, chuyển stock type, hạch toán hàng đặc biệt... với dấu được thiết kế rõ ràng. **Chuyển bin nội bộ trong cùng phạm vi tổng kho không làm tăng tổng tồn**.

Nếu muốn nhìn theo luồng putaway:

\[
Q_{\text{inbound already GR'd}}
=Q_{\text{in final bins}}
+Q_{\text{in receiving/intermediate bins}}
+Q_{\text{other accounted locations}},
\]

nhưng phương trình này chỉ đúng **cho cùng tập hàng inbound và snapshot**, không cộng thêm stock của các đợt nhập khác, và mỗi HU/stock segment chỉ được tính **một lần**. Một số trường hợp hàng đang vận chuyển/di chuyển có cách ghi nhận đặc thù, cần dùng stock monitor và quan hệ WT của hệ thống để phân loại đúng.

### 8.2. Mô hình phân loại chênh lệch

| Nhóm | Biểu hiện | Điểm điều tra |
|---|---|---|
| **DOCUMENT_MISMATCH** | PO/inbound/outbound không khớp document thực thi | Reference, item mapping, split/merge, lịch sử sửa delivery |
| **RECEIPT_SHORTAGE/OVERAGE** | Lượng đếm nhận thực khác expected | ASN/PO, scan HU, biên bản nhận, GR posting |
| **OPEN_PUTAWAY** | GR đã post nhưng lượng còn GR/staging; WT chưa confirm | WT source/destination, user, ca xử lý, HU |
| **BIN_OR_HU_MISMATCH** | Hàng đúng tổng kho, sai bin/HU/batch | Di chuyển tiếp, RF scan, HU content, count |
| **STOCK_TYPE_MISMATCH** | Có hàng tổng nhưng không available | Quality/blocked, posting change, availability group |
| **PICKING_SHORTAGE** | Confirmed pick thấp hơn yêu cầu | WT exception, remaining pick, available stock, bin count |
| **GI_NOT_POSTED** | Pick/pack/loading hoàn tất nhưng chưa PGI | Delivery goods movement status, posting prerequisite, log |
| **INTEGRATION_PENDING/ERROR** | EWM và S/4HANA chênh tại snapshot | Queue/message, thời gian, mapping, inbound/outbound logs |
| **REVERSAL_OR_DUPLICATE** | Bị đảo nhưng báo cáo vẫn cộng hoặc cùng message xử lý lặp | Document flow, reversal link, idempotency/correlation |
| **PHYSICAL_DIFFERENCE** | Book stock khác count vật lý sau khi loại trừ vận chuyển/staging | Cycle count, investigation, approved inventory difference |
| **VALUATION_DIFFERENCE** | Lượng khớp, FI/stock value khác | Price control, material document, period, ledger, currency |

Không dùng một mã ngoại lệ chung **“tồn kho lệch”** cho tất cả trường hợp; cách giải quyết thiếu 4 EA từ nhà cung cấp khác hoàn toàn cách giải quyết 26 EA còn staging hoặc message GI chưa đến ERP.

### 8.3. Theo dõi thông điệp và nhất quán hệ thống

Trong mô hình **decentralized EWM**, dữ liệu giao nhận và hàng tồn được đồng bộ với S/4HANA qua lớp tích hợp; khi thông điệp/queue chưa hoàn tất, các hệ thống có thể chưa nhất quán tức thời. Trong **embedded EWM**, vẫn cần xem status, queue và cơ chế cập nhật cụ thể nếu có. Khi kiểm tra:

1. Chốt **nguồn sự kiện** (EWM GR/GI, WT confirmation), **thời điểm post** và **thời điểm ERP nhận**.
2. Tra **message/queue ID**, trạng thái **processed/failed/waiting** và application log tương ứng.
3. Xác minh **business object** tại đích đã có chứng từ hoặc thay đổi chưa trước khi cho retry.
4. Nếu có lỗi, sửa **nguyên nhân** rồi reprocess theo phân quyền, giữ correlation ID và tránh post lặp.
5. Chụp lại tồn cùng khóa sau khi queue ổn định; phân biệt **độ trễ tích hợp** với **sai lệch vật lý**.

Với triển khai có chức năng kiểm tra đồng bộ, **/SCWM/ERP_STOCKCHECK** là một công cụ SAP công bố để so stock EWM–ERP. Việc áp dụng giao dịch/báo cáo này tùy phiên bản, quyền và kiến trúc; kết quả phải được đọc với mapping stock type và pending movements. Không dùng chức năng điều chỉnh số tồn trực tiếp trước khi xác nhận nguyên nhân và phê duyệt.

### 8.4. Một mẫu logic cho báo cáo đối chiếu

```text
SCOPE_KEY:
  material + plant + storage_location/warehouse_mapping
  + batch/stock_segment/ownership (nếu áp dụng)
  + stock_type_mapping + base_unit + as_of_timestamp

CHECKPOINTS:
  inbound_expected / physically_received / GR_posted
  putaway_WT_planned / putaway_WT_confirmed / open_WT
  outbound_expected / picking_WT_confirmed / open_pick
  GI_posted / ERP_message_processed

BALANCE:
  book_closing = book_opening + net_inflows - net_outflows
  delta_stock  = compatible_EWM_stock - compatible_IM_stock

TRIAGE:
  If integration_pending -> INTEGRATION_PENDING
  Else if open movement explains bin gap -> OPEN_MOVEMENT
  Else if difference remains after matching scope and snapshot
    -> investigate PHYSICAL_DIFFERENCE / DOCUMENT_MISMATCH
```

Đoạn trên là **logic thiết kế**, không phải mã lệnh SAP hay một SQL query chạy trực tiếp. Tùy kiến trúc, tồn kho EWM có thể được tách thành nhiều stock key và warehouse tasks; trước khi tổng hợp, phải xác định cách đếm hàng đang di chuyển để tránh **double count**.

## 9. Tình huống xuyên suốt A: nhận hàng và putaway chưa hoàn tất

### 9.1. Dữ kiện

Nhà máy **VN01**, SLoc **E001**, warehouse **WH01** nhận vật tư **RM-110**, đơn vị **EA**, từ PO **4500004100**, inbound delivery **1800000410**. Không có batch/stock đặc biệt; chưa phát sinh đảo chứng từ. Giả định snapshot được lấy sau GR và trước khi xử lý nốt WT:

| Mốc chứng từ | Số lượng | Trạng thái |
|---|---:|---|
| PO/inbound delivery dự kiến | 120 EA | Open theo lượng dự kiến ban đầu |
| Kho kiểm đếm thực nhận | 116 EA | Có biên bản thiếu 4 EA so với kế hoạch |
| GR material document đã post | 116 EA | Thành công; chưa bị reversal |
| WT putaway 01: GR area → A-01-01 | 60 EA | Confirmed 60 EA |
| WT putaway 02: GR area → A-01-02 | 30 EA | Confirmed 30 EA |
| WT putaway 03: GR area → A-01-03 | 26 EA | **Open**, chưa confirmed |
| Số hàng đang ở GR area | 26 EA | EWM stock hợp lệ ở bin tạm |

### 9.2. Đối chiếu từng lớp

**Theo inbound:** lượng thiếu từ nhà cung cấp là **120 − 116 = 4 EA**. Cần đối chiếu biên bản và quyết định tiếp tục nhận thiếu, yêu cầu giao bù hoặc điều chỉnh PO/delivery theo quy trình mua hàng. Đây **không phải** chênh lệch do putaway.

**Theo MM-IM:** đã có **GR net = 116 EA**, nếu các điều kiện khác không đổi thì lượng này được phản ánh trong tồn hợp lệ thuộc phạm vi SLoc theo nghiệp vụ GR. Không lấy lượng đã cất 90 EA làm lượng GR thực tế.

**Theo EWM:** hàng tại final bin **60 + 30 = 90 EA**; còn ở khu nhận **26 EA**. Tổng trong phạm vi inbound và snapshot **90 + 26 = 116 EA**, bằng lượng GR. Vì vậy:

\[
\Delta Q_{\text{stock}}=116-116=0\ \text{EA}.
\]

Kho đang có **26 EA putaway chưa hoàn tất**, nhưng chưa có bằng chứng mất hàng. Lượng WT-003 “planned 26” không được cộng thêm vào tổng tồn như một nguồn hàng thứ hai.

### 9.3. Công việc cần làm và nghiệm thu

1. **MM/Purchasing:** giải quyết **4 EA thiếu so với PO** bằng biên bản, liên hệ người cung cấp hoặc yêu cầu giao tiếp theo; không GR ảo.
2. **Warehouse:** xác nhận **26 EA** thật sự còn ở GR area, HU/batch đúng, WT-003 được giao người thực hiện.
3. **Warehouse operator:** di chuyển 26 EA đến bin hợp lệ và confirm WT-003 theo dữ kiện thực tế.
4. **Functional:** chụp trạng thái WT và tồn theo bin sau xử lý. Khi WT-003 hoàn tất, final bin có thể tổng cộng **116 EA**, GR area bằng **0 EA** cho đợt nhận này, còn **MM-IM tổng vẫn 116 EA** nếu không có nghiệp vụ khác.
5. **Nếu lệch:** chỉ mở điều tra physical difference khi hàng ở vị trí dự kiến không còn và không thể truy qua WT/HU/di chuyển khác; thực hiện kiểm đếm, nguyên nhân và chứng từ điều chỉnh theo quyền.

### 9.4. Các kết luận sai cần bác bỏ

- “Đã nhận 120 EA vì delivery ghi 120”: **sai**, thực nhận và GR đều 116 EA.
- “ERP báo 116, final bin 90 nên tồn EWM lệch 26”: **sai** khi 26 EA đang ở GR area và nằm trong cùng phạm vi.
- “WT-003 mở nên GR chưa thành công”: **sai** trong giả định này vì material document GR 116 EA đã post.
- “Cho confirm WT-003 dù chưa cất để báo cáo sạch”: **sai về vận hành**, không có bằng chứng di chuyển thực.

## 10. Tình huống xuyên suốt B: picking thiếu và PGI

### 10.1. Dữ kiện độc lập

Đây là **tình huống khác**, không cộng số lượng với tình huống A. Warehouse **WH01**, plant **VN01**, SLoc **E001**, vật tư thành phẩm **FG-220**, UoM **EA**. Ảnh chụp trước khi bắt đầu outbound xác nhận tổng **200 EA** trong phạm vi kho phù hợp. Outbound delivery **8000005200** yêu cầu **75 EA**.

Kho tạo WT-200 để pick **75 EA** từ bin **B-02-01**. Nhân viên thực tế chỉ pick **68 EA** và xác nhận WT với exception về **7 EA chưa lấy**. Hàng 68 EA được đưa sang khu staging, chưa PGI.

| Ảnh chụp | Pick confirmed | PGI posted | Tồn EWM trong phạm vi | Tồn MM-IM trong phạm vi |
|---|---:|---:|---:|---:|
| Trước picking | 0 EA | 0 EA | 200 EA | 200 EA |
| Sau picking, **trước PGI** | 68 EA | 0 EA | 200 EA (gồm 68 EA ở staging) | 200 EA |
| Sau quyết định giao 68 EA và **PGI thành công** | 68 EA | 68 EA | 132 EA | 132 EA |

**Diễn giải:** 68 EA đã pick chỉ thay đổi vị trí/trạng thái xử lý trước PGI; **không làm giảm tổng tồn MM-IM** trong giả định. Sau khi delivery quantity được điều chỉnh hợp lệ còn 68 EA, xuất thực tế đúng 68 EA và GI đã phản ánh vào S/4HANA, tổng tồn giảm từ 200 xuống **132 EA**. Phần **7 EA** chưa pick phải được theo dõi bằng nghiệp vụ xử lý đơn hàng/giao bù; không được giả định đã giao đủ 75 EA.

Nếu chính sách yêu cầu giao đủ 75 EA, thay vì giảm delivery, cần tìm thêm hàng và tạo WT bổ sung **7 EA**, xác nhận thực lấy, hoàn thành packing/loading rồi PGI **75 EA**. Khi đó, nếu không có giao dịch nào khác, tổng tồn còn **125 EA**. Hai phương án là **lựa chọn độc lập**, không đồng thời cộng tác động 68 và 75 EA.

### 10.2. Nếu PGI tại EWM đã post nhưng ERP còn 200 EA

Trước khi kết luận lệch tồn vật lý 68 EA:

1. Tìm **EWM GI posting result** của delivery 8000005200 và chứng từ/ID tham chiếu.
2. Kiểm tra **message/queue** gửi cập nhật sang S/4HANA có đang *waiting/failed* không.
3. Tra **ERP material document** và outbound delivery goods movement status; chưa có vật tư xuất thì chưa gọi đồng bộ hoàn tất.
4. Khi queue được xử lý thành công và số liệu cập nhật, mới đối chiếu **132 EA ↔ 132 EA** trên cùng snapshot.
5. Nếu đã có material document nhưng tổng vẫn 200 EA, rà plant/SLoc, ownership, stock type, batch, ngày hạch toán, reversal và những movement khác; không tự phát hành GI lần hai.

### 10.3. Nếu picking bị thiếu do không tìm thấy hàng vật lý

Giả sử một nhân viên tuyên bố bin còn **12 EA** trên hệ thống nhưng thực tế chỉ có **5 EA**. Phần thiếu **7 EA** có thể là *physical stock difference* cần điều tra; nó **khác** với **7 EA chưa pick theo delivery** trừ khi đã xác minh trùng nguồn gốc. Kiểm tra lịch sử WT, hàng đã chuyển sang HU/bin khác, reservation, quality/blocked stock và cycle count. Nếu thực sự mất hàng, xử lý inventory difference theo ngưỡng, quyền và định khoản được phê duyệt.

## 11. Phương pháp truy nguyên và sửa sai có kiểm soát

### 11.1. Quy trình sáu bước

1. **Định nghĩa vấn đề đúng cấp:** lệch delivery, lệch GR/GI, lệch putaway/picking status, lệch bin/HU hay lệch EWM–MM-IM? Chốt kỳ, UoM, phạm vi.
2. **Xác định sự kiện cuối có bằng chứng:** chứng từ và trạng thái gần nhất đã được post/confirmed, cùng timestamp. Không suy “confirmed” từ “WT created” hoặc “GI posted” từ “picking completed”.
3. **Lần theo document flow:** PO/STO → inbound/delivery → EWM request → WT/WO → confirmation → GR/GI material document → ERP stock/FI, đúng hướng nghiệp vụ.
4. **Loại trừ chênh lệch hợp lệ:** stock ở staging, WT nhiều bước, queue đang chờ, batch/stock type, hàng quality/blocked, UoM, reversal, split và khác snapshot.
5. **Xác định chủ sở hữu và giải pháp:** purchasing (thiếu nhà cung cấp), warehouse (WT/scan), master data (bin/strategy), integration (message), MM/SD (delivery/GR/GI), FI (posting/valuation).
6. **Sửa nguồn gây lỗi, retest và đóng ngoại lệ:** chỉ tạo/reprocess chứng từ theo quyền, rà tác động đầu cuối, lưu before/after, log ID và người duyệt.

### 11.2. Các điểm kiểm tra trên hệ thống

Ở các hệ thống SAP GUI/EWM hỗ trợ, có thể gặp **/SCWM/MON** để theo dõi tồn EWM, WT, HU và delivery; **/SCWM/PRDI** để xem/xử lý inbound delivery; **/SCWM/PRDO** cho outbound delivery order; **/SCWM/ERP_STOCKCHECK** khi cần kiểm tra đồng bộ EWM–ERP. Tại S/4HANA, có thể dùng các ứng dụng quản lý inbound/outbound delivery, stock overview, material document và MIGO theo quyền đã cấp. Với **WM/Stock Room Management**, kiểm tra đối tượng **transfer order/transfer requirement/quant** theo ứng dụng phù hợp, không tìm EWM WT trong kho không dùng EWM.

Đây là **gợi ý điểm vào**, không phải khẳng định transaction có ở mọi deployment, đặc biệt S/4HANA Cloud Public Edition. Cần xác nhận app Fiori, release, quyền, dữ liệu chủ và customizing thực tế.

### 11.3. Xử lý đúng loại ngoại lệ

| Bằng chứng cuối cùng | Hành động phù hợp | Hành động cần tránh |
|---|---|---|
| Thực nhận 96, inbound expected 100 | Phân loại 4 thiếu, xử lý chứng từ mua hàng và GR đúng thực nhận | GR thêm 4 không có hàng |
| GR 100, 20 EA còn ở GR area với WT mở | Hoàn tất putaway hoặc theo dõi tồn staging | Ghi “mất 20 EA” vì bin cuối mới có 80 |
| WT picking confirmed 68/75 | Kiểm tra thiếu 7, pick bổ sung hoặc điều chỉnh delivery được duyệt | PGI 75 khi chỉ giao 68 |
| EWM PGI có chứng từ, ERP queue lỗi | Tra queue, sửa lỗi và reprocess có kiểm soát, xác minh target | Post GI lặp lại bằng tay |
| Book EWM và ERP khớp nhưng đếm vật lý thiếu | Kiểm đếm độc lập, tra HU/bin/movement, duyệt adjustment | Chỉnh số trước khi xác minh |
| Tồn lượng khớp nhưng sai batch hoặc stock type | Điều tra movement/posting change, master data, quality decision | Trộn batch và stock type để báo tỷ lệ khớp |
| Stock số lượng khớp nhưng FI value khác | Tra accounting document, price control, period, ledger/currency | Tự gán chênh lệch giá cho WT |

**Một nguyên tắc quan trọng:** sửa lỗi **chứng từ** bằng quy trình chứng từ (reversal, điều chỉnh delivery, reprocess message), sửa lỗi **vị trí** bằng kiểm soát di chuyển kho, và sửa lỗi **đếm thực tế** qua physical inventory/cycle counting có phê duyệt. Không dùng tùy tiện goods movement để bù một chênh lệch chưa rõ nguyên nhân.

## 12. Bộ tiêu chí nghiệm thu luồng kho

Một luồng nhận hàng/xuất hàng được coi đã đối chiếu khi đáp ứng các điều kiện phù hợp với phạm vi:

| Tiêu chí | Bằng chứng cần có |
|---|---|
| **Đúng chứng từ nguồn** | PO/STO, inbound/outbound delivery và item nối đúng với warehouse request |
| **Đúng sản phẩm và ownership** | Material, plant, SLoc, warehouse, batch, serial, HU, special stock |
| **Đúng số lượng và UoM** | Expected, received, net GR, putaway, picked, net GI được chuẩn hóa và giải thích |
| **Đúng vị trí** | Hàng hiện ở receiving/staging/final bin/pick zone nào; không double count |
| **Đúng status** | WT, WO, picking, packing/loading, GR/GI được xác nhận ở mốc riêng |
| **Đúng kỳ và thông điệp** | Posting date, message/queue status, hệ thống nguồn/đích đã ổn định |
| **Đúng tồn và giá trị** | Stock type/owner đúng; quantity và FI valuation được đối chiếu khi phát sinh bút toán |
| **Đúng xử lý ngoại lệ** | Shortage, damage, WT open, bin/HU mismatch, failed GI, difference đã phân loại |
| **Đúng trách nhiệm** | Người thực hiện, người duyệt, ID chứng từ, thời điểm và kết quả retest |

### 12.1. Mẫu nhật ký đối chiếu

| Trường | Ví dụ |
|---|---|
| Reconciliation ID | REC-WH01-20270118-01 |
| Process | Inbound → Putaway |
| System/plant/SLoc/warehouse | S/4HANA–EWM / VN01 / E001 / WH01 |
| Reference | PO 4500004100 / Inbound 1800000410 |
| Material/UoM | RM-110 / EA |
| Snapshot | 18/01/2027 15:00 ICT |
| Expected / actual receiving | 120 EA / 116 EA |
| GR / final-bin / receiving-bin | 116 / 90 / 26 EA |
| Exception | RECEIPT_SHORTAGE = 4 EA; OPEN_PUTAWAY = 26 EA |
| Supporting evidence | GR material document, WT-001/002/003, stock monitor, scan HU |
| Owner & action | Purchasing xử lý thiếu 4; Warehouse hoàn tất WT-003 |
| Retest | Final bin 116, receiving bin 0, GR 116; lượng thiếu nhà cung cấp còn được theo dõi |

Mẫu trên có **hai ngoại lệ khác bản chất**. Đóng **OPEN_PUTAWAY** sau khi WT xác nhận không đồng nghĩa đóng luôn **RECEIPT_SHORTAGE** trước nhà cung cấp.

### 12.2. Kiểm thử chức năng nên bao phủ

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Nhận đủ và cất đủ | Expected = net GR = tổng stock đã cất; WT confirmed; không tồn đọng staging |
| Nhận thiếu hợp lệ | GR đúng thực nhận; giao thiếu được ghi nhận, không có stock ảo |
| Putaway hai bước | Hàng qua bin trung gian không bị cộng hai lần; truy được HU/WT |
| Putaway còn WT mở | Tổng stock không lệch nếu hàng còn tại vị trí hợp lệ; trạng thái open được báo rõ |
| Batch/serial hoặc stock type không hợp lệ | Không gộp sai; cảnh báo và xử lý theo validation |
| Pick thiếu, giao bổ sung | Tạo WT tiếp hợp lệ, picked = delivery cuối và GI đúng số xuất |
| Pick thiếu, giảm delivery được duyệt | Delivery cuối phản ánh actual, phần chưa giao được quản lý riêng |
| Pick xong nhưng chưa PGI | Picking completed và GI pending thể hiện riêng; MM-IM chưa giảm trước khi post |
| GI hoàn tất nhưng queue ERP treo | Phát hiện integration error và reprocess an toàn, không tạo GI trùng |
| Chứng từ đảo GR/GI | Net quantity đã trừ reversal, document flow truy được |

## 13. Bài luyện tập tự kiểm tra

### Đề bài A — Nhận hàng, GR và putaway

Inbound yêu cầu **160 EA** vật tư **RM-500**, kho đếm thực nhận **156 EA**, material document GR hợp lệ **156 EA**. EWM xác nhận đưa **100 EA** vào bin A, **36 EA** vào bin B; **20 EA** còn ở khu tiếp nhận, WT đang open. Không có stock khác hoặc đảo chứng từ. Hãy tính (i) lượng thiếu so expected, (ii) lượng putaway đã xác nhận, (iii) tổng tồn thuộc đợt nhận và (iv) có chênh lệch giữa GR và tổng tồn EWM hay không.

### Đề bài B — Picking và GI

Outbound delivery yêu cầu **90 EA**. Kho xác nhận WT picking **82 EA**, đặt ở staging. Chưa post GI. Người lập báo cáo kết luận “đã xuất 82 EA, ERP cần giảm 82 EA”. Hãy chỉ ra kết luận nào chưa có bằng chứng và nêu hai phương án hợp lệ cho **8 EA** chưa pick.

### Đề bài C — Khác cấp stock

MM-IM hiển thị **100 EA unrestricted-use**, **20 EA quality inspection** cùng một SLoc và material. EWM có **70 EA unrestricted** ở bin A, **30 EA unrestricted** ở bin B, **20 EA quality inspection** ở khu kiểm tra. Có chênh lệch lượng không? Nếu nhân viên báo EWM tổng 120 khác ERP 100 thì đã sai ở đâu?

### Đề bài D — Đồng bộ thông điệp

EWM đã PGI **40 EA** của delivery X và có chứng từ GI thành công. S/4HANA hiện chưa thấy material document GI; báo queue EWM → S/4HANA ở trạng thái lỗi. Có nên chạy MIGO để post thêm 40 EA không? Hãy nêu trình tự xử lý.

### Đề bài E — Xác nhận hàng qua nhiều WT

Một HU chứa **24 EA** đi từ GR area tới bin trung gian qua WT-01 confirmed, sau đó tới final bin qua WT-02 confirmed. Báo cáo cộng confirmed quantity của cả hai WT được **48 EA** và khẳng định đã nhập kho 48 EA. Hãy xác định lỗi và cách lập báo cáo đúng.

### Đáp án tự đối chiếu

**A.** Thiếu so expected **160 − 156 = 4 EA**; đã putaway **100 + 36 = 136 EA**; stock của đợt nhận gồm **136 + 20 = 156 EA**. GR = 156 và stock EWM cùng scope = 156 nên **delta = 0 EA**. Vẫn còn **20 EA OPEN_PUTAWAY**, và có **4 EA RECEIPT_SHORTAGE**; hai ngoại lệ cần owner khác nhau.

**B.** Mới có **82 EA picked confirmed**, **GI posted = 0 EA** nên chưa có căn cứ nói ERP đã xuất 82 EA. Có thể (1) pick bổ sung **8 EA** rồi giao đủ **90 EA**, hoặc (2) theo chính sách giảm delivery còn **82 EA**, theo dõi phần 8 EA chưa giao và chỉ PGI 82 EA sau khi hoàn tất điều kiện. Không tạo GI chỉ để khớp WT.

**C.** Không lệch: MM-IM toàn bộ stock đúng scope **100 + 20 = 120 EA**, EWM **70 + 30 + 20 = 120 EA**. So EWM bao gồm quality **120** với ERP chỉ unrestricted **100** là sai **phạm vi stock type**.

**D.** Không tự post GI lần nữa. Kiểm tra ID chứng từ, nguồn EWM và tương quan queue, sửa lỗi xử lý thông điệp, reprocess theo quy trình và xác minh S/4HANA có material document đúng reference. Nếu đã có GI trong ERP nhưng báo cáo chưa thấy, kiểm tra period, SLoc và quyền lọc.

**E.** Cùng **24 EA** đi qua hai công việc, không phát sinh hai lần nhận. Báo cáo có thể ghi **hai WT đã confirmed** và trạng thái hàng **24 EA tại final bin**; GR/inbound được kiểm tra riêng theo material document, không lấy **24 + 24 = 48 EA** làm tồn.

## 14. Nguồn tham khảo SAP và thuật ngữ

Các liên kết chính thức dưới đây mô tả cơ chế tổng quát; cần kiểm tra tài liệu theo **release/deployment** sử dụng và phạm vi cấu hình tại doanh nghiệp:

1. [SAP Help — Goods Receipt trong EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/4cc8cb53ad377114e10000000a174cb4.html): tạo warehouse request và warehouse task cho putaway.
2. [SAP Help — Putaway by Warehouse Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/7c74fb53a544ef1ae10000000a441470.html): quy trình xác nhận HU/product, source và destination bin bằng RF.
3. [SAP Help — Handling Differences When Picking for Warehouse Request](https://help.sap.com/docs/PRODUCT_ID/9832125c23154a179bfa1784cdc9577a/88cdcb53ad377114e10000000a174cb4.html): xác nhận picking thiếu và xử lý phần còn lại hoặc điều chỉnh delivery.
4. [SAP Help — Inventory Synchronization](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/2d95c3180a974e0aad07556ee4d28e94/0261b6531de6b64ce10000000a174cb4.html): kiểm tra stock giữa SAP EWM và SAP S/4HANA; công cụ /SCWM/ERP_STOCKCHECK trong phạm vi hỗ trợ.
5. [SAP Help — Goods Issue Processing with Reference to Outbound Delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/8aa7bf532e64b44ce10000000a174cb4.html): phân biệt hoạt động picking và goods issue posting theo outbound delivery.

**Từ viết tắt:** **GR** = Goods Receipt (nhập hàng), **GI/PGI** = Goods Issue/Post Goods Issue (xuất hàng/ghi xuất), **WT** = Warehouse Task, **WO** = Warehouse Order, **HU** = Handling Unit, **IM** = Inventory Management, **EWM** = Extended Warehouse Management, **SLoc** = Storage Location, **ODO** = Outbound Delivery Order, **RF** = Radio Frequency, **ASN** = Advanced Shipping Notification.

**Nguyên tắc cốt lõi:** Muốn chứng minh luồng kho đã xử lý đúng, phải đối chiếu **chứng từ nguồn → thực nhận/thực lấy → WT và xác nhận → bin/HU/stock type → GR/GI → tồn kho MM-IM và trạng thái tích hợp**, trên cùng phạm vi dữ liệu và thời điểm logic. **Một lần scan, một WT confirmed và một material document là ba loại bằng chứng khác nhau**; chỉ khi nối được đúng quan hệ mới có thể phân loại chênh lệch tồn và quyết định xử lý.
