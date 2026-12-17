# Tồn kho theo kho, vị trí, lô, serial, hạn dùng và giá trị khi áp dụng

## 1. Vì sao số dư tồn kho phải được chuyển theo đúng chiều quản lý?

Khi triển khai ERP mới, doanh nghiệp không chỉ chuyển một con số tổng “hàng tồn kho” vào sổ cái. Hệ thống vận hành cần biết hàng đang ở pháp nhân, nhà máy, kho, vị trí nào; thuộc mã vật tư nào; có được bán, sử dụng hay đang bị giữ để kiểm tra chất lượng; được quản lý theo lô hay serial; còn hạn sử dụng đến ngày nào; và được định giá theo phương pháp nào. Nếu chỉ nạp tổng giá trị, sổ cái có thể cân nhưng nhân viên kho không thể tìm hàng, xuất đúng lô, truy vết serial hoặc xác định số lượng khả dụng.

**Số dư tồn kho đầu kỳ (inventory opening balance)** là số lượng và giá trị hàng còn thuộc quyền sở hữu hoặc phạm vi ghi nhận của doanh nghiệp tại thời điểm chốt chuyển đổi, được phân loại theo các chiều quản lý mà ERP đích yêu cầu. **Số dư theo chiều chi tiết** phải khớp với dữ liệu nguồn và có thể tổng hợp về sổ phụ tồn kho, tài khoản hàng tồn kho trên sổ cái (GL).

Trong dịch vụ **ERP_IMPLEMENTATION**, chuyển số dư tồn kho liên quan trực tiếp đến khảo sát quy trình kho, thiết kế cấu trúc tổ chức, master data, valuation, mapping, tích hợp WMS/MES, phân quyền, đối soát, SIT/UAT, cutover và hỗ trợ sau go-live. Một dòng tồn kho sai kho hoặc sai lô có thể làm phát sinh giao hàng sai, sai giá vốn, sai báo cáo tuổi tồn và mất khả năng truy xuất nguồn gốc.

Mục tiêu của bài học là thiết kế và kiểm soát dữ liệu tồn kho tại thời điểm chuyển kỳ theo đúng mức chi tiết cần thiết, bảo đảm ba lớp khớp nhau:

1. **Thực tế vận hành:** hàng tồn ở đâu, là hàng gì, số lượng bao nhiêu, trạng thái nào và thuộc quyền sở hữu của ai.
2. **Sổ phụ tồn kho:** số lượng, đơn vị tính, lô/serial, hạn dùng và giá trị theo quy tắc định giá.
3. **Sổ cái:** tổng giá trị tồn kho và các tài khoản liên quan khớp với số dư đã được kế toán xác nhận.

### Kết quả học tập

Sau bài học, người học có thể:

- Xác định mức chi tiết (grain) của số dư tồn kho đầu kỳ theo kho, vị trí, vật tư, trạng thái, lô, serial và hạn dùng khi áp dụng.
- Phân biệt số lượng, giá trị tồn kho, quyền sở hữu và trạng thái sử dụng.
- Chuẩn bị dữ liệu nguồn, chuẩn hóa UOM, mapping kho/vị trí/vật tư và kiểm soát lô/serial.
- Chọn cách chuyển giá trị phù hợp với phương pháp định giá và thiết kế ERP đích.
- Đối chiếu số lượng, giá trị, sổ phụ tồn kho và GL; xử lý chênh lệch trước khi ký.
- Tổ chức diễn tập R1/R2, quyết định tiếp tục hay quay lui theo cửa sổ cutover và lưu bằng chứng bàn giao.

## 2. Phân biệt số dư tồn kho, số dư GL và giao dịch mở

### 2.1. Ba lớp dữ liệu không được nhập lẫn

| Lớp dữ liệu | Nội dung | Ví dụ |
|---|---|---|
| **Master data** | Danh mục cấu trúc và quy tắc để nhận diện hàng | Pháp nhân, nhà máy, kho, vị trí, vật tư, UOM, nhóm định giá, chính sách lot/serial |
| **Inventory subledger/opening detail** | Số lượng và giá trị tồn theo chiều chi tiết tại thời điểm chốt | 100 chiếc tại khóa đích PL1/K01/M01/L01, giá trị 60 triệu VND |
| **GL opening balance** | Số dư tổng hợp theo tài khoản, pháp nhân, ledger và dimension tài chính | Tài khoản hàng tồn kho có số dư 60 triệu VND |

Số dư chi tiết tồn kho là cơ sở vận hành; số dư GL là tổng hợp kế toán. Khi nạp vào ERP, cần biết cơ chế của hệ thống: nếu việc nạp số dư tồn kho tự sinh bút toán vào tài khoản đối chiếu, không được nhập thêm cùng giá trị một lần nữa như số dư GL độc lập. Nếu ERP yêu cầu nạp sổ phụ và GL bằng hai bước, phải kiểm soát bút toán đối ứng và tổng đối soát để không ghi trùng.

### 2.2. Số dư tồn kho khác giao dịch mở

- **Số dư đầu kỳ:** lượng và giá trị đã tồn tại tại thời điểm chốt.
- **Giao dịch mở:** PO chưa nhận đủ, lệnh chuyển kho chưa hoàn tất, đơn bán chưa giao, hàng đang đi đường hoặc chứng từ đang xử lý.
- **Giao dịch lịch sử:** chứng từ trước thời điểm chốt chỉ được giữ để tra cứu hoặc audit, không được phát lại làm tăng/giảm tồn lần nữa.
- **Giao dịch phát sinh sau chốt:** phải được ghi nhận đúng một lần trên hệ thống được chọn trong giai đoạn chuyển đổi.

Ví dụ, nếu 100 chiếc đã nằm trong số dư tồn kho đầu kỳ, không được import lại phiếu nhập kho lịch sử tạo ra 100 chiếc đó. Nếu một lệnh chuyển kho còn đang đi đường tại thời điểm chốt, phải xác định hàng thuộc kho nguồn, kho đích hay trạng thái in-transit theo chính sách, không cộng cả hai đầu.

## 3. Xác định grain của số dư tồn kho

**Grain** là mức chi tiết mà một dòng số dư đại diện. Nếu grain không rõ, dữ liệu có thể bị gộp quá mức hoặc bị nhân đôi khi tổng hợp.

### 3.1. Các chiều thường gặp

| Chiều | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Legal entity | Pháp nhân nào sở hữu/ghi nhận hàng? | LE01 |
| Site/plant | Hàng thuộc nhà máy hoặc cơ sở nào? | SITE-A |
| Warehouse | Hàng nằm trong kho nào? | WH-01 |
| Location/bin | Hàng ở vị trí/kệ/ngăn nào? | BIN-A01 |
| Material/item | Hàng hóa/vật tư nào? | ITEM-100 |
| Stock status | Hàng khả dụng, kiểm tra chất lượng, bị khóa hay hư hỏng? | Unrestricted, Quality, Blocked |
| Ownership | Hàng thuộc công ty, khách hàng, nhà cung cấp hay bên ký gửi? | Company-owned, consignment |
| Lot/batch | Hàng thuộc lô sản xuất/nhập nào? | LOT-2026-09 |
| Serial | Đơn vị riêng lẻ có số serial nào? | SN-000123 |
| Expiry/shelf life | Hạn dùng hoặc ngày tái kiểm là khi nào? | 31/03/2027 |
| UOM | Số lượng được tính theo đơn vị nào? | EA, BOX, KG |
| Valuation | Giá trị và cơ sở định giá là gì? | Standard cost, moving average, FIFO layer |
| Currency/valuation area | Giá trị được đo theo tiền tệ và phạm vi định giá nào? | VND, valuation area VA-01 |

