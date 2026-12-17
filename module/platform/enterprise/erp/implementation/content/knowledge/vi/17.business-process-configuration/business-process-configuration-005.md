# Phương pháp quản lý tồn kho, lô, serial và định giá theo phạm vi

## 1. Mục tiêu cấu hình tồn kho trong ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Cấu hình tồn kho nằm ở giao điểm của mua hàng, kho, sản xuất, bán hàng, chất lượng, kế toán và báo cáo. Một giao dịch nhập kho không chỉ làm tăng số lượng; nó còn có thể thay đổi quyền sở hữu, trạng thái sử dụng, giá trị tồn, giá vốn, công nợ trung gian và khả năng truy xuất nguồn gốc.

Thiết kế đúng phải trả lời bốn nhóm câu hỏi:

1. **Hàng đang ở đâu và thuộc phạm vi tổ chức nào?** Pháp nhân, plant, warehouse, storage location, bin, kho bên thứ ba hay hàng đang vận chuyển?
2. **Hàng nào và có đặc tính truy xuất gì?** Mã vật tư, đơn vị tính, lô (lot/batch), serial, hạn dùng, ngày sản xuất, nhà cung cấp và nguồn gốc?
3. **Hàng có được phép sử dụng/giao dịch không?** Available, quality inspection, blocked, quarantine, damaged, consignment, in transit hoặc trạng thái khác?
4. **Giá trị hàng được xác định và ghi nhận ở cấp nào?** Phương pháp định giá, valuation area, cost book, currency, cost layer, landed cost, standard cost và bút toán liên quan?

Nếu các khái niệm bị trộn lẫn, doanh nghiệp có thể thấy tồn kho vật lý nhưng không thể bán; có số lượng đúng nhưng giá trị sai; có serial nhưng không truy được lịch sử; hoặc chuyển hàng giữa hai kho mà vô tình tạo bút toán như giao dịch liên công ty.

Sau bài học, người học có thể:

- Phân biệt số lượng vật lý, số lượng khả dụng, quyền sở hữu, trạng thái chất lượng và giá trị kế toán.
- Thiết kế phạm vi quản lý tồn theo pháp nhân, plant, warehouse, storage location và bin.
- Chọn khi nào quản lý theo lot, khi nào theo serial, khi nào chỉ cần mã vật tư và thuộc tính.
- Xây quy tắc nhận diện, đánh số, truy xuất, hạn dùng, giữ hàng và thu hồi.
- Phân biệt phương pháp định giá và cấp định giá; hiểu luồng từ nhập hàng đến xuất kho/giá vốn.
- Thiết kế kiểm kê, điều chỉnh, điều chuyển, hàng ký gửi, hàng đang vận chuyển và đối soát.
- Chuyển yêu cầu thành cấu hình, quyền, tích hợp, migration, SIT/UAT và cutover.

**Phạm vi và lưu ý:** bài trình bày nguyên tắc trung lập với nhà cung cấp. Tên đối tượng, cấp định giá, cách tính giá và bút toán cụ thể phụ thuộc ERP, edition, module, chế độ kế toán, thuế và chính sách doanh nghiệp. Các ví dụ số liệu là giả định học tập; Finance/Costing Owner phải xác nhận phương pháp áp dụng trước khi cấu hình và nghiệm thu.

## 2. Phân biệt các chiều tồn kho

Một con số “tồn kho = 100” chưa đủ để vận hành. Cần biết 100 đơn vị đó thuộc ai, ở đâu, trạng thái nào, có thể dùng cho nhu cầu nào và giá trị bao nhiêu.

### 2.1. Các chiều cốt lõi

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| **Item/Product** | Đang quản lý loại hàng nào? | HH-001, nguyên liệu thép. |
| **Organization** | Thuộc pháp nhân/đơn vị nào? | LE01, plant PL01. |
| **Location** | Đang ở đâu? | WH01, bin A-01-03. |
| **Ownership** | Ai sở hữu hàng? | Công ty, nhà cung cấp ký gửi, khách hàng gửi giữ. |
| **Inventory status** | Hàng có thể dùng cho mục đích nào? | Available, QC hold, blocked. |
| **Lot/Batch** | Thuộc lô sản xuất/nhập nào? | LOT-2027-081. |
| **Serial** | Đơn vị riêng lẻ nào? | SN-00001842. |
| **Condition/Quality** | Chất lượng hoặc tình trạng ra sao? | Chờ kiểm, đạt, lỗi, hư hỏng. |
| **Quantity/UOM** | Có bao nhiêu và theo đơn vị nào? | 25 thùng, tương đương 300 chiếc. |
| **Valuation** | Giá trị ghi nhận là bao nhiêu? | 18.000.000 VND theo cost layer. |
| **Time** | Phát sinh, nhận, ghi sổ và hết hạn khi nào? | Ngày nhận, ngày sản xuất, hạn dùng, posting date. |

### 2.2. Không đồng nhất các loại số lượng

- **On-hand quantity:** số lượng hệ thống ghi nhận đang có trong phạm vi tồn đã xác định.
- **Available quantity:** lượng có thể cấp phát/bán sau khi trừ phần giữ chỗ, kiểm tra, khóa hoặc hạn chế theo quy tắc.
- **Reserved/allocated:** lượng đã được giữ cho đơn hàng, lệnh sản xuất hoặc nhu cầu cụ thể.
- **In-transit:** lượng đã rời điểm gửi nhưng chưa được xác nhận nhận tại điểm đến.
- **Quality inspection/blocked:** lượng đang chờ kiểm tra hoặc bị ngăn sử dụng.
- **Consigned/third-party stock:** lượng có mặt tại kho nhưng quyền sở hữu có thể thuộc bên khác.

Một số ERP tính Available bằng công thức và tập hợp trạng thái khác nhau. Không hard-code một công thức dùng chung; phải xác định chính sách reservation, allocation, safety stock, picking, quality hold và warehouse task trong sản phẩm được chọn.

### 2.3. Ví dụ một kho có nhiều trạng thái

Kho WH01 đang có 1.000 chiếc:

| Trạng thái | Số lượng | Ý nghĩa |
|---|---:|---|
| Available | 620 | Có thể cấp phát theo rule. |
| Reserved | 180 | Đã giữ cho đơn hàng. |
| Quality inspection | 120 | Chưa được phép xuất cho tới khi QC quyết định. |
| Blocked/damaged | 50 | Không được sử dụng bình thường. |
| In picking | 30 | Đã được đưa vào tác vụ lấy hàng, chưa hoàn tất xuất. |
| **Tổng on-hand tại kho** | **1.000** | Cần xác định quy tắc cộng trạng thái theo sản phẩm. |

Nếu báo cáo Available hiển thị 620 nhưng người dùng kho cộng tất cả vị trí vật lý ra 1.000, đó không nhất thiết là chênh lệch. Báo cáo phải công bố rõ đang đo on-hand, unrestricted, available-to-promise hay một đại lượng khác.

## 3. Xác định phạm vi quản lý tồn kho

### 3.1. Các cấp tổ chức thường gặp

| Cấp | Vai trò trong quản lý tồn | Câu hỏi cấu hình |
|---|---|---|
| **Legal Entity/Company Code** | Ranh giới pháp nhân và/hoặc kế toán. | Hàng thuộc pháp nhân nào, sổ và báo cáo nào ghi nhận? |
| **Plant** | Đơn vị vận hành, sản xuất hoặc cung ứng theo mô hình ERP. | Plant nào lập kế hoạch, nhận, sản xuất hoặc xuất? |
| **Warehouse** | Đơn vị điều hành kho hoặc quản lý tồn. | Tồn và tác vụ kho được quản lý ở cấp nào? |
| **Storage Location/Subinventory** | Phân vùng tồn trong plant hoặc kho. | Có cần tách nguyên liệu, thành phẩm, hàng QC, hàng trả? |
| **Zone/Bin** | Vị trí vật lý chi tiết trong WMS. | Có cần quản lý vị trí, sức chứa, đường đi và tác vụ? |
| **Inventory Organization** | Đối tượng tổ chức tồn theo thuật ngữ của một số ERP. | Cấp này kiểm soát ownership, transaction và valuation ra sao? |

Không phải sản phẩm nào cũng dùng đủ các cấp hoặc cùng tên gọi. Một số ERP quản lý inventory organization riêng với financial organization; một số dùng plant/storage location; một số WMS có warehouse/bin độc lập và đồng bộ số dư với ERP.

### 3.2. Chọn cấp quản lý tồn

Chọn cấp dựa trên:

- Nơi doanh nghiệp cần ghi nhận số lượng và quyền sở hữu.
- Cấp lập kế hoạch vật tư, bổ sung, điều chuyển và kiểm kê.
- Ranh giới pháp nhân, thuế và báo cáo được xác nhận.
- Cấp áp dụng định giá, cost book hoặc valuation area trong ERP.
- Cấp phân quyền kho và chịu trách nhiệm kiểm soát.
- Cấp WMS/MES thực hiện giao dịch vật lý.
- Nhu cầu hợp nhất tồn và báo cáo xuyên đơn vị.

Không tạo một plant cho mỗi bin hoặc một company code cho mỗi warehouse chỉ để báo cáo chi tiết. Dùng đúng object theo mục đích, và chỉ thêm cấp mới khi có nhu cầu nghiệp vụ/kiểm soát thực sự.

### 3.3. Sơ đồ phạm vi minh họa

~~~mermaid
flowchart TB
    LE["Legal Entity / Company Code"]
    LE --> PL["Plant / Inventory Organization"]
    PL --> WH["Warehouse"]
    WH --> SL["Storage Location / Subinventory"]
    SL --> Z["Zone"]
    Z --> BIN["Bin / Location"]
    BIN --> STOCK["Item + Lot/Serial + Status + Quantity"]
    STOCK --> VAL["Valuation / Cost Layer"]
~~~

Sơ đồ thể hiện các chiều thường gặp, không phải hierarchy bắt buộc. Trong một số hệ thống, valuation gắn ở plant/company code hoặc cost organization khác; bin do WMS quản lý; lot/serial có thể tồn tại xuyên nhiều vị trí. Phải lập sơ đồ thực tế và kiểm tra giới hạn sản phẩm.

## 4. Quy tắc chọn mặt hàng cần quản lý tồn

Không phải mọi vật tư đều cần cùng một mức độ theo dõi. Bật lot/serial cho tất cả hàng có thể làm tăng thao tác nhập liệu và chi phí lưu trữ; bỏ theo dõi ở mặt hàng cần truy xuất có thể gây rủi ro chất lượng, thu hồi và bảo hành.

### 4.1. Phân loại item

| Nhóm hàng | Theo dõi thường cần đánh giá | Ví dụ |
|---|---|---|
| Nguyên liệu có hạn dùng | Lot, ngày sản xuất/hạn dùng, QC, nhà cung cấp. | Hóa chất, phụ gia thực phẩm. |
| Linh kiện có truy xuất | Lot hoặc serial tùy mức rủi ro và yêu cầu bảo hành. | Linh kiện điện tử. |
| Thiết bị có bảo hành theo từng máy | Serial duy nhất. | Máy bơm, thiết bị y tế, máy tính. |
| Hàng tiêu dùng phổ thông | Item, UOM, location; lot nếu cần truy xuất. | Bao bì tiêu chuẩn. |
| Hàng có giá trị cao | Serial/lot, quyền truy cập, kiểm kê chặt. | Thiết bị, kim loại quý. |
| Hàng sản xuất theo mẻ | Lot/batch, genealogy, ngày sản xuất, hạn dùng. | Thực phẩm, dược, hóa chất. |
| Phụ tùng thay thế | Lot/serial theo criticality và warranty. | Motor, board điều khiển. |
| Hàng không sở hữu | Ownership/consignment và lot/serial theo hợp đồng. | Hàng ký gửi tại kho doanh nghiệp. |

### 4.2. Tiêu chí quyết định lot/serial

- Có yêu cầu truy xuất ngược tới nhà cung cấp, lệnh sản xuất hoặc nguồn nguyên liệu không?
- Có cần thu hồi theo một lô cụ thể không?
- Có hạn dùng, ngày tái kiểm tra hoặc yêu cầu FIFO/FEFO không?
- Có bảo hành, sửa chữa, lịch sử bảo trì hoặc trách nhiệm theo từng đơn vị không?
- Có yêu cầu kiểm soát giả mạo, chống tráo đổi hoặc chứng minh nguồn gốc không?
- Chi phí và khả năng ghi nhận dữ liệu tại điểm nhận/xuất có phù hợp không?

### 4.3. Ma trận mức truy xuất

| Mức | Mô hình | Khi phù hợp |
|---|---|---|
| **0 – Item only** | Theo mã hàng và vị trí. | Hàng phổ thông, rủi ro thấp, không cần truy xuất riêng. |
| **1 – Lot/Batch** | Theo lô sản xuất/nhập, có thể thêm expiry/date. | Cần truy xuất nhóm hàng cùng lô. |
| **2 – Serial** | Theo từng đơn vị duy nhất. | Bảo hành, bảo trì, thiết bị hoặc yêu cầu kiểm soát riêng. |
| **3 – Lot + Serial** | Theo lô và từng đơn vị bên trong lô. | Cần cả truy xuất mẻ và lịch sử từng thiết bị. |

Mức cao hơn không phải lúc nào cũng tốt hơn. Chọn mức đáp ứng yêu cầu và có thể vận hành được ở tất cả điểm nhập, xuất, sản xuất, chuyển kho, trả hàng và kiểm kê.

## 5. Quản lý lot/batch

### 5.1. Lot là gì?

**Lot/Batch** là một nhóm hàng được nhận diện chung theo tiêu chí sản xuất, mua, chất lượng hoặc truy xuất. Lot có thể được tạo bởi nhà sản xuất, nhà cung cấp, doanh nghiệp hoặc hệ thống theo quy tắc đã thống nhất. Lot giúp truy ngược một nhóm hàng về nguồn, điều kiện sản xuất, ngày nhận, kiểm nghiệm và các giao dịch liên quan.

Lot không nhất thiết tương ứng một PO, một lần nhận hoặc một ngày sản xuất. Một PO có thể nhận nhiều lot; một lot có thể được chia thành nhiều lần giao; một lô sản xuất có thể dùng nhiều nguyên liệu lot khác nhau.

### 5.2. Thuộc tính lot

| Thuộc tính | Mục đích |
|---|---|
| Lot ID / Lot Number | Mã nhận diện duy nhất trong phạm vi quy định. |
| Item ID | Mã hàng mà lot thuộc về. |
| Source/Manufacturer Lot | Mã lot của nhà sản xuất/nhà cung cấp. |
| Internal Lot | Mã lot nội bộ nếu doanh nghiệp tạo. |
| Manufacture Date | Ngày sản xuất nếu áp dụng. |
| Expiration/Best-before Date | Hạn sử dụng hoặc hạn chất lượng theo định nghĩa phù hợp. |
| Retest Date | Ngày cần kiểm nghiệm lại nếu có. |
| Receipt Date | Ngày nhận hàng. |
| Supplier/PO/GR Reference | Nguồn cung và chứng từ nhận. |
| Country of Origin | Xuất xứ nếu cần và có bằng chứng. |
| Quality Status | Trạng thái kiểm tra/đạt/không đạt. |
| Certificate/Inspection Reference | Chứng thư, COA hoặc kết quả kiểm nghiệm nếu cần. |
| Quantity/UOM | Số lượng theo đơn vị quản lý. |
| Genealogy Links | Quan hệ với lệnh sản xuất, nguyên liệu đầu vào và thành phẩm. |

Không phải mọi thuộc tính đều bắt buộc cho mọi mặt hàng. Item master nên quy định trường nào required, optional hoặc không áp dụng.

### 5.3. Quy tắc đánh số lot

Có thể:

- Giữ mã lot của nhà sản xuất làm external/source lot.
- Sinh internal lot riêng khi cần duy nhất trong ERP.
- Dùng cả hai và lưu quan hệ mapping.