Không phải mọi kho đều cần mọi chiều. Một vật tư không quản lý lô không nên bị ép gán lot giả; hàng không có serial không được sinh serial tùy tiện. Ngược lại, nếu ERP đích hoặc quy trình pháp lý/chất lượng yêu cầu lot, serial hoặc hạn dùng, dữ liệu thiếu phải được xử lý như ngoại lệ trước khi cho phép giao dịch.

### 3.2. Mức chi tiết phải đủ để tái tạo trạng thái tại thời điểm chốt

Một dòng số dư có thể có grain:

**Pháp nhân × site × warehouse × location × material × stock status × ownership × lot × serial × expiry × UOM × valuation key.**

Đây là danh sách chiều có thể áp dụng, không phải yêu cầu mọi trường đều khác rỗng. Cần xác định:

- Chiều nào là khóa bắt buộc của một dòng trong ERP đích.
- Chiều nào chỉ là thuộc tính mô tả hoặc phục vụ báo cáo.
- Chiều nào chỉ áp dụng với nhóm vật tư nhất định.
- Chiều nào quyết định quyền sở hữu và bút toán.
- Chiều nào quyết định giá trị hoặc lớp định giá.

Nếu hai dòng khác trạng thái chất lượng hoặc khác chủ sở hữu, không gộp chỉ vì cùng vật tư và kho. Nếu cùng một lô nằm ở hai bin, giữ riêng nếu ERP đích quản lý tồn ở cấp bin. Nếu hệ thống đích chỉ quản lý ở cấp kho, phải có quy tắc tổng hợp được phê duyệt và giữ bảng chi tiết nguồn để truy nguyên.

### 3.3. Không suy nghĩa mã ghép nếu chưa có data dictionary

Mã đích dạng PL1/K01/M01/L01 có thể là một khóa ghép của nhiều chiều. Phải dùng mapping specification để xác định mỗi đoạn là plant, warehouse, material, lot, serial, location hay một khóa tổng hợp khác. Không thể xác định segment nào đại diện cho chiều nào chỉ từ hình dạng mã. Trong bài thực hành CD-09, giữ nguyên toàn bộ khóa đích PL1/K01/M01/L01 theo dữ kiện đã cho; các trường lot, serial và expiry không có giá trị riêng được cung cấp. Các mã SITE-A, WH-01, BIN-A01 và ITEM-100 trong phần ví dụ là mã minh họa độc lập, không phải cách giải mã khóa CD-09.

## 4. Kho, vị trí và cấu trúc tổ chức

### 4.1. Phân biệt site, warehouse và location

- **Site/plant:** cơ sở vận hành hoặc phạm vi tổ chức chứa kho, sản xuất và các hoạt động liên quan.
- **Warehouse:** đơn vị quản lý lưu trữ và xử lý nhập/xuất/chuyển kho.
- **Location/bin:** vị trí vật lý cụ thể như khu, dãy, kệ, tầng hoặc ngăn.
- **Storage type/zone:** vùng có điều kiện hoặc quy tắc xử lý riêng, ví dụ hàng lạnh, hàng nguy hiểm, khu cách ly.

ERP có thể đặt tên và cấu trúc khác nhau. Một số hệ thống quản lý bin ở WMS độc lập; ERP chỉ lưu tổng theo warehouse. Cần xác định hệ thống nào là nguồn chuẩn cho từng chiều và cách đối soát.

### 4.2. Mapping kho và vị trí

| Trường nguồn | Trường đích | Kiểm tra |
|---|---|---|
| Company/Legal entity | Legal entity | Pháp nhân hợp lệ và đúng phạm vi ghi sổ |
| Plant/site | Site/plant | Có tồn tại và được phép quản lý vật tư |
| Storage location/warehouse | Warehouse | Thuộc đúng site và trạng thái active |
| Bin/location | Location/bin | Thuộc đúng warehouse, có sức chứa/quy tắc nếu áp dụng |
| Storage zone | Storage type/zone | Điều kiện bảo quản và xử lý phù hợp |
| Stock owner | Ownership/partner | Phân biệt hàng sở hữu và hàng giữ hộ/ký gửi |

Không được map mọi kho cũ vào một kho tổng chỉ để dễ nạp nếu người dùng cần tiếp tục picking, replenishment, kiểm kê hoặc truy xuất hàng theo vị trí. Nếu phải thay đổi cấu trúc kho, cần phê duyệt cách tổng hợp, kế hoạch kiểm kê và kiểm thử luồng vận hành sau chuyển đổi.

### 4.3. Hàng đang chuyển kho

Tại thời điểm chốt, một lượng hàng có thể đã xuất khỏi kho nguồn nhưng chưa được nhận ở kho đích. Cần thống nhất:

- Hàng đã được ghi nhận ở trạng thái in-transit hay vẫn thuộc kho nguồn?
- Ai sở hữu hàng và pháp nhân nào ghi nhận?
- Chứng từ chuyển kho nào là tham chiếu?
- Có cần ghi nhận hàng đi đường trong GL hoặc sổ phụ riêng không?
- Sau khi mở hệ thống, receipt tại kho đích sẽ tiếp tục từ trạng thái nào?

Không nạp cùng một lượng vào cả kho nguồn, kho đích và in-transit. Chỉ một trạng thái phải đại diện cho quyền sở hữu/số lượng theo quy tắc tại thời điểm chốt.

## 5. Vật tư, UOM và số lượng

### 5.1. Xác định đơn vị tính cơ sở

Số lượng tồn phải được chuyển theo UOM mà ERP đích dùng để quản lý và định giá. Nếu nguồn dùng thùng còn đích dùng chiếc, phải có hệ số quy đổi có thẩm quyền.

Ví dụ:

- 1 thùng = 12 hộp.
- 1 hộp = 10 chiếc.
- 1 thùng = 120 chiếc.

Nếu nguồn ghi 5 thùng, số lượng cơ sở là 600 chiếc. Phải xác minh chiều quy đổi, độ chính xác, quy tắc làm tròn và thời điểm hiệu lực. Không suy đoán hệ số chỉ từ mô tả hoặc quy cách in trên nhãn nếu master chưa được xác minh.

### 5.2. Các kiểm tra số lượng

- Số lượng nguồn không âm nếu loại tồn không cho phép số âm.
- Tổng theo material/site/warehouse khớp báo cáo nguồn.
- UOM có trong danh mục đích và conversion hợp lệ.
- Không trộn quantity của các trạng thái khác nhau.
- Serial-managed item có số lượng phù hợp với danh sách serial duy nhất; thường mỗi serial đại diện một đơn vị, tùy cấu hình.
- Lot-managed item có tổng quantity theo lot khớp tổng item/location.
- Không có serial hoặc lot bị gán đồng thời vào hai vị trí nếu chính sách không cho phép.
- Hàng hư hỏng, hàng kiểm tra, hàng bị giữ và hàng khả dụng được phân loại đúng.