Không nên tạo mã lot nội bộ bằng cách ghép ngày + tên nhà cung cấp nếu có nguy cơ trùng hoặc thay đổi. Mã cần duy nhất trong phạm vi item/organization theo khả năng sản phẩm; phải thống nhất cách xử lý cùng một mã nguồn xuất hiện ở hai nhà cung cấp hoặc hai mặt hàng khác nhau.

### 5.4. Truy xuất lot

**Trace forward:** từ một lot nguyên liệu, xác định các lệnh sản xuất, lot bán thành phẩm/thành phẩm, đơn hàng, khách hàng và điểm giao đã nhận hàng.

**Trace backward:** từ một sản phẩm/đơn hàng/serial, xác định lot thành phần, nhà cung cấp, PO, GR, chứng từ chất lượng và ngày nhận.

~~~mermaid
flowchart LR
    SUP["Supplier / PO"] --> LOT["Lot nguyên liệu L-01"]
    LOT --> PROD["Production Order"]
    PROD --> FG["Lot thành phẩm F-01"]
    FG --> SO["Sales Order / Delivery"]
    SO --> CUST["Customer"]
    FG --> RET["Return / Complaint"]
~~~

Sơ đồ genealogy là ví dụ. Một lệnh sản xuất có thể tiêu thụ nhiều lot nguyên liệu và tạo nhiều lot thành phẩm; mô hình thực tế là đồ thị quan hệ, không chỉ một đường thẳng.

## 6. Quản lý serial

### 6.1. Serial là gì?

**Serial number** nhận diện một đơn vị vật lý riêng biệt. Hai sản phẩm cùng mã hàng và cùng lot vẫn có serial khác nhau. Serial thường được dùng để quản lý bảo hành, sửa chữa, bảo trì, lịch sử thiết bị, thu hồi theo từng máy hoặc chứng minh nguồn gốc.

### 6.2. Thuộc tính serial

- Serial ID/number và item ID.
- Lot/batch cha nếu mặt hàng đồng thời quản lý lot.
- Ngày sản xuất, ngày nhận, ngày xuất và trạng thái vòng đời.
- Nhà sản xuất/nhà cung cấp, PO, GR và chứng từ liên quan.
- Vị trí hiện tại, chủ sở hữu và khách hàng nếu đã giao.
- Bảo hành từ/đến, hợp đồng dịch vụ và lịch bảo trì.
- Lịch sử chuyển kho, lắp đặt, sửa chữa, thay thế, trả hàng và thu hồi.
- Trạng thái: in stock, reserved, issued, installed, under repair, returned, scrapped… theo mô hình.

### 6.3. Quy tắc serial

1. Xác định serial do nhà sản xuất cấp hay doanh nghiệp tự sinh.
2. Xác định tính duy nhất: toàn cầu, theo manufacturer, theo item hay trong phạm vi ERP.
3. Lưu cả external serial và internal serial nếu có mapping.
4. Chặn serial trùng trong phạm vi duy nhất đã quy định.
5. Xác nhận serial khi nhận, xuất, lắp đặt, chuyển kho, trả và kiểm kê.
6. Không tái sử dụng serial đã retire hoặc scrapped.
7. Giữ lịch sử và quan hệ với chứng từ; không ghi đè vị trí/chủ sở hữu cũ.

Một serial có thể thay đổi location và owner theo thời gian nhưng danh tính serial phải giữ nguyên. Trạng thái hiện tại không thay thế lịch sử vòng đời.

## 7. Hạn dùng, FIFO, FEFO và quy tắc cấp phát

### 7.1. FIFO và FEFO khác nhau

- **FIFO (First In, First Out):** ưu tiên xuất hàng nhập trước, thường dựa trên ngày nhận hoặc thứ tự nhập.
- **FEFO (First Expired, First Out):** ưu tiên hàng có hạn dùng sớm nhất.
- **LIFO (Last In, First Out):** xuất hàng nhập sau trước; không phù hợp nhiều hàng có hạn dùng và có thể không được phép cho mục đích kế toán theo chuẩn áp dụng. Không nhầm quy tắc luân chuyển vật lý với phương pháp định giá LIFO.

FIFO/FEFO là **quy tắc chọn hàng vật lý**, không tự quyết định phương pháp định giá kế toán. Một doanh nghiệp có thể cấp phát FEFO nhưng định giá tồn theo bình quân hoặc FIFO cost flow nếu chính sách cho phép.

### 7.2. Quy tắc hạn dùng

- Xác định trường expiry date là hạn sử dụng, best-before hay ngày kiểm nghiệm lại.
- Quy định nguồn ngày: nhà sản xuất, chứng từ, kết quả QC hay phép tính từ manufacture date và shelf life.
- Kiểm tra logic ngày: expiry không trước manufacture date; ngày retest phù hợp rule mặt hàng.
- Xác định minimum remaining shelf life khi nhận, bán hoặc xuất cho khách.
- Xử lý hàng quá hạn, sắp hết hạn, không có hạn dùng và sai nhãn.
- Cấu hình cảnh báo, block, reservation và picking theo chính sách.
- Có cơ chế miễn trừ/override được phê duyệt và ghi lý do nếu doanh nghiệp cho phép.

### 7.3. Ví dụ FEFO

Kho có ba lot của cùng mặt hàng:

| Lot | Ngày nhận | Hạn dùng | Số lượng khả dụng |
|---|---|---|---:|
| L-A | 05/03 | 30/09 | 40 |
| L-B | 12/03 | 15/08 | 25 |
| L-C | 20/03 | 10/10 | 60 |

Nếu khách yêu cầu 50 chiếc và tất cả lot đủ điều kiện, FEFO sẽ chọn 25 chiếc từ L-B trước, sau đó 25 chiếc từ L-A. FIFO theo ngày nhận sẽ chọn 40 chiếc L-A trước rồi 10 chiếc L-B. Hệ thống cần xác định quy tắc ưu tiên, hạn dùng tối thiểu của khách hàng và cách xử lý khi lot sớm nhất không đủ điều kiện chất lượng.

## 8. Inventory status và quality status

### 8.1. Không trộn trạng thái kho với trạng thái chất lượng

Một mặt hàng có thể có:

- **Inventory status:** quyết định có được allocate, pick, issue, transfer hoặc sell không.
- **Quality disposition:** kết quả kiểm nghiệm như pending, accepted, rejected, conditional use.
- **Physical condition:** nguyên vẹn, hư hỏng, thiếu, nghi ngờ giả mạo.
- **Ownership status:** công ty sở hữu, nhà cung cấp ký gửi, khách hàng gửi giữ.
- **Lifecycle status:** đang lưu kho, đã lắp đặt, đang sửa, đã trả hoặc thanh lý.

ERP có thể gộp hoặc tách các trạng thái này. Cần xác định một nguồn trạng thái có thẩm quyền và rule mapping rõ, tránh một lot vừa được QC đánh dấu rejected nhưng WMS vẫn cấp phát.

### 8.2. Ma trận trạng thái mẫu

| Trạng thái | Có tính vào on-hand? | Có thể cấp phát? | Hành động tiếp theo |
|---|---|---|---|
| Available/Unrestricted | Theo mô hình | Có nếu không bị reservation/credit hold khác | Pick/issue/transfer. |
| Quality Inspection | Thường có | Không hoặc chỉ dùng theo rule đặc biệt | Kiểm nghiệm và disposition. |
| Blocked | Theo mô hình | Không | Điều tra, release hoặc scrap. |
| Quarantine | Theo mô hình | Không | Cách ly, đánh giá chất lượng/nguồn gốc. |
| Damaged | Có thể theo dõi riêng | Không | Rework, claim, return hoặc scrap. |
| Reserved | Có | Chỉ cho demand đã giữ | Release hoặc fulfill reservation. |
| In Transit | Theo dõi riêng | Không tại điểm nhận cho tới khi xác nhận | Nhận tại điểm đến hoặc xử lý chênh lệch. |
| Consignment | Có thể hiển thị nhưng tách ownership | Theo hợp đồng/quyền sử dụng | Theo dõi tiêu thụ và nghĩa vụ thanh toán. |

Không áp dụng công thức on-hand/available giống nhau cho mọi ERP. Cần kiểm tra cách sản phẩm tính trạng thái và tác động tới báo cáo, MRP, ATP, picking, costing.

### 8.3. Quy trình QC

~~~mermaid
flowchart TD
    A["Nhận hàng"] --> B["Ghi nhận GR / lot / serial"]
    B --> C["Đưa vào Quality Inspection"]
    C --> D{"Kết quả kiểm tra"}
    D -->|Đạt| E["Release sang Available"]
    D -->|Không đạt| F["Blocked / Quarantine"]
    D -->|Có điều kiện| G["Conditional use theo phê duyệt"]
    F --> H["Return / Rework / Scrap / Claim"]
    G --> I["Theo dõi điều kiện và owner"]
~~~

Quy trình phải ghi người lấy mẫu, tiêu chí, kết quả, người phê duyệt, lượng đạt/không đạt, chứng từ và thời điểm thay đổi trạng thái. Không release toàn bộ lot nếu chỉ một phần được kiểm tra mà rule chất lượng không cho phép.

## 9. Ownership: hàng của doanh nghiệp, ký gửi và hàng bên thứ ba

Vị trí hàng không nhất thiết xác định quyền sở hữu. Cần phân biệt:

- **Owned stock:** hàng thuộc quyền sở hữu doanh nghiệp theo chính sách/hợp đồng.
- **Supplier consignment:** hàng nhà cung cấp đặt tại kho doanh nghiệp, quyền sở hữu có thể chỉ chuyển khi tiêu thụ hoặc theo điều kiện hợp đồng.
- **Customer-owned stock:** hàng khách gửi doanh nghiệp giữ hoặc gia công.
- **Subcontractor stock:** vật tư của doanh nghiệp đang ở nhà thầu phụ hoặc ngược lại.
- **In-transit stock:** hàng đang vận chuyển giữa địa điểm/pháp nhân.
- **Third-party warehouse stock:** hàng ở kho thuê ngoài, cần đối soát với đơn vị vận hành.

### 9.1. Câu hỏi phải xác định

1. Ai sở hữu hàng ở từng trạng thái và tại từng thời điểm?
2. Khi nào quyền sở hữu chuyển theo hợp đồng/điều kiện giao hàng?
3. Hàng có được đưa vào valuation, MRP, ATP và báo cáo tài chính không?
4. Khi tiêu thụ hàng ký gửi, sự kiện nào tạo nghĩa vụ mua hoặc công nợ?
5. Hàng của khách tại nhà máy có bị tính vào tồn sở hữu doanh nghiệp không?
6. Cách đối soát số lượng với bên thứ ba và xử lý hao hụt ra sao?

### 9.2. Ví dụ hàng ký gửi

Nhà cung cấp gửi 100 chiếc vào kho doanh nghiệp. Kho xác nhận 100 chiếc có mặt nhưng hợp đồng quy định quyền sở hữu vẫn thuộc nhà cung cấp cho tới khi doanh nghiệp lấy dùng. Khi đó:

- WMS có thể cần quản lý vị trí và số lượng vật lý.
- ERP phải phân biệt consignment stock với owned stock.
- MRP/ATP chỉ được sử dụng lượng hàng theo chính sách đã phê duyệt.
- Khi tiêu thụ 20 chiếc, hệ thống ghi nhận sự kiện tiêu thụ và nghĩa vụ mua/công nợ theo hợp đồng.
- 80 chiếc còn lại vẫn phải được đối soát với nhà cung cấp.

Không ghi nhận 100 chiếc là tồn sở hữu doanh nghiệp chỉ vì chúng nằm trong kho của doanh nghiệp.

## 10. Phương pháp định giá tồn kho

### 10.1. Phân biệt physical flow và cost flow

**Physical flow** là cách hàng được lựa chọn, di chuyển và xuất thực tế (FIFO, FEFO, picking strategy). **Cost flow/valuation method** là cách xác định giá trị hàng tồn và giá vốn theo chính sách kế toán được áp dụng. Hai khái niệm có thể khác nhau.

Ví dụ kho xuất FEFO lot hết hạn sớm trước; hệ thống kế toán có thể tính giá vốn theo bình quân gia quyền hoặc FIFO cost flow. Cần bảo đảm ERP và WMS thống nhất quantity/lot/serial, còn Finance xác nhận cách định giá và bút toán.

### 10.2. Các phương pháp thường gặp

| Phương pháp | Cách hiểu | Điểm cần chú ý |
|---|---|---|
| **FIFO costing** | Giá trị xuất được lấy từ lớp chi phí cũ nhất còn lại theo thứ tự nhập/nhận được quy định. | Cần cost layer và xử lý điều chỉnh/nhập muộn. |
| **Weighted Average / Moving Average** | Giá trị đơn vị dựa trên bình quân có trọng số; moving average cập nhật khi có giao dịch theo cách hệ thống định nghĩa. | Cần kiểm tra thời điểm tính lại, âm kho và giao dịch backdated. |
| **Standard Cost** | Dùng giá chuẩn được thiết lập cho kỳ; chênh lệch thực tế so với chuẩn được ghi nhận theo rule. | Cần quy trình duyệt standard, variance và revaluation. |
| **Specific Identification** | Gán chi phí cụ thể cho đơn vị/serial/lô xác định khi phù hợp. | Cần truy vết chi phí và tính hợp lý theo chính sách. |
| **Retail/other methods** | Một số ngành dùng phương pháp đặc thù được chuẩn mực cho phép. | Chỉ áp dụng sau xác nhận chuyên môn và khả năng sản phẩm. |

Không mặc định LIFO được phép hoặc phù hợp; phương pháp được dùng phải tuân thủ chuẩn mực/chế độ kế toán áp dụng và chính sách đã phê duyệt. Tên phương pháp trong ERP có thể có cách tính và phạm vi khác nhau; phải kiểm chứng bằng kịch bản.

### 10.3. Phân biệt giá mua và giá trị tồn

Giá trên PO/hóa đơn có thể khác giá trị cuối cùng của hàng do:

- Chiết khấu, rebate hoặc điều chỉnh giá.
- Vận chuyển, bảo hiểm, bốc dỡ và landed cost.
- Thuế không được khấu trừ hoặc khoản phí được vốn hóa theo chính sách.
- Chênh lệch tỷ giá và thời điểm ghi nhận.
- Variance giữa standard cost và actual cost.
- Hao hụt, phế phẩm, giảm giá trị hoặc hàng lỗi.

Không tự động vốn hóa mọi chi phí liên quan mua hàng. Finance/Costing Owner xác nhận khoản nào được tính vào giá trị hàng, khoản nào là chi phí kỳ, và cách phân bổ.

## 11. Cấp định giá và phạm vi valuation

### 11.1. Valuation level

ERP có thể cho phép định giá ở các cấp khác nhau, ví dụ:

- **Company code/legal entity:** giá trị tồn được quản lý ở cấp pháp nhân.
- **Plant/inventory organization:** mỗi đơn vị vận hành có giá trị/chi phí riêng.
- **Warehouse/location:** chỉ khi sản phẩm và chính sách hỗ trợ; không phải mọi kho đều là cấp định giá.
- **Cost organization/book:** một số hệ thống tách tổ chức costing và sổ kế toán.

Không có một cấp đúng cho mọi doanh nghiệp. Cấp định giá cần phản ánh cách doanh nghiệp chịu trách nhiệm về giá vốn, báo cáo, luân chuyển hàng và chính sách kế toán; đồng thời phải phù hợp khả năng ERP.

### 11.2. Câu hỏi chọn cấp định giá

1. Có cần giá trị tồn riêng theo pháp nhân không?
2. Cùng một item ở hai plant có giá mua, chi phí sản xuất hoặc cấu trúc cost khác nhau không?
3. Điều chuyển nội bộ giữa plant có cần giữ cost hay ghi nhận transfer price/variance?
4. Có cần ledger/book khác nhau cho mục đích báo cáo?
5. Cấp nào chịu trách nhiệm standard cost và variance?
6. Cấp nào có thể xem, thay đổi hoặc duyệt cost?
7. Có ảnh hưởng đến giao dịch liên công ty, hàng đang vận chuyển và consolidation không?

### 11.3. Ví dụ plant có cost khác nhau