### 5.3. Kiểm kê vật lý và snapshot

Số dư hệ thống tại thời điểm chốt cần được so với bằng chứng kiểm kê hoặc báo cáo kho đã được phê duyệt. Nếu doanh nghiệp dùng cycle count hoặc kiểm kê toàn bộ, cần lưu:

- Thời điểm đếm và thời điểm khóa giao dịch.
- Vị trí và mã vật tư.
- Người đếm/người kiểm tra.
- Số lượng ghi nhận, chênh lệch và lý do.
- Điều chỉnh được duyệt và journal liên quan.

Không tự dùng số lượng sau thời điểm chốt để sửa số dư tại thời điểm chốt nếu không có cut-off adjustment và bằng chứng rõ ràng.

## 6. Quản lý lô, serial và hạn dùng

### 6.1. Lot/batch

Lô là nhóm đơn vị hàng được nhận diện chung theo một lần sản xuất, lần nhập, ngày sản xuất hoặc thuộc tính truy xuất. Tùy ngành, lô có thể cần liên kết với:

- Nhà sản xuất và nhà cung cấp.
- Ngày sản xuất, ngày nhận, ngày kiểm tra.
- Chứng nhận chất lượng và kết quả kiểm nghiệm.
- Hạn dùng hoặc ngày tái kiểm.
- Trạng thái chất lượng, lý do giữ và quyết định giải phóng.
- Quốc gia xuất xứ, nguồn nguyên liệu hoặc số lệnh sản xuất.

Khi chuyển lot, phải giữ nguyên định danh lô hoặc có bảng mapping source lot → target lot. Không tạo lô mới cho cùng hàng chỉ vì đổi ERP nếu điều đó làm mất khả năng truy xuất; nếu buộc đổi mã, cần giữ alias và lineage.

### 6.2. Serial

Serial nhận diện từng đơn vị riêng lẻ. Khi vật tư được quản lý serial, cần chuyển danh sách serial và trạng thái tương ứng, không chỉ chuyển tổng quantity.

Kiểm tra:

- Serial duy nhất trong phạm vi được quy định.
- Serial gắn đúng material, owner, warehouse/location và trạng thái.
- Serial đã bán, đã bảo hành, đã thanh lý hoặc đã xuất khỏi kho không được nạp thành tồn khả dụng.
- Tổng số serial đang tồn khớp quantity của vật tư serial-managed.
- Lịch sử liên quan cần giữ được để bảo hành, thu hồi hoặc truy xuất.

### 6.3. Hạn dùng và ngày liên quan

Phân biệt:

- **Manufacture date:** ngày sản xuất.
- **Expiry date:** hạn dùng cuối cùng theo chính sách.
- **Best-before date:** ngày chất lượng tốt nhất, có thể khác hạn dùng pháp lý.
- **Retest date:** ngày cần kiểm tra lại chất lượng.
- **Shelf-life expiration:** ngày hết thời hạn sử dụng được tính từ ngày sản xuất/nhận theo quy tắc.

Không tự tính expiry nếu thiếu dữ kiện hoặc chưa biết quy tắc shelf life, timezone và cách tính ngày. Nếu ERP đích bắt buộc expiry cho nhóm hàng nhưng nguồn không có, đưa vào exception và yêu cầu Quality/Business Owner xác minh.

### 6.4. Khi nào các chiều này không áp dụng?

Một số hàng hóa không quản lý lot, serial hoặc expiry. Cần có giá trị trạng thái rõ như Not applicable theo chính sách, phân biệt với Missing/Unknown. Không điền chuỗi giả như LOT-DEFAULT hoặc ngày 31/12 chỉ để vượt kiểm tra.

## 7. Trạng thái tồn và quyền sở hữu

### 7.1. Phân loại trạng thái

| Trạng thái | Ý nghĩa | Kiểm soát |
|---|---|---|
| Unrestricted/Available | Được phép dùng/bán theo quy trình | Có thể cấp phát nếu các điều kiện khác đạt |
| Quality inspection | Đang chờ kiểm tra hoặc quyết định chất lượng | Không tự coi là khả dụng |
| Blocked | Bị khóa do chất lượng, pháp lý hoặc kiểm soát | Chỉ giải phóng theo phê duyệt |
| Damaged/Expired | Hư hỏng hoặc hết hạn | Cách ly, xử lý theo quy trình |
| Returns/Inspection | Hàng trả đang kiểm tra | Chưa chắc được nhập lại tồn bán được |
| In-transit | Hàng đang chuyển giữa địa điểm | Theo dõi tuyến và chứng từ chuyển |
| Consignment | Hàng ký gửi, có thể chưa thuộc quyền sở hữu công ty | Tách quyền sở hữu và trách nhiệm lưu kho |

Tên trạng thái và tài khoản liên quan tùy ERP. Không map mọi loại tồn về Available nếu trạng thái nguồn khác nhau.

### 7.2. Quyền sở hữu

Phải phân biệt hàng:

- Do doanh nghiệp sở hữu.
- Hàng nhà cung cấp ký gửi tại kho doanh nghiệp.
- Hàng khách hàng gửi giữ hoặc gửi gia công.
- Hàng thuộc pháp nhân khác trong tập đoàn.
- Hàng đang vận chuyển nhưng quyền sở hữu đã chuyển hoặc chưa chuyển theo hợp đồng.

Vị trí vật lý không tự quyết định quyền sở hữu. Hàng ở trong kho công ty chưa chắc thuộc tài sản của công ty; hàng ở kho bên thứ ba có thể vẫn thuộc doanh nghiệp. Điều này ảnh hưởng số dư tồn, GL, bảo hiểm và báo cáo.

## 8. Định giá tồn kho và chuyển giá trị

### 8.1. Số lượng và giá trị phải cùng grain hoặc có quy tắc tổng hợp

Một dòng tồn kho cần xác định:

- Quantity và UOM.
- Unit cost hoặc valuation layer khi phương pháp yêu cầu.
- Extended value.
- Currency và valuation area.
- Costing method.
- Các khoản landed cost/variance được vốn hóa theo chính sách.
- Tài khoản inventory/valuation class và dimension tài chính liên quan.

Không phải ERP nào cũng định giá ở cấp bin, lot hoặc serial. Có hệ thống lưu quantity theo bin nhưng giá trị theo material/valuation area; có hệ thống hỗ trợ cost layer theo lot. Phải hiểu đúng thiết kế đích để không nhân giá trị khi một dòng được tách thành nhiều vị trí.

### 8.2. Các phương pháp định giá phổ biến