Một doanh nghiệp sản xuất cùng mã HH-A tại PL01 và PL02. PL01 có chi phí nhân công/overhead cao hơn PL02 do công nghệ và năng suất khác. Nếu giá trị tồn và giá vốn cần phản ánh chi phí theo plant, cần đánh giá valuation/costing level ở cấp cho phép tách biệt. Nếu ERP chỉ hỗ trợ valuation ở cấp company code trong cấu hình được chọn, có thể cần cost center/profit center, cost book hoặc thiết kế bổ sung; không giả định dimension báo cáo tự tạo ra cost layer độc lập.

## 12. Luồng chi phí từ nhập hàng đến xuất kho

### 12.1. Mua hàng và nhận hàng

Một luồng mua hàng điển hình:

1. PO xác định item, số lượng, giá, pháp nhân, plant và điều kiện giao.
2. GR ghi nhận hàng thực nhận, kho, lot/serial, UOM và ngày sự kiện.
3. Hàng có thể vào quality inspection trước khi được release.
4. Giá trị nhận hàng và tài khoản trung gian (ví dụ GR/IR) được ghi nhận theo thiết kế kế toán.
5. Invoice matching đối chiếu PO–GR–invoice và xử lý chênh lệch.
6. Invoice posting tạo AP và điều chỉnh tài khoản liên quan theo chính sách.

GR không nhất thiết ghi nhận AP; hóa đơn không tự chứng minh hàng đã nhận. Cách bút toán và thời điểm ghi nhận phải được Finance xác nhận.

### 12.2. Xuất kho và giá vốn

Khi hàng được xuất cho sản xuất hoặc khách hàng, ERP có thể:

- Giảm quantity ở đúng tổ chức/vị trí.
- Ghi nhận consumption, WIP, COGS hoặc tài khoản khác theo movement type và quy tắc.
- Chọn lot/serial và cost layer theo chính sách.
- Giữ liên kết tới sales order, production order, delivery hoặc maintenance order.
- Cập nhật trạng thái serial/lot và lịch sử truy xuất.

Không phải mọi movement đều tạo COGS. Xuất cho sản xuất có thể vào WIP/consumption; điều chuyển nội bộ có thể chỉ đổi vị trí; scrap có thể tạo loss/expense theo rule.

### 12.3. Sơ đồ luồng khái niệm

~~~mermaid
flowchart TD
    PO["Purchase Order"] --> GR["Goods Receipt"]
    GR --> QC["Quality Inspection"]
    QC -->|Release| STOCK["Available Inventory"]
    QC -->|Reject| HOLD["Blocked / Return / Scrap"]
    GR --> GRIR["GR/IR or receipt accounting"]
    INV["Supplier Invoice"] --> MATCH["PO-GR-Invoice Matching"]
    GRIR --> MATCH
    MATCH --> AP["Accounts Payable"]
    STOCK --> ISSUE["Issue / Delivery / Consumption"]
    ISSUE --> COST["COGS / WIP / Consumption / Other"]
    COST --> GL["General Ledger / Costing"]
~~~

Sơ đồ minh họa; tài khoản, thời điểm posting và nhánh xử lý khác nhau theo sản phẩm, loại hàng và chính sách kế toán.

## 13. Các giao dịch tồn kho và quy tắc kiểm soát

### 13.1. Nhóm movement phổ biến

| Giao dịch | Tác động số lượng | Tác động giá trị cần đánh giá |
|---|---|---|
| Goods Receipt | Tăng tại kho nhận. | Tạo receipt value/GRIR hoặc bút toán liên quan. |
| Goods Issue | Giảm tại kho xuất. | COGS, consumption, WIP hoặc tài khoản phù hợp. |
| Transfer within warehouse | Chuyển bin/vị trí. | Thường không đổi tổng giá trị; kiểm tra hệ thống. |
| Transfer between warehouses/plants | Giảm điểm gửi, tăng điểm nhận/in transit. | Có thể giữ cost hoặc có transfer valuation. |
| Return to vendor | Giảm lượng trả. | Điều chỉnh receipt/AP/variance theo trạng thái hóa đơn. |
| Customer return | Tăng lượng nhận trả hoặc vào inspection. | Có thể cần đánh giá giá trị/condition và credit. |
| Scrap/write-off | Giảm lượng. | Ghi nhận tổn thất hoặc điều chỉnh theo phê duyệt. |
| Inventory adjustment | Tăng/giảm do kiểm kê hoặc sửa sai. | Chênh lệch vào tài khoản theo quy tắc. |
| Reclassification | Chuyển trạng thái/nhóm tồn. | Có thể đổi valuation/classification nếu chính sách yêu cầu. |

### 13.2. Điều chuyển nội bộ và hàng đang vận chuyển

Điều chuyển có thể gồm hai bước:

- Xuất khỏi kho nguồn và ghi nhận in-transit.
- Nhận tại kho đích, xác nhận số lượng thực nhận và xử lý thiếu/thừa/hư hỏng.

Nếu chỉ có một bước cập nhật vị trí, doanh nghiệp có thể mất khả năng theo dõi hàng đang vận chuyển và chênh lệch giao nhận. Với điều chuyển giữa pháp nhân, phải xác định có phải giao dịch liên công ty hay không; không xử lý như chuyển nội bộ thuần túy nếu quyền sở hữu và nghĩa vụ kế toán thay đổi.

### 13.3. Negative inventory

Tồn âm có thể xảy ra khi xuất được ghi nhận trước nhập hoặc đồng bộ WMS/ERP không đúng thứ tự. Cho phép hay cấm tồn âm là quyết định kiểm soát và costing:

- Nếu cấm: hệ thống chặn xuất, giữ giao dịch và yêu cầu xử lý dữ liệu nguồn.
- Nếu cho phép có điều kiện: giới hạn mặt hàng/phạm vi, role, thời gian, mức âm và cách tính lại cost.
- Với FIFO/moving average, giao dịch nhập muộn có thể làm thay đổi cost layer hoặc tạo variance; phải kiểm thử.

Không bật negative inventory để “làm cho giao dịch chạy qua” mà không có đánh giá tài chính và đối soát.

## 14. Kiểm kê và điều chỉnh tồn

### 14.1. Các phương pháp kiểm kê

- **Periodic physical inventory:** kiểm kê toàn bộ hoặc phạm vi lớn theo kỳ.
- **Cycle counting:** kiểm đếm luân phiên theo item/class/risk hoặc khu vực.
- **Blind count:** người đếm không thấy số hệ thống trước khi nhập kết quả, giảm thiên lệch.
- **Recount/independent count:** đếm lại khi chênh lệch vượt ngưỡng.
- **Wall-to-wall/count freeze:** tạm dừng hoặc kiểm soát giao dịch trong khu vực để xác định số lượng tại một thời điểm.

### 14.2. Quy trình kiểm kê

~~~mermaid
flowchart TD
    A["Lập kế hoạch và phạm vi kiểm kê"] --> B["Chốt snapshot / kiểm soát movement"]
    B --> C["Đếm theo item-location-lot-serial"]
    C --> D["So sánh với book quantity"]
    D --> E{"Chênh lệch trong tolerance?"}
    E -->|Có| F["Xác nhận và ghi kết quả"]
    E -->|Không| G["Recount / điều tra nguyên nhân"]
    G --> H["Phê duyệt điều chỉnh"]
    H --> F
    F --> I["Post adjustment và đối soát valuation"]
    I --> J["Đóng đợt kiểm kê, lưu audit"]
~~~

### 14.3. Nguyên tắc điều chỉnh

- Tách người đếm, người điều tra và người duyệt điều chỉnh theo SoD.
- Kiểm tra movement đang mở, hàng đang picking, hàng in-transit và giao dịch tích hợp trễ.
- Với lot/serial, xác minh từng mã; không chỉ điều chỉnh tổng lượng nếu yêu cầu truy xuất cần chi tiết.
- Ghi reason code, người thực hiện, chứng cứ, ngày đếm và ngày posting.
- Điều chỉnh giá trị theo costing rule, không chỉ thay quantity.
- Sau posting, đối chiếu inventory subledger với GL/costing.

Không dùng điều chỉnh tồn để che lỗi master data, UOM, mapping hoặc interface. Phải phân loại nguyên nhân và sửa ở nguồn để lỗi không lặp lại.

## 15. Phân quyền và SoD trong quản lý tồn

Các quyền cần tách theo **hành động, item, plant, warehouse, status và giá trị**:

| Hành động | Vai trò phù hợp | Kiểm soát |
|---|---|---|
| Tạo/sửa item inventory attributes | Item Master Steward | Approval cho lot/serial/costing changes. |
| Nhận hàng | Warehouse Receiver | PO/reference, quantity, lot/serial và evidence. |
| Release quality hold | QC Inspector/Quality Approver | Không để người nhận tự duyệt chất lượng khi SoD yêu cầu tách. |
| Transfer stock | Warehouse Operator | Nguồn/đích hợp lệ, movement reason và xác nhận nhận. |
| Adjust quantity | Inventory Controller | Tolerance, reason, independent approval. |
| Change standard cost | Cost Accountant/Costing Owner | Maker-checker, effective date, simulation và approval. |
| Revalue inventory | Finance/Costing Approver | Bằng chứng, period, impact analysis và audit. |
| Scrap/write-off | Warehouse + Finance approver | Hạn mức, lý do, bằng chứng hư hỏng và posting. |
| View cost | Finance roles | Giới hạn dữ liệu cost nhạy cảm. |

### 15.1. Các kiểm soát SoD quan trọng

- Người tạo item không tự duyệt thuộc tính định giá trọng yếu.
- Người nhận hàng không tự release QC nếu quy trình yêu cầu kiểm tra độc lập.
- Người đề nghị điều chỉnh không tự duyệt điều chỉnh vượt hạn mức.
- Người thực hiện scrap không tự phê duyệt tổn thất.
- Người thay standard cost không tự post/revalue nếu chính sách yêu cầu tách.
- Người dùng kho không được truy cập cost/margin ngoài phạm vi công việc.

Phân quyền phải kiểm thử cả quyền trực tiếp, quyền thừa kế qua group, service account và quyền khẩn cấp. Rà soát lại khi chuyển kho, plant, pháp nhân hoặc vai trò.

## 16. Tích hợp ERP với WMS, MES, QC và hệ thống khác

### 16.1. Phân chia system of record

Một mô hình phổ biến:

| Dữ liệu | Nguồn chủ có thể là | ERP/WMS/MES nhận gì? |
|---|---|---|
| Item master, valuation class, accounting data | ERP/MDM | WMS/MES nhận mã và thuộc tính cần cho vận hành. |
| Warehouse/bin và task | WMS | ERP nhận transaction summary hoặc movement/event. |
| Production order, BOM/routing | ERP/MES theo phạm vi | MES nhận lệnh và trả xác nhận tiêu thụ/sản xuất. |
| Lot/serial genealogy | ERP, MES hoặc hệ thống truy xuất được chỉ định | Đồng bộ ID và quan hệ nguồn-thành phẩm. |
| QC inspection/result | QMS/ERP tùy thiết kế | Trạng thái release/reject và bằng chứng kiểm tra. |
| Inventory valuation/cost | ERP/costing engine | WMS nhận thông tin cần thiết nhưng không tự quyết định GL. |

Không để cả ERP và WMS cùng sửa on-hand mà không có quy tắc phân định transaction owner. Nếu WMS điều hành số lượng vật lý và ERP ghi sổ tồn, phải xác định event nào làm tăng/giảm ở mỗi bên, cách xử lý message trễ và đối soát.

### 16.2. Sự kiện và khóa chống trùng

Message nhận/xuất nên có:

- Event ID duy nhất và source system.
- Item, quantity, UOM, lot/serial, source/destination location.
- Legal entity/plant/warehouse và business document reference.
- Event time, source recorded time, received time và correlation ID.
- Schema version, trạng thái và reason code.

Retry cùng event ID không được tạo movement thứ hai. Cùng ID nhưng payload khác phải thành conflict. Nếu ERP đã post nhưng phản hồi bị mất, consumer cần truy vấn theo event/business reference trước khi replay.

### 16.3. Đối soát WMS–ERP

- Tổng số event unique theo item/warehouse/lot/serial.
- Số lượng inbound, outbound, transfer và adjustment theo thời gian.
- Tồn cuối kỳ theo trạng thái và location.
- Danh sách message lỗi, duplicate, retry, DLQ và chưa post.
- Giao dịch in-transit và giao dịch đã xuất nhưng chưa nhận.
- Chênh lệch quantity/value, owner, tuổi tồn và thời hạn xử lý.

Không chỉ so tổng số lượng toàn kho. Cần drill down đến **item + location + lot/serial + status + ownership** để phát hiện một nhóm hàng bị gán nhầm dù tổng số vẫn bằng nhau.

## 17. Định giá trong các tình huống đặc biệt

### 17.1. Landed cost

Landed cost có thể gồm vận tải, bảo hiểm, thuế nhập khẩu, bốc dỡ hoặc khoản chi phí khác đủ điều kiện vốn hóa theo chính sách. Cần xác định:

- Khoản nào được tính vào giá trị hàng và khoản nào là chi phí kỳ.
- Phân bổ theo số lượng, trọng lượng, giá trị, thể tích hoặc driver phù hợp.
- Phân bổ cho PO, shipment, receipt, item, lot hay cost layer ở cấp nào.
- Xử lý hóa đơn vận tải đến sau khi hàng đã nhập hoặc đã bán một phần.
- Cách điều chỉnh giá trị tồn còn lại và giá vốn đã ghi nhận.

Không phân bổ đều một khoản phí cho mọi dòng nếu driver không phản ánh bản chất chi phí.

### 17.2. Standard cost và variance

Nếu dùng standard cost:

- Xác định ai xây dựng, duyệt và hiệu lực giá chuẩn.
- Phân biệt material, labor, overhead, subcontracting và variance.
- Kiểm soát thời điểm cập nhật chuẩn để không làm thay đổi hồi tố giao dịch ngoài ý muốn.
- Xác định variance vào tài khoản nào và xử lý WIP/thành phẩm ra sao.
- Chạy simulation và so sánh trước khi kích hoạt.

### 17.3. Revaluation và impairment

Hàng tồn có thể cần đánh giá giảm giá trị, hư hỏng, lỗi thời hoặc không còn khả năng tiêu thụ theo chuẩn/chính sách áp dụng. Cần quy trình xác định bằng chứng, phương pháp, người duyệt, ngày ghi nhận và cách hoàn nhập nếu điều kiện thay đổi. Không coi việc giảm số lượng và giảm giá trị là cùng một loại điều chỉnh.

### 17.4. Ngoại tệ và đơn vị đo

Giá mua bằng ngoại tệ có thể được chuyển đổi theo tỷ giá và ngày được chính sách xác định. UOM conversion cũng có thể ảnh hưởng giá trị đơn vị. Cần kiểm:

- Transaction currency, functional currency và reporting currency.
- Exchange rate type/date và xử lý chênh lệch.
- Base UOM, purchase UOM, sales UOM, conversion factor và hiệu lực.
- Decimal precision, rounding và cách phân bổ chênh lệch.

Ví dụ 1 thùng = 12 chai chỉ đúng nếu conversion có hiệu lực cho item/packaging đó. Không dùng một hệ số chung cho mọi nhà cung cấp hoặc phiên bản đóng gói.

## 18. Migration item, lot, serial và số dư tồn

### 18.1. Dữ liệu cần chuẩn bị

- Item master, inventory attributes, UOM, lot/serial control và costing method.
- Organizational assignment: legal entity, plant, warehouse, storage location, bin.
- On-hand quantity theo item/location/status/ownership.
- Lot/serial, manufacture/expiry/retest date và genealogy còn cần thiết.
- Cost layer, standard cost, average cost, valuation class và currency.
- Reservation, open picking, in-transit, consignment và third-party stock.
- Quality inspection, blocked stock, damaged stock và open claim.
- Mapping item, location, lot, serial và business document nguồn-đích.

### 18.2. Quy trình migration