| Phương pháp | Đặc điểm | Dữ liệu cần chú ý khi chuyển |
|---|---|---|
| Standard cost | Giá chuẩn được phê duyệt, chênh lệch xử lý riêng | Standard price, effective date, variance accounts |
| Moving weighted average | Giá bình quân thay đổi theo nhập/xuất | Quantity và total value tại thời điểm chốt; quy tắc làm tròn |
| FIFO | Giá vốn xuất theo lớp nhập trước | Remaining quantity/value theo từng layer nếu ERP đích cần tiếp tục FIFO |
| Specific identification | Theo dõi giá trị từng đơn vị/serial/lô cụ thể | Serial/lot và cost assigned cho từng đơn vị khi áp dụng |
| Actual/landed cost | Có thể phân bổ cước, thuế/phí và chi phí mua vào | Thành phần giá trị, allocation basis và trạng thái phân bổ |

Không chuyển một đơn giá trung bình rồi xóa các layer FIFO nếu hệ thống đích cần giữ tuổi và lớp giá để tính giá vốn. Ngược lại, không tạo layer giả nếu nguồn chỉ cung cấp số lượng và tổng giá trị mà chính sách đích cho phép chuyển theo average value.

### 8.3. Ví dụ tính giá trị

Nếu một vật tư có 100 chiếc, đơn giá trị giá 600.000 VND/chiếc:

\[
100\times600.000=60.000.000\text{ VND}=60\text{ triệu VND}.
\]

Nếu tách thành hai vị trí 60 và 40 chiếc mà cùng đơn giá, giá trị phải phân bổ lần lượt 36 triệu và 24 triệu, tổng vẫn là 60 triệu. Không được copy toàn bộ 60 triệu vào cả hai vị trí.

Nếu nguồn chỉ có tổng 60 triệu và 100 chiếc nhưng không có giá trị theo lot, không tự chia giá trị theo số lượng nếu các lô có giá vốn khác nhau. Cần lấy valuation detail từ nguồn có thẩm quyền hoặc xử lý theo chính sách được kế toán phê duyệt.

### 8.4. Đối chiếu inventory subledger với GL

Đối chiếu tối thiểu theo:

- Pháp nhân và ledger.
- Tài khoản hàng tồn kho và valuation class.
- Site/warehouse hoặc valuation area.
- Currency và kỳ chốt.
- Tổng quantity và total value theo material.
- Các loại tồn bị khóa, hàng đi đường và ký gửi nếu có tài khoản riêng.

Tổng giá trị sổ phụ phải khớp tài khoản GL tương ứng sau khi xét các khoản điều chỉnh được duyệt. Chênh lệch cần phân loại nguyên nhân, không tạo journal cân số mà không biết vì sao.

## 9. Chuẩn bị dữ liệu nguồn và mapping

### 9.1. Hồ sơ dữ liệu cần thu thập

- Snapshot tồn kho tại ngày/giờ chốt.
- Danh mục pháp nhân, site, warehouse, location/bin và storage zone.
- Danh mục vật tư, UOM và hệ số quy đổi.
- Lot/batch, serial, ngày sản xuất, expiry/retest date nếu áp dụng.
- Stock status, owner, consignment và in-transit.
- Quantity, unit cost, valuation layer, total value và currency.
- Báo cáo valuation/subledger và số dư GL.
- Chứng từ kiểm kê, điều chỉnh, hàng đang chuyển, hàng trả và giao dịch mở liên quan.
- Mapping source ID → target ID và quy tắc chuyển đổi.

### 9.2. Mapping kho và vật tư

| Nhóm mapping | Ví dụ | Bằng chứng cần có |
|---|---|---|
| Site/plant | Site nguồn → SITE-A | Cấu trúc tổ chức đã phê duyệt |
| Warehouse | Kho nguồn → WH-01 | Warehouse master và quan hệ site |
| Material | Item nguồn → ITEM-100 | Material cross-reference, quy cách, GTIN/legacy ID |
| Location | Bin nguồn → BIN-A01 | Danh mục vị trí và quan hệ warehouse |
| Lot/serial | Lot/serial nguồn → target lot/serial | Danh sách truy xuất và uniqueness |
| Stock status | QA hold → Quality | Quy tắc trạng thái và quyền sử dụng |
| UOM | Thùng → chiếc | Conversion đã xác minh |
| Valuation | Source cost → target valuation | Chính sách định giá và account mapping |

Khóa đích có thể là khóa ghép. Mapping phải có cột cho từng thành phần, không chỉ lưu chuỗi ghép nếu cần kiểm tra từng chiều. Nếu dữ kiện chưa xác định được đoạn mã, không tự diễn giải; yêu cầu data owner cung cấp data dictionary.

### 9.3. Profiling và cleansing

Trước khi nạp:

1. Kiểm tra duplicate material, warehouse, bin, lot và serial.
2. Tìm quantity âm, quantity bằng 0 nhưng value khác 0, hoặc value âm bất thường.
3. Tìm UOM không có conversion, conversion sai chiều hoặc làm tròn mất số lượng.
4. Tìm lot/serial trùng hoặc gắn nhiều vị trí không hợp lệ.
5. Tìm expiry thiếu, đã hết hạn hoặc ngày không hợp lệ với nhóm hàng.
6. Tìm stock status không map hoặc owner không xác định.
7. Tìm vật tư active nhưng thiếu valuation class/account mapping.
8. So tổng theo kho/vật tư với báo cáo nguồn và kiểm kê.

Không tự sửa dữ liệu bất thường chỉ để load thành công. Mỗi sửa đổi cần nguồn bằng chứng, người phê duyệt và log trước/sau.

## 10. Chốt thời điểm và tạo snapshot chuyển đổi

### 10.1. Cut-off

Cut-off xác định giao dịch nào thuộc số dư đầu kỳ và giao dịch nào được ghi nhận sau khi hệ thống mới mở. Phải ghi rõ ngày, giờ, múi giờ, phạm vi pháp nhân, hệ thống nguồn và trạng thái giao dịch.

Quy trình tham khảo:

1. Thông báo thời điểm freeze và giao dịch bị dừng.
2. Dừng hoặc khóa các giao diện, job, thiết bị và tác vụ có thể phát sinh movement.
3. Chờ giao dịch đang chạy hoàn tất hoặc đưa vào danh sách in-flight.
4. Chụp snapshot quantity/value và lưu timestamp, run ID, query/report version.
5. Đối chiếu với kiểm kê, subledger và GL.
6. Xác nhận mọi giao dịch sau cut-off có cơ chế xử lý riêng.

### 10.2. Phân biệt snapshot và phát sinh sau snapshot

Một giao dịch sau cut-off không được cộng vào snapshot trước cut-off. Khi hệ thống mở lại, phải xác định hệ thống nào là nơi ghi nhận chính thức trong giai đoạn chuyển tiếp và cách nhập lại giao dịch ngoại tuyến để tránh mất hoặc trùng.

### 10.3. Bảo vệ tính tái lập

Lưu file snapshot, checksum, thời điểm, bộ lọc, người chạy, nguồn và phiên bản mapping. Nếu phải chạy lại, dùng cùng snapshot và một lượt chạy có ID mới; không ghi chồng dữ liệu lên lượt trước nếu chưa reset hoặc đảo hợp lệ.

## 11. Trình tự nạp tồn kho và các đối tượng phụ thuộc

Trình tự chính xác tùy ERP và phương án migration, nhưng thường cần chuẩn bị theo phụ thuộc:

1. Pháp nhân, site/plant, warehouse, location và storage zone.
2. Material, UOM, conversion, lot/serial policy, valuation class.
3. Owner/partner, stock status và các danh mục liên quan.
4. Quy tắc định giá, tài khoản inventory, dimension và ledger.
5. Lot/batch, serial, expiry/retest và thuộc tính chất lượng nếu áp dụng.
6. Số lượng tồn chi tiết theo grain đã chốt.
7. Giá trị hoặc valuation layer theo phương pháp đích.
8. Tổng hợp subledger và posting/đối chiếu GL theo thiết kế.
9. Mở giao dịch tiếp diễn như picking, delivery, transfer hoặc replenishment theo cutover plan.

Nếu nạp tồn trước khi master hoặc UOM sẵn sàng, hệ thống có thể từ chối hoặc gắn sai chiều. Nếu nạp GL trước rồi nạp subledger mà cả hai cùng tạo bút toán, có thể ghi trùng. Runbook phải chỉ rõ công cụ, thứ tự, trạng thái, control total và cách retry.

### 11.1. Mỗi lượt nạp phải có kiểm soát

- Run ID, nguồn snapshot và phiên bản mapping.
- Số dòng đọc, số dòng hợp lệ, số dòng lỗi và số dòng được nạp.
- Tổng quantity và value theo các khóa đối chiếu.
- Danh sách rejected records và lý do.
- Tính idempotent hoặc cơ chế reset/reverse rõ ràng.
- Người chạy, người kiểm tra và bằng chứng xác nhận.

Không chạy lại một file trên cùng target mà không biết lượt trước đã tạo những gì. Nếu có lỗi, xác định bản ghi đã nạp, bản ghi lỗi và cách reset/đảo hợp lệ trước khi chạy lại.

## 12. Đối soát số lượng và giá trị

### 12.1. Đối soát số lượng

So sánh nguồn và đích theo đúng grain:

| Khóa đối chiếu | Số liệu nguồn | Số liệu đích | Điều kiện |
|---|---:|---:|---|
| Legal entity/site | Quantity tổng | Quantity tổng | Khớp sau mapping |
| Warehouse | Quantity theo kho | Quantity theo kho | Không chuyển nhầm kho |
| Material | Quantity theo vật tư/UOM | Quantity theo vật tư/UOM | Đã chuẩn hóa conversion |
| Location/bin | Quantity theo vị trí | Quantity theo vị trí | Khớp nếu đích quản lý bin |
| Lot/batch | Quantity theo lô | Quantity theo lô | Không mất hoặc gộp lô trái phép |
| Serial | Danh sách serial | Danh sách serial | Không trùng, thiếu hoặc thừa |
| Stock status/owner | Quantity theo trạng thái/chủ sở hữu | Quantity theo trạng thái/chủ sở hữu | Không biến hàng blocked/consignment thành available/company-owned |

### 12.2. Đối soát giá trị

So sánh total value theo valuation area, material, currency, account và các chiều định giá có hỗ trợ. Chênh lệch có thể đến từ:

- Khác UOM hoặc hệ số quy đổi.
- Làm tròn unit cost.
- Mất valuation layer/FIFO layer.
- Sai currency hoặc exchange rate.
- Sai stock status/ownership.
- Thiếu landed cost hoặc allocation.
- Khác thời điểm ghi nhận movement.
- Account determination hoặc valuation class không đúng.

Phải xác định tolerance theo chính sách. Không dùng tolerance để che sai số lượng, sai lô, sai serial hoặc sai quyền sở hữu. Sai lệch quantity/identity thường cần bằng 0 đối với các khóa bắt buộc.

### 12.3. Đối soát sổ phụ với GL

Ví dụ nếu tổng inventory subledger là 60 triệu VND và GL inventory opening balance là 60 triệu VND, đối chiếu tổng bằng 0. Nếu subledger là 60 triệu nhưng GL là 65 triệu, cần xác định 5 triệu thuộc adjustment, goods-in-transit, landed cost hay lỗi mapping. Không tự nhập thêm 5 triệu vào tồn chi tiết chỉ để cân sổ.

### 12.4. Biên bản đối soát

Mỗi dòng chênh lệch cần:

- Khóa nguồn và khóa đích.
- Chiều bị lệch: quantity, value, UOM, warehouse, location, lot, serial, expiry, status hoặc owner.
- Số nguồn, số đích và chênh lệch theo quy ước thống nhất.
- Nguyên nhân, mức ảnh hưởng và owner xử lý.
- Hành động sửa, phê duyệt và kết quả chạy lại.
- Trạng thái mở/đóng và bằng chứng.

## 13. Diễn tập chuyển đổi CD-09: bộ dữ liệu và lỗi cần tái hiện

Phần thực hành dưới đây dùng ngữ cảnh có mã **chuyen-doi**, với mã diễn tập **CD-09**. Công ty CT09 dùng VND, giờ Việt Nam; chốt nguồn lúc **20:00 ngày 30/09/2026**. Mọi số tiền trong bảng là **triệu VND**, trừ khi ghi rõ đơn giá theo đồng. Đích là môi trường thử có thể đặt lại. Hai phương án chuyển đổi dùng công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

### 13.1. Bảng số dư và mapping đúng

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị (triệu VND) | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 VND |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Đối với tồn kho ST-01:

- Số lượng: **100 chiếc**.
- Đơn giá: **600.000 VND/chiếc**.
- Giá trị: **60.000.000 VND = 60 triệu VND**.
- Khóa đích được cung cấp nguyên văn: **PL1/K01/M01/L01**.

Case không cung cấp riêng giá trị lot, serial hoặc expiry date. Không được tự suy ra ý nghĩa từng đoạn của khóa đích hoặc bịa số lô/serial/hạn dùng. Nếu data dictionary và cấu hình đích yêu cầu các trường này, phải bổ sung dữ liệu từ nguồn có thẩm quyền hoặc giữ dòng ở trạng thái exception cho đến khi được xác minh.

### 13.2. Bảng cân đối thử tại thời điểm chốt

Bên Nợ gồm:

- Phải thu: 80 + 50 = **130**.
- Tồn kho: **60**.
- Nguyên giá tài sản: **120**.
- Tiền gửi: **40**.
- **Tổng Nợ = 350 triệu VND.**

Bên Có gồm:

- Hao mòn lũy kế: **30**.
- Phải trả: **70**.
- Vốn: **250**.
- **Tổng Có = 350 triệu VND.**

Giá trị còn lại của tài sản cố định là:

\[
120-30=90\text{ triệu VND}.
\]

Dòng FA-01 ghi giá trị còn lại 90 để kiểm tra tài sản; bảng cân đối thử ghi **nguyên giá 120 ở bên Nợ và hao mòn lũy kế 30 ở bên Có**. Không ghi thêm 90 vào GL vì sẽ làm tăng tài sản lần thứ hai. Tương tự, nếu nhập các khoản mở AR/AP và hệ thống tự tạo số dư tài khoản đối chiếu, không nhập thêm số dư tổng tương ứng.

## 14. Tái hiện lỗi R1 và phân tích tác động

### 14.1. Lỗi chuẩn hóa khóa khách hàng