1. **Profile:** tìm mã trùng, UOM sai, lot/serial thiếu, expiry không hợp lệ và số dư âm.
2. **Cleanse:** xác minh item, location, ownership, status, lot/serial và cost.
3. **Map:** chuyển mã cũ sang mã ERP/WMS mới, giữ external ID và quan hệ.
4. **Reconcile source baseline:** chốt snapshot theo ngày/giờ, timezone và người ký.
5. **Load master:** item, organization, UOM, location, status và costing setup.
6. **Load balances/details:** số lượng, lot/serial, ownership, reservation và cost layer theo trình tự.
7. **Validate:** kiểm số lượng, uniqueness, trạng thái, cost, ngày và assignment.
8. **Reconcile:** so nguồn–đích theo từng chiều, đối chiếu inventory subledger với GL.
9. **Cutover:** freeze giao dịch, xử lý movement đang chạy, xác định system of record và mở giao dịch mới.
10. **Post-load monitoring:** theo dõi chênh lệch, giao dịch trễ và sửa lỗi có kiểm soát.

### 18.3. Không chỉ nạp số dư tổng

Nếu mặt hàng quản lý lot/serial, nạp tổng số lượng mà thiếu chi tiết sẽ phá khả năng truy xuất. Nếu dùng FIFO costing, chỉ nạp một giá trị tổng mà không có cost layer có thể làm sai giá vốn các lần xuất sau. Nếu có consignment, gộp hàng sở hữu và hàng ký gửi sẽ làm sai tồn và công nợ.

### 18.4. Số kiểm soát

| Đối tượng | Số kiểm soát |
|---|---|
| Quantity | Tổng lượng theo item, plant, warehouse, location, status, ownership. |
| Lot | Số lot, lượng từng lot, ngày sản xuất/hạn dùng và trạng thái. |
| Serial | Số serial duy nhất, trạng thái và vị trí từng serial. |
| Valuation | Tổng giá trị theo valuation area, currency, cost method và account. |
| Reservations | Tổng lượng giữ chỗ và tham chiếu demand. |
| In transit | Tổng lượng/giá trị đã gửi chưa nhận. |
| Reconciliation | Chênh lệch nguồn–đích, subledger–GL và owner xử lý. |

## 19. SIT/UAT và kịch bản kiểm thử cấu hình tồn kho

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **INV-01** | Nhận hàng lot-controlled từ PO. | Tạo lot, lưu nguồn, quantity, date và trạng thái đúng. |
| **INV-02** | Nhận hàng serial-controlled có serial trùng. | Chặn serial trùng theo phạm vi duy nhất hoặc đưa vào exception. |
| **INV-03** | Lot có expiry trước manufacture date. | Validation từ chối hoặc yêu cầu xử lý có kiểm soát. |
| **INV-04** | FEFO cấp hàng cho đơn có minimum remaining shelf life. | Chọn lot đủ điều kiện theo expiry và rule. |
| **INV-05** | Lot QC rejected được yêu cầu pick. | Hệ thống chặn cấp phát theo inventory status. |
| **INV-06** | Hàng ký gửi được nhận và tiêu thụ một phần. | Ownership và nghĩa vụ mua/công nợ được xử lý đúng thời điểm. |
| **INV-07** | Điều chuyển giữa hai warehouse có in-transit. | Giảm điểm gửi, theo dõi đang chuyển, nhận đúng lượng tại đích. |
| **INV-08** | Điều chuyển giữa hai pháp nhân. | Kích hoạt luồng liên công ty theo thiết kế, không coi là chuyển nội bộ. |
| **INV-09** | Xuất kho vượt on-hand hoặc available. | Chặn hoặc xử lý theo policy negative inventory đã duyệt. |
| **INV-10** | WMS gửi lại event ID sau timeout. | Không tạo movement trùng; trả kết quả đã xử lý/hiện tại. |
| **INV-11** | Inventory adjustment vượt tolerance. | Yêu cầu recount/approval độc lập và lưu reason. |
| **INV-12** | FIFO/average/standard cost xuất hàng qua nhiều receipt. | Cost layer/average/variance đúng theo test oracle Finance duyệt. |
| **INV-13** | Hóa đơn landed cost đến sau khi một phần hàng đã bán. | Phân bổ/điều chỉnh tồn còn lại và giá vốn theo chính sách. |
| **INV-14** | Đóng location có stock/reservation/open task. | Chặn đóng hoặc yêu cầu chuyển/giải quyết số dư và tác vụ. |
| **INV-15** | Migration lot/serial/cost layer và đối soát. | Số lượng, danh tính, trạng thái, giá trị và truy xuất khớp tiêu chí. |

### 19.1. Phân biệt SIT và UAT

- **SIT** kiểm tra giao diện, mapping, event, quyền kỹ thuật, retry, trạng thái và đối soát giữa ERP/WMS/MES/QMS.
- **UAT** xác nhận người dùng có thể nhận, lưu, cấp phát, kiểm kê, truy xuất và xử lý ngoại lệ theo quy trình đã duyệt.
- **Finance/Costing sign-off** xác nhận phương pháp định giá, cost layer, bút toán và báo cáo.
- **Quality sign-off** xác nhận lot/serial, expiry, inspection, disposition và traceability.

Một test “nhập 10, xuất 5” đạt không đủ để nghiệm thu khi mặt hàng cần lot, serial, hạn dùng hoặc costing phức tạp.

## 20. Ví dụ tính tồn và giá trị theo FIFO costing

### 20.1. Dữ kiện giả định

Doanh nghiệp có mặt hàng **RM-A**, UOM chiếc, valuation theo phạm vi plant **PL01** (giả định ERP hỗ trợ và Finance đã phê duyệt). Mặt hàng được quản lý theo lot, không quản lý serial. Phương pháp định giá dùng FIFO cost flow. Không có thuế, landed cost, chiết khấu hoặc chênh lệch tỷ giá trong ví dụ.

| Giao dịch | Ngày | Lot | Số lượng | Giá đơn vị |
|---|---|---|---:|---:|
| Nhập GR-01 | 02/04/2028 | L-A | 100 | 10.000 VND |
| Nhập GR-02 | 05/04/2028 | L-B | 80 | 12.000 VND |
| Xuất GI-01 | 08/04/2028 | Theo rule cấp phát | 130 | — |
| Nhập GR-03 | 10/04/2028 | L-C | 50 | 11.000 VND |
| Xuất GI-02 | 12/04/2028 | Theo rule cấp phát | 40 | — |

Giả định thứ tự FIFO cost layer theo ngày nhận và không có backdated transaction.

### 20.2. Tính GI-01

FIFO lấy 100 chiếc từ L-A trước, sau đó 30 chiếc từ L-B:

- 100 × 10.000 = **1.000.000 VND**
- 30 × 12.000 = **360.000 VND**
- **Giá vốn GI-01 = 1.360.000 VND**

Sau GI-01, còn 50 chiếc L-B với giá 12.000 VND/chiếc.

### 20.3. Sau GR-03

Nhập thêm 50 chiếc L-C với giá 11.000 VND/chiếc. Các cost layer còn lại:

| Lot | Số lượng còn | Giá đơn vị | Giá trị |
|---|---:|---:|---:|
| L-B | 50 | 12.000 | 600.000 |
| L-C | 50 | 11.000 | 550.000 |
| **Tổng** | **100** | — | **1.150.000** |

### 20.4. Tính GI-02 và số dư cuối

GI-02 xuất 40 chiếc từ lớp L-B:

- 40 × 12.000 = **480.000 VND**
- L-B còn 10 chiếc × 12.000 = 120.000 VND
- L-C còn 50 chiếc × 11.000 = 550.000 VND

**Kết quả cuối:**

| Chỉ tiêu | Kết quả |
|---|---:|
| Tổng nhập | 230 chiếc |
| Tổng xuất | 170 chiếc |
| On-hand cuối | **60 chiếc** |
| Giá trị GI-01 | 1.360.000 VND |
| Giá trị GI-02 | 480.000 VND |
| Tổng giá vốn xuất | **1.840.000 VND** |
| Giá trị tồn cuối | **670.000 VND** |