Ở lượt R1, bước chuẩn hóa sai rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping bị sửa tay nhưng ghép nhầm:

| Khóa nguồn | Mapping đúng | Mapping sai ở R1 |
|---|---|---|
| AR-01 – 80 triệu, khách A-09 | BP-A | BP-B |
| AR-02 – 50 triệu, khách B-09 | BP-B | BP-A |

Tổng phải thu vẫn là:

\[
80+50=130\text{ triệu VND}.
\]

Vì vậy tổng GL có thể vẫn cân, nhưng phân bổ theo đối tác đã sai:

| Đối tác | Số đúng theo nguồn | Số nhận ở R1 | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Khoản AR-01 đã quá hạn thuộc khách A-09 bị gán sang BP-B; khoản AR-02 chưa đến hạn lại bị gán sang BP-A. Đây là lỗi khóa/định danh và phân bổ công nợ, không phải lỗi tổng tiền. Tổng cân bằng không chứng minh mapping đúng.

### 14.2. Bằng chứng cần lưu

- Giữ nguyên nhật ký lượt R1.
- Đánh dấu hai dòng mapping sai và nguồn gốc lỗi chuẩn hóa.
- Lưu bảng khóa trước chuẩn hóa, khóa sau chuẩn hóa và quy tắc đã áp dụng.
- Lưu báo cáo đối chiếu theo đối tác, chứng từ và hạn thanh toán.
- Lưu chênh lệch BP-A âm 30 và BP-B dương 30 theo quy ước đích trừ nguồn.
- Ghi người phát hiện, người xác nhận và quyết định xử lý.

Không xóa nhật ký R1 để làm cho lịch sử có vẻ sạch. R1 là bằng chứng kiểm thử cho thấy tổng số dư có thể cân trong khi đối tượng nhận bị sai.

## 15. Sửa mapping và chạy R2 an toàn

### 15.1. Trước khi chạy lại

1. Giữ nguyên log và kết quả R1.
2. Đánh dấu hai dòng sai, khóa thao tác tiếp tục sử dụng kết quả R1.
3. Sửa quy tắc chuẩn hóa để A-09 và B-09 giữ định danh riêng; không rút cả hai về khóa 09.
4. Sửa mapping theo bảng đích đúng: AR-01 → BP-A; AR-02 → BP-B.
5. Dùng thủ tục reset môi trường thử hoặc đảo hợp lệ các dòng R1 trước khi nạp lại.
6. Xác nhận target đã ở trạng thái sạch cho lần chạy R2.

**Không nạp chồng hai khoản mở mới lên R1.** Nếu chỉ chạy lại cùng file trên dữ liệu đã có, có thể tạo bốn dòng thay vì hai dòng hoặc làm sai số dư. Mỗi lượt phải có run ID và cơ chế idempotency/reset/reversal rõ.

### 15.2. Điều kiện R2

Chạy lại cùng đầu vào R2 phải bảo đảm:

- Mỗi khóa nguồn có đúng một dòng đích tương ứng.
- AR-01 chỉ map sang BP-A, số tiền 80 triệu, hạn 25/09.
- AR-02 chỉ map sang BP-B, số tiền 50 triệu, hạn 12/10.
- Tổng AR là 130 triệu.
- BP-A không còn chênh lệch; BP-B không còn chênh lệch.
- Hạn thanh toán, trạng thái quá hạn và thông tin chứng từ được giữ đúng.
- ST-01 vẫn map đúng khóa tồn kho PL1/K01/M01/L01, quantity 100 chiếc và value 60 triệu.
- Tổng số dư và các đối soát khác không bị ảnh hưởng bởi việc sửa mapping AR.

### 15.3. Nhánh thử lỗi trường bắt buộc

Trong nhánh thử riêng, cố ý bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng bị từ chối có trạng thái lỗi rõ ràng.
- Không tạo một BP-B rỗng hoặc thay bằng đối tượng khác.
- Dòng AR-02 được giữ trong exception queue, không mất nguồn.
- Thứ tự tải lại sau khi bổ sung trường được xác định.
- Retry không tạo duplicate và không ảnh hưởng các dòng đã thành công.

Nhánh này phải chạy trong môi trường thử có thể đặt lại, có run ID riêng và log riêng. Không trộn kết quả nhánh lỗi vào bản số dư được dùng để ký.

### 15.4. Đối chiếu trước khi ký

Đối chiếu theo:

- Đối tác BP-A/BP-B/BP-C.
- Chứng từ nguồn AR-01/AR-02/AP-01.
- Hạn thanh toán và trạng thái quá hạn.
- Tài khoản công nợ và số dư sổ phụ.
- Khoá tồn, quantity, UOM và valuation.
- Tài sản, nguyên giá, hao mòn và giá trị còn lại.
- Tiền gửi với sao kê ngân hàng.
- Tổng trial balance và các tài khoản đối chiếu.

Chỉ tổng hợp số liệu đã xác minh. Không ký chỉ vì tổng Nợ bằng tổng Có.

## 16. Thử giao dịch sau R2 và tách khỏi số dư chốt

Trong bản sao sau R2, thực hiện thử thu **20 triệu VND** cho AR-01. Kết quả phải là:

| Chỉ tiêu | Trước giao dịch thử | Sau thu 20 triệu |
|---|---:|---:|
| AR-01 tại BP-A | 80 | **60** |
| AR-02 tại BP-B | 50 | **50** |
| Tổng AR còn lại | 130 | **110** |
| Tiền gửi NH-01 | 40 | **60** |

Giao dịch thử phải tham chiếu AR-01 và BP-A, làm giảm công nợ đúng khách. **Loại giao dịch thử khỏi biên bản số dư tại thời điểm chốt 20:00 ngày 30/09/2026.** Đây là kiểm tra vận hành sau chuyển đổi, không được cộng ngược vào opening snapshot.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 cũng không thuộc ảnh chốt 20:00. Sau khi hệ thống mở lại, đơn phải được nhập đúng một lần trên hệ thống được chọn theo quyết định cutover. Cần giữ danh sách giao dịch ngoại tuyến, người nhập, thời điểm và trạng thái đối chiếu để tránh bỏ sót hoặc nhập trùng.

## 17. Quyết định tiếp tục hay quay lui theo cửa sổ cutover

### 17.1. Đồng hồ diễn tập CD-09

| Giờ Việt Nam | Mốc và bằng chứng |
|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng lại mất 20 phút |
| 00:00 ngày 01/10/2026 | Hạn đưa hệ thống đã xác minh trở lại phục vụ |

Nếu tiếp tục theo ước lượng ban đầu:

\[
22{:}10+40\text{ phút}+20\text{ phút}=23{:}10.
\]

R2 chỉ được xác nhận lúc **23:10**, muộn hơn mốc quyết định cuối.

### 17.2. Tính thời gian quay lui

Quay lui cần:

- Khôi phục: 45 phút.
- Xác minh: 15 phút.
- Dự phòng: 15 phút.
- **Tổng cửa sổ: 75 phút.**

Hạn đưa hệ thống trở lại phục vụ là 00:00. Do đó thời điểm cuối để bắt đầu quay lui:

\[
00{:}00-75\text{ phút}=22{:}45.
\]

**22:45 là mốc quyết định cuối**, không phải thời điểm bắt đầu xem xét. Nếu chờ đến 23:10 mới quyết định, sẽ không còn đủ 75 phút để khôi phục, xác minh và dự phòng.

### 17.3. Quyết định trong lượt R1

Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1; ban chỉ đạo quyết định hoãn và bắt đầu khôi phục **trước hoặc tại 22:45**. Không tiếp tục R2 theo ước lượng 23:10 trong lượt này. Quyết định phải ghi:

- Thời điểm ra quyết định.
- Bằng chứng R1 và các lỗi chưa khắc phục.
- Ước lượng R2 và xác minh.
- Cửa sổ khôi phục còn lại.
- Người báo rủi ro, người quyết định và người thực hiện.
- Trạng thái khôi phục và kết quả xác minh sau quay lui.

### 17.4. Lần diễn tập độc lập tiếp theo

Trong lần diễn tập độc lập sau, R2 đúng khóa và thử giao dịch hoàn tất trước **22:35**. Chỉ phê duyệt khi tất cả điều kiện sau được xác nhận:

- Số dư và khoản mở đối chiếu đúng.
- Phân quyền hoạt động đúng.
- Kết nối và giao diện cần thiết hoạt động.
- Khả năng phục hồi đã được xác minh.
- Nhân sự trực và đầu mối escalation sẵn sàng.
- Giao dịch ngoại tuyến OFF-09 có cách nhập đúng một lần.

Kết quả tốt của lần diễn tập độc lập không thay đổi quyết định hoãn của lượt R1 trước đó. Mỗi lượt có run ID, log và biên bản riêng.

## 18. Vai trò và bàn giao bằng chứng

| Vai trò | Trách nhiệm ký/xác nhận |
|---|---|
| Trưởng tài chính | Đối chiếu công nợ, sổ cái, tài khoản đối chiếu và số dư tài chính |
| Trưởng kho | Xác nhận số lượng, kho/vị trí, trạng thái và giá trị tồn |
| Trưởng vận hành | Xác nhận thời gian, tác vụ, kết nối và khả năng phục hồi |
| Data owner/master data owner | Xác nhận mapping khóa và định danh |
| Đội migration/IT | Lưu run ID, công cụ, nhật ký, lỗi, retry và kết quả kỹ thuật |
| Ban chỉ đạo | Ký quyết định cuối: tiếp tục, hoãn hoặc quay lui |

Bộ hồ sơ cần lưu:

- Mã lượt chạy và tên môi trường.
- Timestamp, múi giờ, snapshot và phiên bản mapping.
- Khóa nguồn, khóa đích đúng/sai và bảng mapping đã duyệt.
- Báo cáo chênh lệch trước/sau theo đối tác, chứng từ, hạn và tài khoản.
- Báo cáo tồn theo kho/vị trí/vật tư/trạng thái/lô/serial/hạn dùng khi áp dụng.
- Tổng quantity/value và đối chiếu GL.
- Nhật ký người chạy, người kiểm tra, lỗi, reset/reversal và retry.
- Quyết định tiếp tục/hoãn/quay lui cùng chữ ký có thẩm quyền.
- Danh sách giao dịch ngoại tuyến, tác vụ nền, giao diện và số dư cần theo dõi sau mở lại.

Phân biệt **biên bản quyết định của dự án**, **nhật ký kỹ thuật** và **xác nhận nghiệp vụ**. Ba loại bằng chứng có mục đích khác nhau và không thay thế lẫn nhau.

## 19. Kiểm thử SIT/UAT cho tồn kho đầu kỳ

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **INV-OB-01** | Nạp số dư theo site/warehouse/material | Tổng quantity theo khóa đích khớp nguồn |
| **INV-OB-02** | Nạp tồn ở nhiều location/bin | Không gộp sai vị trí; tổng kho vẫn khớp |
| **INV-OB-03** | Material dùng UOM mua khác UOM tồn | Quy đổi đúng hệ số và chiều |
| **INV-OB-04** | Lot-managed item | Mỗi lot giữ đúng quantity và thuộc tính |
| **INV-OB-05** | Serial-managed item | Danh sách serial duy nhất và tổng serial khớp quantity |
| **INV-OB-06** | Item có expiry bắt buộc | Hạn dùng được chuyển đúng; thiếu dữ liệu bị đưa vào exception |
| **INV-OB-07** | Hàng quality inspection/blocked | Không bị chuyển thành unrestricted |
| **INV-OB-08** | Hàng consignment/third-party | Quyền sở hữu được giữ đúng, không ghi nhận sai tài sản |
| **INV-OB-09** | Hàng in-transit | Không nhân đôi ở kho nguồn, kho đích và in-transit |
| **INV-OB-10** | Tồn kho có valuation layer | Quantity/value theo phương pháp định giá được bảo toàn |
| **INV-OB-11** | Tổng subledger so với GL | Chênh lệch bằng 0 hoặc có điều chỉnh được duyệt và giải trình |
| **INV-OB-12** | Chạy lại cùng snapshot | Không tạo duplicate; reset/reversal đúng runbook |
| **INV-OB-13** | Mapping khóa nguồn/đích sai | Báo cáo chênh lệch theo từng khóa; không chỉ báo tổng |
| **INV-OB-14** | Thiếu master/location/UOM bắt buộc | Dòng bị từ chối có lý do và owner |
| **INV-OB-15** | Chụp snapshot và phát sinh sau cut-off | Giao dịch sau cut-off không bị cộng vào opening balance |
| **INV-OB-16** | Nhập đơn ngoại tuyến sau mở lại | Giao dịch được nhập đúng một lần, không nằm trong snapshot trước cut-off |
| **INV-OB-17** | R1/R2 mapping AR trong diễn tập CD-09 | R1 giữ log sai; R2 map đúng một dòng mỗi source key |
| **INV-OB-18** | Quyết định rollback theo thời gian | Bắt đầu trước hoặc tại 22:45, đủ 75 phút tới 00:00 |

### 19.1. Tiêu chí nghiệm thu

- Cấu trúc site/warehouse/location và mapping đã được owner xác nhận.
- Material, UOM, conversion, stock status và ownership hợp lệ.
- Lot/serial/expiry được giữ đúng khi áp dụng; missing được xử lý như exception, không tự điền.
- Quantity theo khóa bắt buộc khớp nguồn; serial không trùng và lot/location không mất.
- Valuation và currency khớp theo chính sách; không nhân đôi value khi tách vị trí.
- Inventory subledger đối chiếu được với GL và tài khoản valuation.
- Số dư đầu kỳ tách biệt giao dịch lịch sử, giao dịch mở và phát sinh sau cut-off.
- Retry, reset/reversal và R1/R2 có run ID/log riêng, không nạp chồng.
- Đối chiếu theo khóa, chứng từ, đối tác, hạn và tài khoản hoàn tất trước ký.
- Chủ tài chính, trưởng kho, vận hành và ban chỉ đạo xác nhận theo trách nhiệm.
- Có phương án quay lui đủ thời gian, người trực và bằng chứng phục hồi.

## 20. Bài tập vận dụng CD-09 (chuyen-doi)