Kiểm tra: tổng giá trị nhập = 100×10.000 + 80×12.000 + 50×11.000 = **2.510.000 VND**. Giá trị nhập 2.510.000 − giá vốn xuất 1.840.000 = **670.000 VND** tồn cuối. Quantity: 100 + 80 + 50 − 130 − 40 = **60 chiếc**.

**Lưu ý:** FIFO costing ở ví dụ không bắt buộc chọn lot vật lý L-A trước. Nếu kho dùng FEFO hoặc rule chất lượng, physical picking có thể chọn lot khác. Khi đó cần xác định ERP có hỗ trợ tách physical lot selection và cost layer selection hay không, đồng thời đảm bảo quantity/lot và cost posting đối soát được.

## 21. Bài thực hành: cấu hình tồn kho, lot/serial và valuation

### 21.1. Đề bài

Doanh nghiệp giả định **An Bình** có một pháp nhân, hai plant và ba kho:

- **PL-MFG:** nhà máy sản xuất, có kho nguyên liệu RM và kho thành phẩm FG.
- **PL-DC:** trung tâm phân phối, có kho hàng bán.
- Mặt hàng **CHEM-A** có hạn dùng và phải quản lý lot, QC inspection và FEFO.
- Mặt hàng **PUMP-01** có serial, theo dõi bảo hành và lịch sử sửa chữa.
- Mặt hàng **BOX-STD** là bao bì phổ thông, chỉ cần quản lý item/location.
- CHEM-A được mua theo hai giá khác nhau; Finance đang cân nhắc FIFO hoặc moving average.
- WMS quản lý bin, tác vụ kho và event nhận/xuất; ERP quản lý costing và sổ kế toán.

Yêu cầu:

1. Xác định item tracking cho ba mặt hàng và trường bắt buộc khi nhận/xuất.
2. Thiết kế trạng thái inventory/quality cho CHEM-A, bao gồm hàng chờ QC và hàng sắp hết hạn.
3. Xác định ownership, plant/warehouse và phạm vi valuation; liệt kê quyết định cần Finance/Quality/Operations xác nhận.
4. Đề xuất luồng tích hợp WMS–ERP và khóa chống trùng.
5. Viết tối thiểu sáu test case bao gồm expiry, serial duplicate, QC hold, transfer, retry và costing.
6. Nêu số liệu phải migration và đối soát trước cutover.

### 21.2. Gợi ý tự đối chiếu

| Item | Tracking gợi ý | Kiểm soát chính |
|---|---|---|
| CHEM-A | Lot + manufacture/expiry/retest date | QC hold/release, FEFO, minimum remaining shelf life, trace forward/backward. |
| PUMP-01 | Serial | Unique serial, warranty, customer/installation, repair history, return. |
| BOX-STD | Item + location | UOM, quantity, reorder, cycle count; không cần lot/serial nếu không có yêu cầu khác. |

CHEM-A cần phân biệt on-hand với available; hàng chờ QC không được cấp phát. WMS phát event nhận/xuất có event ID, lot, quantity, UOM, location và event time; ERP trả trạng thái nghiệp vụ và chứng từ. Retry cùng event ID không tạo movement thứ hai; cùng ID nhưng payload đổi phải thành conflict. Finance chọn FIFO hay moving average sau khi xác nhận chuẩn/chính sách và thử các trường hợp nhập giá khác nhau, xuất hàng và nhập điều chỉnh muộn.

Trước cutover, cần đối soát số lượng theo item/plant/warehouse/bin/status/ownership; lot/serial và ngày; reservations, in-transit, consignment; cost layer/average/standard và giá trị theo valuation area; inventory subledger với GL. Không chỉ nạp tổng số dư item.

## 22. Các lỗi cấu hình thường gặp

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Dùng một số on-hand cho cả available và quality hold | Bán/cấp phát hàng chưa được phép. | Tách status và định nghĩa công thức available. |
| Bật lot/serial nhưng không bắt buộc ở tất cả movement | Đứt traceability khi chuyển/xuất/trả. | Test end-to-end mọi movement và exception. |
| Dùng expiry date như manufacture date | FEFO và cảnh báo sai. | Định nghĩa trường và nguồn dữ liệu rõ. |
| Không có owner của lot/serial | Mã trùng, sai nguồn, thiếu genealogy. | Master data/quality governance và validation. |
| Đồng nhất warehouse với valuation area | Phân mảnh giá trị hoặc cấu hình sai. | Finance xác nhận cấp định giá theo ERP. |
| Cho phép negative inventory không kiểm soát | Cost layer và giá vốn có thể sai. | Policy, limit, role, monitoring và test. |
| Nhầm FIFO picking với FIFO costing | Xuất vật lý và giá vốn không được giải thích. | Đặc tả riêng physical allocation và cost flow. |
| Gộp hàng ký gửi vào owned stock | Sai quyền sở hữu, tồn và công nợ. | Ownership dimension và quy trình tiêu thụ ký gửi. |
| Replay message mà không kiểm tra trạng thái ERP | Nhân đôi tồn hoặc bút toán. | Idempotency, event ID, query status trước replay. |
| Điều chỉnh số lượng mà không kiểm tra giá trị | Subledger/GL không khớp. | Revaluation/cost posting và reconciliation. |
| Đóng kho khi còn reservation/open task | Giao dịch treo và mất khả năng xuất/nhận. | Checklist đóng location và xử lý tồn. |
| Migration chỉ nạp quantity tổng | Mất lot/serial, ownership, cost layer và truy xuất. | Nạp chi tiết theo chiều và kiểm soát số liệu. |

## 23. Checklist phê duyệt cấu hình tồn kho

- [ ] Đã xác định phạm vi pháp nhân, plant, inventory organization, warehouse, storage location và bin.
- [ ] Đã phân biệt on-hand, available, reserved, quality hold, blocked, in-transit và consignment.
- [ ] Mỗi item có tracking level rõ: item-only, lot, serial hoặc lot + serial.
- [ ] Lot/serial có quy tắc đánh số, tính duy nhất, nguồn, thuộc tính và owner.
- [ ] Hạn dùng, manufacture date, retest date, shelf-life và FEFO/FIFO được định nghĩa.
- [ ] Inventory status và quality disposition có mapping và quyền release rõ.
- [ ] Ownership được tách cho owned, supplier consignment, customer-owned và third-party stock.
- [ ] Finance/Costing xác nhận phương pháp định giá, cấp valuation, currency, cost book và effective date.
- [ ] Đã phân biệt physical flow với cost flow; FIFO/FEFO picking không bị nhầm với FIFO costing.
- [ ] Landed cost, standard cost, variance, revaluation, impairment và UOM conversion có quy tắc phù hợp.
- [ ] Movement type, transfer, return, scrap, adjustment và negative inventory được kiểm soát.
- [ ] Kiểm kê có tolerance, recount, maker-checker, reason code và audit.
- [ ] WMS/MES/QMS/ERP có system of record, event contract, idempotency, retry và reconciliation.
- [ ] Role/SoD theo plant, warehouse, status và quyền định giá đã được kiểm thử.
- [ ] Migration có item, lot, serial, status, ownership, reservation, in-transit và cost layer.
- [ ] Inventory subledger, valuation và GL được đối soát theo pháp nhân/valuation area/currency.
- [ ] SIT/UAT bao gồm lot/serial, expiry, QC, FEFO, transfer, duplicate, cost và recovery.
- [ ] Cutover có freeze, xử lý giao dịch đang chạy, số dư đầu kỳ và hypercare.
- [ ] Có owner, dashboard, runbook và KPI cho chênh lệch tồn, expired stock, DLQ và reconciliation.

**Kết luận:** cấu hình tồn kho đúng phải quản lý riêng **số lượng, vị trí, quyền sở hữu, trạng thái, lot/serial và giá trị**. Lot/serial tạo khả năng truy xuất; FIFO/FEFO điều khiển cách cấp phát vật lý; phương pháp định giá và cấp valuation quyết định giá trị tồn và giá vốn. Khi các chiều này có owner, rule, quyền, tích hợp, kiểm kê và đối soát rõ ràng, ERP mới hỗ trợ được quản trị hàng hóa xuyên suốt từ nhận hàng, sản xuất, lưu kho đến giao hàng và báo cáo tài chính.