### Đề bài

Công ty CT09 dùng VND và giờ Việt Nam. Nguồn được chốt lúc **20:00 ngày 30/09/2026**; đích là môi trường thử có thể đặt lại. Các số tiền trong bảng là triệu VND.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 VND |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử gồm bên Nợ: phải thu 130, tồn kho 60, nguyên giá 120, tiền gửi 40; bên Có: hao mòn 30, phải trả 70, vốn 250. Tổng Nợ và Có đều là 350 triệu VND.

Lỗi ở R1: chuẩn hóa sai làm A-09 và B-09 cùng thành khóa 09, dẫn đến AR-01 map BP-B và AR-02 map BP-A. Tổng AR vẫn là 130 nhưng chênh lệch theo quy ước đích trừ nguồn là BP-A âm 30, BP-B dương 30.

Đồng hồ diễn tập: freeze 20:00–20:30; nạp 20:30–21:40; đối chiếu R1 21:40–22:10; từ 22:10 ước tính sửa và R2 mất 40 phút, xác minh mất 20 phút. Hạn hệ thống trở lại phục vụ là 00:00. Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng. Trong bản sao sau R2, thử thu 20 triệu cho AR-01; đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải được nhập đúng một lần sau khi mở lại.

**Yêu cầu:**

1. Xác định grain và các trường tồn kho cần chuyển cho ST-01. Trường nào có dữ liệu trong đề, trường nào chưa được cung cấp?
2. Tính quantity, unit value và total value của ST-01; nêu các đối soát cần thực hiện trước khi ký.
3. Tính tổng Nợ/Có và giải thích vì sao FA-01 có giá trị còn lại 90 nhưng GL ghi nguyên giá 120 và hao mòn 30.
4. Phân tích lỗi R1 theo từng đối tác; vì sao trial balance vẫn cân nhưng không được nghiệm thu?
5. Nêu các bước sửa mapping, reset/đảo và chạy R2 để mỗi source key chỉ có một dòng đích.
6. Tính số dư AR và tiền gửi sau giao dịch thử thu 20 triệu; giải thích vì sao giao dịch này không thuộc snapshot 20:00.
7. Tính thời điểm cuối để bắt đầu rollback và quyết định cho lượt R1.
8. Nêu điều kiện phê duyệt trong lần diễn tập độc lập tiếp theo và cách xử lý OFF-09.

### Gợi ý tự đối chiếu

**Tồn kho ST-01:** 100 chiếc × 600.000 VND = **60.000.000 VND (60 triệu)**. Khóa đích là PL1/K01/M01/L01. Đề không nêu riêng lot, serial hoặc expiry; không tự điền. Cần xác minh data dictionary và chính sách đích; nếu bắt buộc thì giữ exception cho đến khi có nguồn dữ liệu hợp lệ.

**Trial balance:** Nợ = 130 + 60 + 120 + 40 = **350 triệu**. Có = 30 + 70 + 250 = **350 triệu**. Giá trị còn lại tài sản = 120 − 30 = **90 triệu**; không cộng thêm 90 vào GL.

**R1:** BP-A nhận 50 thay vì 80 nên chênh lệch -30; BP-B nhận 80 thay vì 50 nên chênh lệch +30. Tổng chênh lệch bằng 0 nhưng khoản quá hạn AR-01 bị gán sai khách. Cần giữ log R1, sửa quy tắc khóa, reset/đảo hợp lệ rồi mới chạy R2; không nạp chồng.

**Sau thu thử:** AR-01 tại BP-A còn 60; AR-02 tại BP-B còn 50; tổng AR còn 110; tiền gửi tăng từ 40 lên 60. Đây là giao dịch thử sau R2, không thuộc snapshot 20:00 ngày 30/09.

**Rollback:** 45 + 15 + 15 = 75 phút; 00:00 trừ 75 phút = **22:45**. Trong lượt R1, R2 dự kiến chỉ xác nhận lúc 23:10 nên không còn đủ cửa sổ; trưởng vận hành báo rủi ro, chủ nghiệp vụ không ký R1, ban chỉ đạo hoãn và bắt đầu khôi phục trước hoặc tại 22:45.

**Diễn tập độc lập:** R2 đúng khóa và thử giao dịch hoàn tất trước 22:35. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều đạt. OFF-09 được nhập đúng một lần trên hệ thống được chọn sau khi mở lại; không cộng vào ảnh chốt 20:00.

## 21. Checklist trước khi nghiệm thu số dư tồn kho

- [ ] Đã xác định cut-off ngày, giờ, múi giờ, pháp nhân và phạm vi kho.
- [ ] Snapshot có run ID, nguồn, timestamp, bộ lọc và bằng chứng kiểm soát.
- [ ] Grain gồm các chiều bắt buộc: site, warehouse, location, material, status, owner và valuation.
- [ ] Lot, serial, expiry/retest date được chuyển khi áp dụng; không tự điền dữ liệu thiếu.
- [ ] Mapping kho/vị trí/material/UOM đã được owner xác nhận.
- [ ] Quantity và UOM conversion đúng; không có serial trùng hoặc lot/location mất.
- [ ] Trạng thái quality/blocked/consignment/in-transit được giữ đúng.
- [ ] Giá trị và valuation layer được bảo toàn theo phương pháp đích.
- [ ] Tổng inventory subledger đối chiếu với GL; chênh lệch có owner và bằng chứng.
- [ ] Opening balance tách khỏi historical transaction, open transaction và post-cutoff movement.
- [ ] Mỗi lượt nạp có log, control total, lỗi và cơ chế retry/reset/reversal.
- [ ] Không nạp chồng R1/R2; R1 được giữ log, R2 có kết quả riêng.
- [ ] Đối chiếu theo khóa, chứng từ, đối tác, hạn và tài khoản hoàn tất.
- [ ] Giao dịch thử sau R2 được loại khỏi số dư tại thời điểm chốt.
- [ ] Giao dịch ngoại tuyến được nhập đúng một lần sau khi mở lại.
- [ ] Trưởng tài chính, trưởng kho, trưởng vận hành và ban chỉ đạo ký theo trách nhiệm.
- [ ] Phương án rollback đủ thời gian, nhân sự, khả năng phục hồi và mốc quyết định cuối.

## Kết luận

Chuyển số dư tồn kho đầu kỳ đòi hỏi giữ đúng **số lượng, giá trị, vị trí, trạng thái, quyền sở hữu và các thuộc tính truy xuất như lô, serial, hạn dùng khi áp dụng**. Cần xác định grain trước khi mapping, chuẩn hóa UOM, nạp theo thứ tự phụ thuộc và đối chiếu sổ phụ với GL ở cùng phạm vi. Diễn tập CD-09 cho thấy một tổng số dư cân vẫn có thể chứa lỗi định danh nghiêm trọng; vì vậy phải kiểm tra theo khóa và chứng từ, giữ nhật ký từng lượt, không nạp chồng khi chạy lại và ra quyết định cutover theo cửa sổ rollback. Khi dữ liệu và bằng chứng được xác nhận bởi đúng owner, doanh nghiệp mới có cơ sở mở hệ thống và tiếp tục giao dịch an toàn.
