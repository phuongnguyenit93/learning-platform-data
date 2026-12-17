# Đối chiếu vật tư, địa điểm và nguồn cung với cấu trúc dữ liệu sản xuất PDS

## 1. Mục tiêu: PDS không chỉ là một bản sao BOM

Trong SAP PP/DS (*Production Planning and Detailed Scheduling*), một sản phẩm có nhu cầu tại một địa điểm chưa đủ để hệ thống lập được phương án sản xuất khả thi. Người lập kế hoạch còn phải chứng minh rằng **sản phẩm–địa điểm** đã được quản lý đúng, tồn tại **nguồn cung sản xuất nội bộ** có hiệu lực, **PDS (Production Data Structure)** chứa đúng đầu vào, đầu ra và hoạt động, các hoạt động tham chiếu tới **nguồn lực/công suất**, đồng thời vật tư đầu vào có đường cung ứng phù hợp. Nếu một mắt xích sai, hệ thống có thể chọn BOM cũ, đề xuất lệnh ở sai địa điểm, thiếu vật tư hoặc tạo lịch có vẻ hợp lệ nhưng không phù hợp thực tế máy.

Bài thuộc chương **Lập lịch chi tiết SAP PP/DS** của module `SAP_FUNCTIONAL`: cấu hình và kiểm chứng quy trình sản xuất, mua hàng, kho, chi phí và chứng từ liên phân hệ. Trọng tâm là **đối chiếu vật tư, địa điểm và nguồn cung với PDS**, không chỉ học thao tác bấm nút lập lịch.

Hoàn thành bài, người học có thể:

1. Phân biệt **material/product master**, **location-product**, **production version**, **BOM**, **routing/master recipe**, **PDS**, **resource**, **source of supply**, **stock/receipt** và **order**.
2. Truy nguyên vì sao một product-location có hoặc không có **PDS sản xuất nội bộ hợp lệ** theo ngày, cỡ lô, tổ chức và dữ liệu nguồn.
3. Xác minh **lượng/thành phần vật tư**, đầu vào/đầu ra và địa điểm cung ứng; không lẫn loại vật tư `G1` với **lô** `G-14`, `G-16`.
4. Kiểm tính phù hợp giữa PDS/resource với lịch hữu hạn trên **MX-01 ngày 22/06/2026**, bao gồm downtime, setup và lệnh đã cố định.
5. Đưa ra kết luận có bằng chứng khi gặp lỗi **source không hợp lệ, thiếu tồn, sai location, sai resource hoặc thiếu pegging/stock assignment**.
6. Thiết kế test case, xác định owner, ghi expected–actual và bảo toàn sự độc lập giữa các nhánh tình huống thực hành.

**Bối cảnh thực hành:** `nha-may` — tình huống **NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy**, nhà máy `NM01`, **tháng 06/2026, giờ Việt Nam**, mã và số liệu giả lập. Các nhánh lắp ráp, lập lịch hữu hạn, lắp ráp theo đơn bán và bảo trì được **kiểm riêng**. Bài chỉ dùng dữ liệu thuộc tình huống được giao; mọi giả định về tên production version, PDS ID, resource mapping hay SAP plant/location nếu chưa có trong đề đều phải được đánh dấu **giả định kiểm thử**, không trình bày là dữ liệu đã tồn tại trên SAP.

**Phạm vi sản phẩm SAP:** cách tạo/chuyển PDS, giao diện và tên ứng dụng phụ thuộc SAP S/4HANA embedded PP/DS, bản phát hành và landscape. Trong nhiều triển khai, PDS được tạo từ **production version liên kết BOM với routing/master recipe**; khả năng khác còn tùy loại quy trình và cấu hình. Không xem `PDS` là chứng từ tiêu hao thực tế hay suy rằng cứ có BOM là PDS sẽ tự động được tạo và được chọn đúng.

## 2. Mô hình dữ liệu phải nối được từ nhu cầu đến công suất

### 2.1. Các lớp đối tượng và câu hỏi chẩn đoán

| Đối tượng | Cần kiểm gì? | Lỗi dễ nhầm |
|---|---|---|
| **Product/material** | Mã vật tư, base UoM, procurement type, MRP/PP-DS relevance, hiệu lực và view nguồn | Hai mã nhìn giống nhau nhưng là hai vật tư khác |
| **Location** | Plant, MRP area/production location hoặc đối tượng location được tích hợp; organizational mapping | Nhãn `NM01` trong đề bị tự coi là khóa SAP plant đã xác minh |
| **Location-product** | Sản phẩm tại đúng địa điểm, tham số lập kế hoạch/nguồn cung và dữ liệu đồng bộ | Có product ở nơi khác, nhưng nơi phát sinh nhu cầu lại thiếu |
| **BOM** | Thành phần, số lượng cơ sở, UoM, valid-from/to, alternative, thay đổi kỹ thuật | Lấy BOM mới cho lệnh cũ đã được duyệt giữ phiên bản |
| **Routing/master recipe** | Operation/phase, duration, setup, work center/nguồn lực và thời hạn | Có BOM đúng nhưng hoạt động PDS không có resource phù hợp |
| **Production version** | Liên kết lựa chọn BOM và routing/recipe, hiệu lực, lot-size range, trạng thái | Có BOM B2 nhưng không có version sản xuất phù hợp để tạo/chọn PDS |
| **PDS** | Input/output products, product-locations, activity/resource, hiệu lực/lot size, thời gian, source reference | PDS sinh từ phiên bản khác hoặc chưa cập nhật sau đổi BOM |
| **Source of supply** | In-house PDS hay procurement/stock transfer/nguồn khác; hiệu lực và thứ tự lựa chọn | Có nguyên liệu ở đâu đó nhưng không có nguồn hợp lệ tới nơi cần |
| **Supply element** | Stock, planned order, production order, purchase order, receipt, transfer và availability date | Đánh đồng PDS là hàng tồn hoặc đơn hàng đã được xác nhận |
| **Resource/capacity** | Máy/nhóm máy, calendar, ca, downtime, finite capacity, setup dependency | Lịch đè lên bảo trì hoặc đặt hai lệnh cùng lúc |
| **Pegging/assignment** | Nhu cầu nào được nguồn cung nào đáp ứng; MTO/individual stock nếu áp dụng | Dùng tồn riêng của dòng đơn bán khác dù tổng kho còn hàng |

**Từ khóa:** PDS là **mô tả cách sản xuất** để PP/DS lập phương án; **stock/receipts** mới thể hiện nguồn hàng hiện có hoặc dự kiến. Có PDS hợp lệ **không đảm bảo đủ vật tư**, có tồn vật tư **không đảm bảo đủ công suất**, và một lịch khả thi về công suất **không tự chứng minh** order được phép dùng tồn gắn riêng cho đơn bán khác.

### 2.2. Chuỗi truy vết chuẩn

```mermaid
flowchart TD
  A[Nhu cầu: product + location + requirement date] --> B{Location-product phù hợp?}
  B -- Không --> B1[Kiểm master/integration/location mapping]
  B -- Có --> C{Có nguồn cung phù hợp?}
  C -- Mua/chuyển kho --> D[Kiểm procurement/stock-transfer source và lead time]
  C -- Sản xuất --> E[Production version: BOM + routing/recipe]
  E --> F[PDS hợp lệ theo ngày/cỡ lô/địa điểm]
  F --> G[Inputs theo BOM và nguồn vật tư đầu vào]
  F --> H[Activities, resources, lịch làm việc và setup]
  G --> I[Product-location receipts/stock/pegging]
  H --> J[Finite schedule + downtime]
  I --> K{Material feasibility}
  J --> L{Capacity feasibility}
  K --> M[Giải thích ngoại lệ và phương án xử lý]
  L --> M
  M --> N[Order/plan được duyệt + chứng cứ đối chiếu]
```

Trong sơ đồ, các nhánh **mua/chuyển kho** và **sản xuất nội bộ** có thể cùng tồn tại theo chính sách, nhưng không phải lúc nào chúng cũng dùng cùng một loại source master. Đối với **in-house production**, PDS là nguồn cung sản xuất; đối với **external procurement**, cần xem nguồn mua, vendor, thời gian mua và các đối tượng procurement thích hợp chứ **không tự tạo PDS** để thay chứng từ mua hàng.

## 3. Đọc bộ dữ liệu `nha-may` mà không tự điền những gì đề chưa cho

### 3.1. Nhánh phiên bản lắp ráp V6

| Yếu tố gốc | Dữ kiện tình huống | Ý nghĩa khi kiểm PDS |
|---|---|---|
| Nhà máy | `NM01` | Xác định location nghiệp vụ; khóa plant/location trong SAP cần truy master mapping |
| Sản phẩm đầu ra | Bộ `V6` | Product cần sản xuất, output PDS |
| BOM `B1` | Có hiệu lực **đến hết 14/06/2026** | Cấu trúc cũ cho lệnh được duyệt |
| BOM `B2` | **Từ 15/06/2026**, thay **2 vòng G1 bằng 2 vòng G2** | Cấu trúc cho lệnh mới, không tự đổi lệnh cũ |
| Phê duyệt thay đổi | `EC-06` ký **13/06** | Chứng cứ giữ `B1` cho `MO-06` |
| `MO-06` | Phát hành **14/06**, **100 bộ V6** | Lệnh đã có baseline B1 được duyệt |
| `MO-07` | Phát hành **15/06**, **10 bộ V6** | Lệnh đối chứng trong **bản sao** dùng B2 |
| `MO-06` theo B1 | **100 thân + 200 vòng G1** | Input requirement ban đầu |
| `MO-07` theo B2 | **10 thân + 20 vòng G2** | Input requirement của lệnh mới |
| Kho vật tư nhánh chính | Ban đầu **105 thân + 220 vòng G1**, không có giao dịch khác | Có thể tính available vật tư của **MO-06**, không suy tồn G2 |
| Làm lại `MO-06` | Ngày **16/06** cấp thêm **6 vòng G1** lô `G-16` | Actual issue do rework, **không phải** đổi BOM chuẩn từ 2 lên 2,06 |

**Ba phân biệt bắt buộc:**

1. `G1` và `G2` là **loại vòng** thuộc BOM; `G-14` và `G-16` là **lô vòng G1 được cấp** trong `MO-06`. Không map lô `G-16` thành material `G2`.
2. Đề cho ngày **phát hành lệnh** và ngày hiệu lực BOM, nhưng **không cho production version ID, ngày BOM explosion trong SAP, routing ID, PDS ID hoặc lot-size interval**. Khi kiểm một hệ thống thật phải thu thập các trường này, không mặc định ngày release tự quyết định duy nhất BOM/PDS.
3. `MO-07` dùng **bản sao kiểm chứng riêng**, **không cấp phát từ kho MO-06**; vì đề không cho tồn `G2`, không được kết luận `MO-07` đủ vật tư chỉ từ BOM đúng.

### 3.2. Nhánh nguồn lực và bảo trì — không tự nối sang MO-06

Tình huống riêng về lập lịch hữu hạn ngày **22/06/2026**:

| Đối tượng | Dữ kiện |
|---|---|
| Resource/máy | **`MX-01`** |
| Ca | **08:00–17:00**, giờ Việt Nam |
| Khoảng dừng bảo trì | **12:00–13:00** |
| Tính song song | **Không được chạy song song** |
| Lệnh **A** | Cần **4 giờ liên tục**, hạn **12:00** |
| Lệnh **B** | Cần **3 giờ liên tục**, hạn **17:00** |
| Changeover | **1 giờ liên tục** khi đổi sản phẩm |
| Tình huống gián đoạn độc lập | Dừng thêm **30 phút sau 13:00** |
| Lệnh gấp độc lập | **60 phút**, đề nghị chèn trước A đã cố định |

Nhánh bảo trì có thiết bị `EQ-01`, vị trí `FL-01`, mốc **2.000 giờ**, số đo từ **1.995** đến **2.001**. **Không có dữ kiện xác nhận `EQ-01` là chính `MX-01` trong cấu hình SAP**. Bài dùng khoảng dừng 12:00–13:00 của MX-01 đã cho; khi nối dữ liệu PM sang PP/DS, phải **kiểm ánh xạ thiết bị/vị trí bảo trì → resource/capacity** rồi mới kết luận một order PM tự động khóa được MX-01.

Lệnh A/B cũng **chưa được gán mã thành phẩm, BOM hoặc production version** trong đề. Không gán A/B là `MO-06`, `MO-07` hoặc V6 để lấp khoảng trống; ta kiểm **quan hệ resource/calendar/PDS activity** như một nhánh lập lịch độc lập.

## 4. Kiểm product-location: điểm xuất phát của source determination

### 4.1. Khóa truy vết và master readiness

Với mỗi nhu cầu sản xuất, hãy đọc theo bộ khóa:

```text
Requirement:
  Product            = V6
  Business factory   = NM01
  Requested quantity = 100 EA (MO-06) hoặc 10 EA (MO-07)
  Relevant date      = mốc lập kế hoạch/khóa chọn cấu trúc theo case
  Supply strategy    = in-house production (giả định đang xét)
  Pegging/stock type = cần xác minh trên đơn và cấu hình

Read from system, do not invent:
  SAP plant / location ID, MRP area, production version,
  BOM alternative/usage and explosion date, routing/recipe,
  PDS source/validity/lot size, component locations,
  resource mapping and capacity calendar
```

`NM01` là **mã nhà máy nghiệp vụ trong tình huống**; khi lập hồ sơ thực hiện, ghi khóa SAP plant/location mà hệ thống hiển thị. Nếu SAP không có location-product `V6` tại đúng location nhận nhu cầu, cần phân loại **lỗi master/integration** trước khi kết luận PDS không tạo được. Ngay cả khi product `V6` tồn tại toàn cục, điều đó chưa chứng minh có thể lập lịch ở NM01.

### 4.2. Ma trận product-location và nguồn phải xác minh

| Product hoặc vật tư | Location nghiệp vụ | Vai trò | Source/đầu vào cần có | Dữ kiện chưa được cung cấp |
|---|---|---|---|---|
| **V6** | `NM01` | Output sản xuất nội bộ | Production version/PDS đúng B1 hoặc B2 | PDS ID, lot-size validity, routing/resource |
| **Thân V6** | Kho cấp phát phục vụ `NM01` | Input cả B1 và B2 | Stock/receipt hoặc procurement source, valid availability date | Mã material SAP, component supply location |
| **Vòng G1** | Kho cấp phát phục vụ `NM01` | Input B1, rework của MO-06 | Ban đầu 220 vòng ở nhánh chính; lô `G-14`, `G-16` khi xuất | Có/không có stock riêng theo MRP area, procurement source tương lai |
| **Vòng G2** | Địa điểm cấp phát cho MO-07 trên **bản sao** | Input B2 | Nhu cầu 20 vòng cho MO-07; nguồn cung phải được tra | **Không có số tồn G2 hoặc ngày receipt** |
| **MX-01** | Địa điểm resource cần xác minh | Nguồn lực hoạt động PP/DS, **không phải stock location** | Ca, downtime, setup, capacity, activity assignment | PDS A/B, routing/work center mapping |
| **EQ-01 / FL-01** | Đối tượng EAM/PM | Thiết bị/vị trí bảo trì | Maintenance data, relation tới resource nếu có | **Quan hệ EQ-01 ↔ MX-01 chưa được chỉ định** |

Nói “vật tư nằm trong cùng nhà máy” chưa đủ: nếu component được quản lý ở location/MRP area khác, PP/DS cần đúng **supply location**, thời gian di chuyển/receipt và cơ chế procurement/stock transfer được cấu hình. Ngược lại, warehouse storage bin không nhất thiết là PP/DS planning location; phải hiểu tầng location SAP thực tế, không đồng nhất mọi khái niệm địa điểm.

### 4.3. Kiểm nguồn cung của thành phần

Với mỗi component:

1. Có **on-hand usable stock** tại location phù hợp không? Tồn đã cấp cho lệnh khác, quality inspection, blocked stock hay stock riêng có thể không khả dụng cho demand này.
2. Có **confirmed receipt** hoặc purchase/production/stock-transfer proposal với **availability date** đủ sớm không?
3. Nếu thiếu, nguồn cung là **mua**, **sản xuất nội bộ** hay **điều chuyển**? Validity, nhà cung cấp/nguồn, lead time và chính sách chọn source là gì?
4. Component quantity trong PDS có đúng **BOM theo key date**, base quantity, scrap/yield, UoM và effective component location không?
5. Nguồn này có **được pegging/assigned** cho demand đã chọn hay bị ràng buộc vào customer/project/stock segment khác?

Không được lấy **GR trong tương lai** làm on-hand hiện tại. Khi supplier/source chưa có dữ liệu trong tình huống (đặc biệt `G2`), kết luận đúng là **`SOURCE/AVAILABILITY_NOT_VERIFIED`**, kèm câu hỏi và owner cần kiểm.

## 5. Production version, BOM và routing đi vào PDS thế nào?

### 5.1. Chuỗi dữ liệu nguồn sản xuất nội bộ

Đối với in-house production, kiểm:

```text
Product V6 at location NM01 (SAP mapping phải xác minh)
    |
    +-- Production version có hiệu lực, lot-size phù hợp
          |
          +-- BOM alternative, component items, validity
          |
          +-- Routing / master recipe, operations/phases,
              work-center / capacity assignments
                  |
                  +-- PDS sau khi tạo/cập nhật và được chọn
                        - outputs
                        - inputs với quantity + location
                        - activities với duration + resource
                        - source validity / quantity interval
```

Trong tình huống, `B1` và `B2` là **mã BOM** đã được cho. Để mô tả hai đường sản xuất trong một bài lab, có thể gọi **“ứng viên version cho B1”** và **“ứng viên version cho B2”**; **không tự gán** chúng là các production version SAP đang tồn tại. Nếu muốn dùng nhãn trình diễn `PV-B1`/`PV-B2`, phải ghi rõ **mã giả định** và sau đó đối chiếu với ID thật trước khi chạy.

### 5.2. Bảng đối chiếu PDS theo key date và cỡ lô

| Assertion | Nhánh `MO-06` | Nhánh `MO-07` |
|---|---|---|
| Mục tiêu | V6 **100 bộ** | V6 **10 bộ** |
| Mốc lệnh trong đề | Release **14/06/2026** | Release **15/06/2026** |
| BOM đã được duyệt | **B1** theo `EC-06` | **B2** áp dụng từ 15/06 |
| Input thân | **100** | **10** |
| Input vòng | **200 G1** | **20 G2** |
| Product/location | V6 tại location của `NM01`, phải xác minh mapping | V6 tại location của `NM01` trong **bản sao** |
| Source nội bộ/PDS | PDS tương ứng cấu trúc **B1**, nếu source đã được thiết lập/được chọn hợp lệ | PDS tương ứng cấu trúc **B2**, nếu source đã được thiết lập/được chọn hợp lệ |
| Các điều kiện còn cần kiểm | Production version, BOM explosion date, lot-size, routing, PDS validity, component location | Cùng các điều kiện đó; thêm **G2 supply** |
| Tác động dữ liệu hiện hữu | **Không** đổi lệnh cũ sang B2 chỉ do ngày thay đổi BOM | **Không** lấy stock của MO-06 để hoàn thành MO-07 |

**Thận trọng về ngày:** tình huống xác nhận `MO-06` **giữ B1** theo phê duyệt, chứ không tuyên bố release date là tham số duy nhất mà SAP dùng để nổ BOM hoặc chọn PDS. Với hệ thống thực tế, kiểm **explosion date, basic start date, production version selection, change number và trạng thái lệnh**. Nếu PDS hiện tại hiển thị B2 cho `MO-06` nhưng lệnh đã chốt B1, phải phân biệt **PDS source mới** với **components thực tế đã được lưu trong production order cũ**; không tự sửa hoặc regenerate lệnh đã phát hành.

### 5.3. Khác nhau giữa “PDS có” và “PDS được sử dụng”

Một PDS còn được nhìn thấy trong danh sách source không có nghĩa planning engine chọn nó cho demand cụ thể. Cần kiểm:

- **Validity interval:** ngày planning/sourcing thực sự nằm trong hiệu lực nào?
- **Lot-size interval:** order 100 bộ hoặc 10 bộ có nằm trong khoảng áp dụng không?
- **Location:** output location của PDS có phù hợp product-location nhu cầu?
- **Selection priority/production version/source determination:** có source khác cạnh tranh hoặc đã được cố định?
- **Activity/resource:** PDS có capacity requirements và operation times dùng được trên resource tương ứng?
- **Component validity:** quantities, scrap, effectivity, substitute materials và unit conversions có đúng?
- **Integration/synchronization:** sau đổi master data, PDS đã được tạo lại/cập nhật và test đúng bản chưa?

**Không chữa việc sai nguồn cung bằng cách sửa tay một planned order rồi kết luận master đã đúng.** Planned order có thể được chỉnh trong phạm vi cấp phép, nhưng test nguồn phải quay về product-location + effective PDS selection để ngăn lỗi tái diễn cho các order mới.

## 6. Kiểm lượng vật tư của `MO-06` và bản sao `MO-07`

### 6.1. Nhu cầu chuẩn và lượng cấp phát thực tế của MO-06

Theo BOM B1:

```text
100 bộ V6 × 1 thân/bộ   = 100 thân
100 bộ V6 × 2 vòng G1   = 200 vòng G1

Stock ban đầu:
  Thân = 105
  Vòng G1 = 220

Stock sau cấp phát ban đầu 14/06:
  Thân = 105 - 100 = 5
  Vòng G1 = 220 - 200 = 20
```

Ngày **16/06**, **6 bộ cần làm lại**, mỗi bộ thay **1 vòng G1** và đã cấp thêm **6 vòng** từ lô `G-16`. Vì vậy:

```text
Total G1 issued for MO-06 = 200 + 6 = 206 vòng
G1 remaining             = 220 - 206 = 14 vòng
Thân remaining           = 105 - 100 = 5 thân
```

Phân bổ 206 vòng theo trạng thái cuối trong dữ kiện:

| Nơi sử dụng/kết quả | Vòng G1 |
|---|---:|
| 95 bộ tốt, mỗi bộ giữ 2 vòng | **190** |
| 5 bộ phế | **10** |
| Vòng tháo bỏ khi làm lại | **6** |
| **Tổng xuất** | **206** |

Kết thúc `MO-06` có **95 bộ tốt**, **5 bộ phế**, **WIP bằng 0**, **65 bộ tồn thành phẩm** sau khi xuất **30 bộ** cho `KH-06` theo `PX-06`. Những số này là **kết quả thực tế** của nhánh lắp ráp; **PDS B1 chỉ mô tả đầu vào/quy trình dự kiến**, không tự sinh ra số sản phẩm tốt/phế, issue 6 vòng làm lại hay chứng từ FI. Để đối chiếu thực tế cần production order confirmations, GI/GR material documents, QM status và CO/FI postings theo thiết kế.

**Một lỗi thường gặp:** vì đã xuất 206 vòng nên đổi định mức của PDS từ **2 G1/bộ** thành **2,06 G1/bộ**. Trong case này **6 vòng là thay thế do rework thực tế**, không phải BOM chuẩn được duyệt. Muốn đổi định mức phải có change/engineering approval riêng, không suy từ một lần actual consumption.

### 6.2. MO-07 trên bản sao và tính giới hạn nguồn

`MO-07` phát hành **15/06** cho **10 bộ V6**, dùng B2:

```text
10 bộ × 1 thân       = 10 thân
10 bộ × 2 vòng G2    = 20 vòng G2
```

**Không dùng số dư 5 thân của MO-06 để kết luận MO-07 thiếu 5 thân**: đề quy định MO-07 là **bản sao kiểm tra phiên bản**, không cấp phát từ kho MO-06. Đồng thời **không được kết luận đã đủ 20 G2**: chưa có số tồn G2, receipt, procurement source hoặc ngày sẵn sàng. Kết quả kiểm source đúng phải ghi:

```text
Structure / BOM for MO-07: B2 = PASS theo case
Required components: 10 thân + 20 G2 = KNOWN
Location and actual SAP PDS/production version: PENDING VERIFICATION
Available G2 and source/receipt date: UNKNOWN
Material feasibility for MO-07: NOT PROVEN
```

Nếu người học muốn chạy mô phỏng, phải **khởi tạo riêng** tồn và supply của bản sao (với giả định được ghi rõ), không ngầm tái sử dụng nguồn từ nhánh chính.

### 6.3. Nhánh thiếu vòng G1 độc lập

Một **bản sao thử thiếu vật tư** của `MO-06` có **190 vòng G1 khi phát hành**, các dữ kiện khác giữ như case lắp ráp; không cộng tình huống này với kho ban đầu 220 vòng của nhánh chính.

| Mốc | Nhu cầu G1 | Khả dụng/trước bổ sung | Thiếu |
|---|---:|---:|---:|
| Phát hành theo B1: 100 bộ × 2 | **200** | **190** | **10** |
| Toàn vòng cần cấp sau rework 6 vòng | **206** | **190** | **16** |
| Bổ sung có kiểm soát | **+16** | **206** | **0** |
| Tồn vòng G1 cuối bản sao sau 206 issued | | | **0** |

Điểm kiểm PP/DS là **time-phased availability và source of supply** của **16 vòng bổ sung**: có receipt hợp lệ trước thời điểm cần cấp hay chưa, nguồn mua/điều chuyển đã được duyệt chưa, có lead time không? Con số **“bổ sung 16 vòng”** là dữ kiện đáp án tình huống, **không tự chứng minh** SAP đã tạo Purchase Order hay hàng đã về đúng ngày. Khi thiếu confirmed receipt phải giữ **shortage alert/pending**, không nhấn *firm* lịch chỉ vì đã nhập yêu cầu mua.

## 7. Nguồn cung sản xuất và nguồn cung mua không thay thế nhau

### 7.1. So sánh source type theo nhu cầu

| Nhu cầu | Source khả dĩ | Đối tượng phải có | Không nên kết luận |
|---|---|---|---|
| Sản xuất **V6** ở NM01 | **In-house production** | Production version/PDS, inputs, activities/resources | “Có BOM là chắc chắn có PDS hợp lệ” |
| Bổ sung **G1** thiếu trong bản sao | External procurement, sản xuất G1 hoặc stock transfer tùy thiết kế | Procurement/production source có hiệu lực, lead time, receipts | “Thiếu 16 là tự động có PO đã giao” |
| Cấp **G2** cho MO-07 | Stock/receipt và source tương ứng nếu chưa có tồn | Product-location, source, availability quantity/date | “G2 tồn đủ vì G1 tồn từng đủ” |
| Dịch chuyển vật tư giữa địa điểm | Stock transfer / distribution path nếu được cấu hình | Location pair, lead time, receipt, stock eligibility | “Chỉ cần một location có stock là mọi nơi dùng được” |
| Phân bổ hàng cho đơn bán có stock riêng | Demand–supply assignment/pegging, MTO controls | Sales order/item, stock segment, production order link | “Tổng kho còn hàng nên được giao cho đơn khác” |

Nếu **cùng một vật tư có nhiều nguồn**, kiểm **source determination** theo ngày, lot size, priority/quota hoặc chiến lược được duyệt. Nếu dùng alternative PDS, phải xác nhận alternative tương ứng routing/BOM/resource và hoạt động khác nhau ra sao; không gộp hai source chỉ vì cùng output product.

### 7.2. Minh họa bản ghi kiểm source, không phải màn hình mặc định của SAP

```yaml
practiceContext: nha-may
businessFactory: NM01
outputProduct: V6
order: MO-06
quantityEA: 100
selectedBOM: B1
reason: EC-06 approved on 2026-06-13
orderReleasedOn: 2026-06-14
componentBaseline:
  bodyEA: 100
  G1_EA: 200
  G2_EA: 0
actualReworkIssue:
  additionalG1_EA: 6
sapFieldsToVerify:
  - actualPlantLocationKey
  - productionVersionAndValidity
  - bomExplosionKeyDate
  - pdsIdAndEffectiveSource
  - componentSupplyLocations
  - routingAndResourceMapping
status: PENDING_SYSTEM_EVIDENCE
```

Mẫu YAML trên để luyện **traceability**. Các trường source SAP cần xác minh đã đặt dưới `sapFieldsToVerify` thay vì **bịa** các giá trị có sẵn trong tình huống. Chỉ ghi `PASS` khi có bằng chứng từ hệ thống/fixture thực sự chạy.

## 8. Kiểm resource/capacity của PDS bằng lịch hữu hạn trên MX-01

### 8.1. Bài toán hữu hạn ngày 22/06/2026

Resource `MX-01` có ca **08:00–17:00**, bảo trì **12:00–13:00**, không xử lý hai lệnh đồng thời. Tổng thời gian ca **9 giờ**, downtime **1 giờ**, còn **8 giờ công suất hữu dụng**. Hai lệnh cộng thời lượng xử lý **4 + 3 = 7 giờ**, thêm một **setup đổi sản phẩm 1 giờ liên tục**, nên tổng cần **8 giờ**.

Lịch đã được tình huống cho là khả thi:

| Khoảng giờ Việt Nam, 22/06 | Trạng thái MX-01 | Công suất chiếm dụng |
|---|---|---:|
| **08:00–12:00** | Lệnh **A** chạy liên tục, hoàn thành đúng hạn 12:00 | 4 giờ |
| **12:00–13:00** | **Dừng bảo trì**, không được chạy lệnh hoặc chèn setup | 0 giờ sản xuất |
| **13:00–14:00** | **Đổi sản phẩm**, 1 giờ liên tục | 1 giờ |
| **14:00–17:00** | Lệnh **B** chạy liên tục, hoàn thành đúng hạn 17:00 | 3 giờ |
| **Tổng** | 4 + 1 + 3 | **8 giờ khả dụng** |

```text
22/06/2026 (giờ Việt Nam)     08    09    10    11    12    13    14    15    16    17
MX-01                         |---- A: 4h ---------| MNT | SET |------ B: 3h --------|
                              08:00              12:00 13:00 14:00                  17:00
```

**Hai lớp dữ liệu để kiểm:** PDS/routing hoặc setup matrix phải mô tả hoạt động/công suất tương ứng, còn **calendar và resource downtime** phải làm hệ thống loại khoảng 12:00–13:00 khỏi thời gian có thể chạy. Nếu chỉ vẽ chart bằng tay mà PDS activity vẫn không tham chiếu đúng `MX-01`, không thể nói PP/DS đã lập lịch hữu hạn trên chính máy đó.

### 8.2. Vì sao đảo A/B không đạt?

Nếu đặt **B trước** trong ca:

```text
B 08:00–11:00 (3h)
Setup 11:00–12:00 (1h)
Maintenance 12:00–13:00
A 13:00–17:00 (4h)
```

B hoàn thành sớm, nhưng **A trễ hạn 12:00 tới 17:00**, nên không đạt các due dates. Việc tất cả hoạt động vừa đủ 8 giờ không đồng nghĩa thứ tự nào cũng đáp ứng cam kết giao. Các thời gian setup có thể phụ thuộc **trình tự sản phẩm, setup group/state và matrix** trong SAP; bài này **đã cho 1 giờ đổi sản phẩm** để lập lịch và không tự giả định matrix thật.

### 8.3. Hai ngoại lệ độc lập

**Ngoại lệ T1 — dừng thêm 30 phút sau 13:00:** theo đề, `B` sẽ hoàn thành sớm nhất **17:30** nếu tăng ca đến 17:30 được **phê duyệt**. Nếu không được duyệt tăng ca, **chuyển B sang ca khả dụng tiếp theo và báo lại ngày giao**, không tự cho máy chạy quá 17:00. Trong hệ thống thực, kiểm thời điểm downtime bổ sung, tính liên tục của setup/operation, available capacity, overtime calendar, reoptimization và alert trễ hạn. Mốc **17:30 là kết quả của dữ kiện bài**, không là quy tắc chung cho mọi breakdown.

**Ngoại lệ T2 — A đã cố định, chèn lệnh gấp 60 phút vào 08:00–12:00:** **không hợp lệ** vì A chiếm trọn 4 giờ và không thể preempt/split theo giả định. Lịch hiện tại đã dùng hết **8 giờ khả dụng**; không thể vừa giữ mọi due date, A fixed và capacity không đổi mà chèn thêm một giờ. Hành động phù hợp là **xin thêm capacity hoặc thương lượng lại hạn**, xem alternative resource/source **chỉ khi chúng thật sự tồn tại và được phê duyệt**. Không bịa một ca đêm hay máy dự phòng.

### 8.4. Kiểm PDS đối với A/B

Tình huống chỉ xác định lệnh A/B có processing times trên MX-01; **chưa cho material output, routing ID hoặc PDS ID của chúng**. Trong SAP, xác minh:

1. Order A/B có được liên kết tới source PDS và đúng **resource `MX-01`** không?
2. Duration 4h/3h đến từ operation formula, base quantity, setup/processing time và unit conversion nào?
3. Resource có finite scheduling, capacity = một chuỗi chạy không song song, ca và downtime 12:00–13:00 không?
4. Setup 1h được biểu diễn trong dữ liệu nào, có tính lại đúng khi đổi sequence không?
5. Firming status của A có ngăn việc tự ý kéo/chen thao tác không?
6. Nếu resource không có capacity hoặc PDS thiếu activity, optimizer có thể tạo lịch biểu nào và cảnh báo nào? **Đọc actual alerts**, không giả định solver luôn báo cùng một mã lỗi.

**Kết luận kiểm thử:** bảng lịch đúng là **expected**; chỉ gắn `ACTUAL_PASS` khi chạy PP/DS và truy được order/operation/resource/capacity, lịch làm việc và exception log tương ứng.

## 9. Bảo trì từ EAM/PM: phân biệt thiết bị với nguồn lực lập lịch

Trong nhánh bảo trì:

- Thiết bị **`EQ-01`** tại vị trí **`FL-01`** có mốc bảo dưỡng **2.000 giờ**.
- Số đo trước đó **1.995**; **2.001 giờ** được đo lúc **16:00 ngày 21/06**, nhưng **nhập bù vào SAP lúc 08:00 ngày 22/06**.
- Lượt kiểm cuối **21/06** chỉ thấy **1.995**, lượt kiểm **08:15 ngày 22/06** thấy đã tới hạn.
- Việc bảo trì được bố trí trong khoảng dừng **12:00–13:00 ngày 22/06** đã duyệt. Dữ liệu có thông báo `BT-22` và lệnh `PM-22`.

Đối với **PDS/source-location-resource**, kiểm ba quan hệ **khác nhau**:

| Quan hệ | Cách chứng minh | Điều không được suy |
|---|---|---|
| `EQ-01` ↔ `FL-01` | Equipment/location master và order PM | `FL-01` đương nhiên là SAP PP/DS location |
| `EQ-01` ↔ `MX-01` | Ánh xạ thiết bị công nghệ tới machine/work center/resource được doanh nghiệp thiết lập | Cùng tồn tại trong đề nghĩa là cùng một mã hệ thống |
| PM downtime ↔ PP/DS capacity | Capacity calendar/downtime event trên **đúng `MX-01`**, thời gian 12–13, bằng chứng đồng bộ hoặc nhập có kiểm soát | PM order release tự động làm tất cả operation của PDS bị chặn |

Nếu phép đo **2.001** đã xảy ra 21/06 nhưng SAP chỉ nhận 22/06, cần phân biệt **measurement timestamp, posting/entry timestamp và thời điểm thuật toán kiểm ngưỡng**; sau đó xác nhận downtime thực sự có hiệu lực trong lịch PP/DS. Mốc kiểm cuối ngày 21/06 chưa thấy vượt ngưỡng là đúng với **dữ liệu đã ghi nhận khi đó**, không phải bằng chứng rằng máy chưa đo được 2.001 giờ.

Trong bài toán hữu hạn, **12:00–13:00 đã là downtime được cho**, nên lịch A/setup/B **không cần chờ suy diễn EQ-01=MX-01** để tính; nhưng khi mô tả luồng tích hợp production–maintenance trong SAP thật, nếu **mapping chưa có**, phải ghi `LINKAGE_NOT_VERIFIED`, giao owner PM/PP kiểm và **không khẳng định tự động block capacity**.

## 10. Source và pegging cho lắp ráp theo đơn bán — nhánh độc lập

Để luyện thêm điều kiện **nguồn cung đúng đối tượng nhận**, tình huống có **SO-M6** của `KH-M` với **hai dòng/lệnh độc lập**. Không trộn các vật tư, số lượng và stock của chúng với `MO-06` hay lịch A/B trên MX-01.

| Dòng đơn bán | Lệnh tương ứng | Quantity | Hạn giao khách đề nghị | Ràng buộc vật tư/stock |
|---|---|---:|---|---|
| **10** | **`MO-M10`** | **10 bộ** | Khách yêu cầu đẩy lên **24/06** từ **26/06** | Thêm **1 linh kiện X/bộ**; cần 10 X, hiện có 6, 4 còn lại về **25/06** |
| **20** | **`MO-M20`** | **5 bộ** | Giao **25/06** | Đủ 5 bộ từ **23/06**, là **tồn riêng của dòng 20** |

Kế hoạch được hai bên chấp thuận:

```text
SO-M6 / item 10 / MO-M10:
  24/06: giao 6 bộ (6 X khả dụng)
  25/06: giao 4 bộ (4 X về 25/06)
  Tổng 10 bộ; còn phải giao 0

SO-M6 / item 20 / MO-M20:
  Đủ 5 bộ từ 23/06
  25/06: giao toàn bộ 5 bộ
  Không chuyển 4 bộ dòng 20 sang dòng 10
```

**Với PP/DS**, làm rõ:

1. Đơn bán dòng 10 tạo demand/sales order assignment nào; sản phẩm và **location** của nhu cầu là gì?
2. Production order `MO-M10` hoặc planned order có **nguồn sản xuất** được chọn (PDS hoặc process source theo thiết kế) và components **X** đúng hiệu lực không?
3. **6 X có sẵn** và **4 X receipt ngày 25/06** có được đưa vào available-to-promise/material feasibility **đúng ngày**? Đề không cho supplier hoặc nguồn mua cụ thể của X.
4. Stock của `MO-M20` có đúng **sales-order-specific stock/special stock segment hoặc assignment** cần giữ riêng trong tenant không? Không được thay 4 bộ của item 20 cho item 10 chỉ để phủ thiếu supply.
5. Sau điều chỉnh lịch, pegging/order link và outbound deliveries có đúng customer/item, quantity và ngày được chấp thuận không?

**Giới hạn:** trong SAP, pegging (*dynamic/fixed*) của PP/DS và quản lý **sales-order stock** không phải là cùng một cơ chế; thứ bảo đảm không giao nhầm cho đơn khác có thể phụ thuộc **MTO strategy, account assignment, special stock, ATP, warehouse và delivery controls**. Không suy chỉ có dynamic pegging là đủ để áp ràng buộc pháp lý/kế toán về tồn riêng.

Đối chiếu tài chính thuộc nhánh O2C/MTO, **không cộng vào chi phí MO-06**. Theo dữ kiện, hết 25/06:

| Dòng | Doanh thu (đồng) | Giá vốn (đồng) | Lãi gộp (đồng) |
|---|---:|---:|---:|
| `SO-M6/10` | **1.500.000** | **1.000.000** | **500.000** |
| `SO-M6/20` | **700.000** | **400.000** | **300.000** |
| **Tổng** | **2.200.000** | **1.400.000** | **800.000** |

Các số O2C này chỉ dùng để kiểm **đúng dòng đơn và luồng chứng từ sau khi lập lịch**, không thể hiện PDS tự hạch toán doanh thu hoặc giá vốn. Theo nhánh dòng 10, giá vốn cuối **100.000 đồng/bộ** đã gồm X, nên không cộng lại chi phí X lần hai.

## 11. Quy trình kiểm chứng PDS trong SAP Functional

### 11.1. Từ điều kiện đầu vào đến kết luận có thể tái hiện

| Bước | Người kiểm cần làm | Evidence cần lưu |
|---|---|---|
| **1. Chốt requirement** | Xác định product, lượng, **ngày/kỳ**, location, demand key, source type, phân hệ | Requirement/test case ID; scenario độc lập |
| **2. Kiểm master location-product** | Xác nhận SAP plant/location/MRP area, product, UoM, trạng thái PP/DS | Product/location selection, master snapshot |
| **3. Kiểm nguồn sản xuất** | Xác định BOM/production version/routing; hiệu lực, lot size, procurement type | BOM B1/B2, `EC-06`, version ID thật (nếu có) |
| **4. Kiểm PDS** | Đọc PDS được tạo và được **chọn**, input/output/activities/locations/resources | PDS details, reference master, source selection log |
| **5. Kiểm nguồn vật tư đầu vào** | Availability theo **thời điểm**, UoM, stock status, receipt, component location, procurement source | Stock/receipts, shortages, pegging view |
| **6. Kiểm công suất hữu hạn** | Resource, operation duration, setup, shift, downtime, firming, due date | Detailed scheduling board/log; Gantt/time table |
| **7. Kiểm lệnh và chứng từ thực** | Planned vs production order, material issue, GR, quality, FI/CO khi có | Order/component list, GI/GR docs, confirmations |
| **8. Chốt sai lệch và quyền xử lý** | Root cause, owner, transport/master-data change, retest/regression | Defect ID, before/after, approval |

Nếu không có quyền mở ứng dụng PP/DS, có thể **thiết kế test và tính expected từ tình huống**, nhưng đánh dấu `NOT_EXECUTED` cho quan sát PDS/optimizer. Không tạo giả PDS ID hay ảnh screenshot để lấp khoảng trống. Nếu chỉ được phép xem, không sửa production version, chạy replan, firm/unfirm hoặc reschedule order có ảnh hưởng trong PRD.

### 11.2. Một test record gợi ý

```text
Test ID: PDS-NM06-01
Context: nha-may / NM01 / June 2026 / Asia/Ho_Chi_Minh
Scenario: MO-06, V6, 100 EA, BOM B1 per EC-06
Expected inputs: 100 thân, 200 vòng G1; 0 vòng G2
Reference branch: MO-07 on separate copy, 10 V6, B2,
                  10 thân + 20 G2, G2 availability UNKNOWN

Mandatory SAP fields to inspect:
  - system/client, plant/location-product keys
  - production version, validity, lot-size interval
  - BOM alternative and explosion key date
  - routing/recipe, PDS source and selected ID
  - input material locations and component quantities
  - resource/work center and scheduling parameters

Actual: [capture only after authorized system execution]
Result: PENDING_SYSTEM_EVIDENCE
```

Một test riêng về finite scheduling:

```text
Test ID: PDS-MX01-02
Date: 2026-06-22 (Vietnam local time)
Resource: MX-01, finite, no parallel
Calendar: 08:00-17:00; downtime 12:00-13:00
Orders: A=4h due12:00; B=3h due17:00
Setup: 1h continuous
Expected: A08-12; SETUP13-14; B14-17
Actual: [resource operation/time log, if executed]
Result: PENDING_SYSTEM_EVIDENCE
```

**Không coi mô tả expected đã được tính đúng là test SAP Passed** khi chưa kiểm master/actual source và lịch engine trên môi trường có quyền.

## 12. Bảng chẩn đoán sai lệch theo vị trí phát sinh

Các ca dưới đây là **nhánh độc lập** từ dữ liệu chuẩn `nha-may`. Không cộng lỗi hay tồn kho giữa các ca.

| Triệu chứng | Bước phân biệt nguyên nhân | Owner phù hợp | Kết luận nếu chưa đủ dữ liệu |
|---|---|---|---|
| `MO-06` bị nổ `G2` dù được duyệt `B1` | Key date, EC-06, order saved components, production version và PDS source selection | PP master-data + Engineering + PP/DS | `BOM_OR_PDS_VERSION_MISMATCH` sau khi có chứng cứ |
| `MO-07` đúng B2 nhưng không thể xác nhận 20 G2 | Stock/receipt, location, source và available date của G2 | MM planning + Procurement + PP/DS | `MATERIAL_AVAILABILITY_UNKNOWN` nếu chưa có dữ liệu nguồn |
| Tổng PDS cho `MO-06` xuất 206 vòng như định mức ban đầu | Phân biệt BOM baseline 200 với rework issue 6 từ G-16 | PP execution + MM + CO | Actual GI khác PDS định mức không nhất thiết là master defect |
| Có 16 G1 bổ sung trong bản sao nhưng delivery muộn | Procurement source/receipt date, pegging, rescheduling alert | MM/Procurement + PP/DS | Chưa có bằng chứng khả dụng đúng ngày |
| Lịch chèn B đè lên 12:00–13:00 | Resource calendar, downtime, finite status | PP/DS + Capacity planner | `CAPACITY_CALENDAR_MISMATCH` nếu resource log xác nhận |
| Lệnh A bị kéo khỏi 08:00 dù đã cố định | Firming status, rescheduling heuristic, constraints | PP/DS | Kiểm actual lock/firming rồi mới báo defect |
| Có PM order `PM-22` nhưng MX-01 không block | Link EQ-01/FL-01 ↔ MX-01, integration/down-event | PM + PP/DS + Basis | `RESOURCE_PM_LINK_NOT_VERIFIED` khi thiếu mapping |
| SO-M6 item 10 lấy 4 bộ từ stock item 20 | Special stock/MTO strategy, demand assignment, delivery check | SD + PP + MM + WM | Phải chặn theo rule riêng đã cho |
| Có PDS nhưng planned order báo source invalid | Version validity/lot size, locations, PDS generation, resource refs | PP/DS + PP master | Kiểm selection details, không xóa/recreate bừa |
| Source-location đúng nhưng FI/CO sau GR sai | GI/GR movement, valuation, account determination, order cost | MM + PP + FI/CO | PDS không thay thế kiểm hạch toán |

### 12.1. Khi nào nên sửa dữ liệu nào?

**Sửa BOM/production version** khi yêu cầu kỹ thuật đã duyệt hoặc version mapping thực sự sai; phải đánh giá hiệu lực và tác động lên planned/production orders đã có. **Tạo lại/cập nhật PDS** khi dữ liệu nguồn đã thay đổi nhưng PDS chưa đồng bộ; chỉ thực hiện theo cơ chế và quyền của hệ thống, rồi regression các source khác. **Bổ sung nguồn cung** khi thiếu stock/receipt hợp lệ; không thay định mức để che thiếu hàng. **Sửa resource/calendar** khi downtime/ca/firming chưa được mô hình đúng; không bịa thêm capacity. **Điều chỉnh assignment/pegging** chỉ khi chiến lược tồn, đơn bán và authorizations cho phép, không vượt special stock segment.

## 13. Bài tập thực hành

**Ngữ cảnh duy nhất:** `nha-may`, NM01, 06/2026, giờ Việt Nam. Chỉ sử dụng các dữ kiện đã nêu tại các mục liên quan; **MO-06 chính, MO-07 bản sao, bản sao thiếu G1, lịch MX-01 và SO-M6 là các nhánh độc lập**. Nếu bạn bổ sung giả định ngoài đề, phải ghi **ASSUMPTION** rồi kiểm xem nó có ảnh hưởng kết luận hay không.

### Bài 1 — Ma trận vật tư và cấu trúc PDS

1. Lập ma trận cho `MO-06` và `MO-07`: output product/location, effective BOM, quantity, body/G1/G2 requirements, production version/PDS fields cần kiểm.
2. Vì sao **không được** dùng cấu trúc B2 mới để tự sửa components của `MO-06` đã giữ B1 theo `EC-06`?
3. Nêu ít nhất **năm** điều kiện ngoài BOM phải đúng để khẳng định một PDS được chọn cho product-location demand.
4. Với `MO-07`, ghi chính xác điều gì **biết được** và điều gì **chưa thể kết luận** về supply.

### Bài 2 — Tính tồn và tìm nguồn vật tư

1. Tính vật tư còn lại sau cấp phát ban đầu `MO-06`; rồi sau cấp thêm **6 vòng G1** ngày 16/06.
2. Chứng minh 206 vòng đã xuất được phân loại đúng giữa hàng tốt, hàng phế và vòng tháo bỏ.
3. Với **bản sao chỉ có 190 G1**, tính thiếu theo BOM ban đầu và tổng thiếu sau rework; nêu thông tin cần kiểm từ Procurement để biết bổ sung có kịp kế hoạch hay không.
4. Giải thích vì sao issue do rework không tự đổi PDS định mức.

### Bài 3 — Lập lịch hữu hạn MX-01

1. Tính công suất khả dụng ngày 22/06 và tổng thời gian A+B+setup; lập lịch đạt cả hai due dates.
2. Đảo thứ tự B trước A: lập các time slots và xác định lệnh trễ.
3. Nếu dừng thêm 30 phút sau 13:00, tính kết quả B theo dữ kiện khi **có** và **không có** tăng ca được duyệt.
4. Nếu A đã cố định, có thể chèn lệnh gấp 60 phút vào 08:00–12:00 không? Nêu lựa chọn hợp lệ.
5. Liệt kê các master/PPDS resource fields cần kiểm để chứng minh lịch expected chạy trên hệ thống.

### Bài 4 — Bảo trì và ánh xạ resource

1. Phân biệt giờ đo **2.001 lúc 16:00 ngày 21/06** với giờ nhập SAP **08:00 ngày 22/06** và giờ kiểm **08:15 ngày 22/06**.
2. Có thể khẳng định `EQ-01` = `MX-01` chỉ dựa trên mã trong đề không? Cần bằng chứng nào?
3. Nếu PM order `PM-22` đã release nhưng PP/DS vẫn để máy chạy 12:00–13:00, bạn kiểm ba lớp nào trước khi đề xuất correction?

### Bài 5 — MTO và pegging đúng đơn

1. Xác định quantity và ngày giao được chấp thuận cho `SO-M6` item 10 và 20, chỉ ra nguồn X còn thiếu.
2. Vì sao 4 bộ của item 20 không thể được chuyển để giao item 10 ngày 24/06?
3. Nêu bằng chứng tại **product-location, PDS/supply, stock segment/pegging, sales order item và delivery** để kiểm nguyên tắc riêng đơn.
4. Tính doanh thu, giá vốn, lãi gộp tổng hai dòng ở 25/06 theo đề; giải thích vì sao không được cộng những số này vào `MO-06`.

### Bài 6 — Defect và quyết định nghiệm thu

Đội test chỉ có ảnh BOM B2 và một schedule board cho thấy **B chạy từ 12:30–15:30 trên MX-01**, nhưng không có PDS ID, resource calendar hoặc log downtime. Người triển khai đề xuất đánh dấu **PASS** vì “máy đã chạy đủ ba giờ”.

Hãy xác định ít nhất **bốn bằng chứng còn thiếu**, **kết quả test nên ghi**, mức độ ảnh hưởng có thể có, owner và hành động trước khi chấp nhận. Tách rõ lỗi BOM/PDS (nếu có) với lỗi resource downtime.

## 14. Đáp án và tiêu chí tự đối chiếu

<details>
<summary>Mở đáp án sau khi tự giải từng nhánh</summary>

### Bài 1

- `MO-06`: V6 **100 bộ** tại nhà máy NM01; **B1**, phê duyệt `EC-06` ký 13/06; cần **100 thân + 200 G1**, không có G2 theo BOM B1. `MO-07`: **10 bộ**, **B2** từ 15/06; cần **10 thân + 20 G2**, là bản sao độc lập.
- PDS source phải kiểm **SAP location-product, production version, BOM explosion date/validity, lot-size range, routing/recipe, resource mapping, PDS generation/currentness và source selection**. Không thay bản đã duyệt của lệnh cũ chỉ vì master BOM đã có version mới.
- Với MO-07, **biết nhu cầu 20 G2**, **không biết tồn/receipt của G2**; vì vậy chưa kết luận material feasibility.

### Bài 2

| Điểm kiểm | Thân còn | G1 còn |
|---|---:|---:|
| Ban đầu nhánh chính | **105** | **220** |
| Sau cấp 100 thân + 200 G1 | **5** | **20** |
| Sau cấp thêm 6 G1 do rework | **5** | **14** |

Tổng G1 xuất **206 = 190 trên 95 sản phẩm tốt + 10 trên 5 sản phẩm phế + 6 vòng tháo bỏ**. Bản sao **190 G1**: ban đầu thiếu **10**, sau tính đủ nhu cầu **206** thì thiếu **16**. Cần **16 vòng receipt hợp lệ trước lúc cấp**, kiểm source/procurement lead time và ngày available; không gộp bản sao với kho 220 vòng. Rework **là thực tế bổ sung**, không tự sửa BOM chuẩn.

### Bài 3

- Ca 08–17 = **9h**, downtime 12–13 = **1h**, available **8h**. Work A+B+setup = **4+3+1 = 8h**.
- Lịch đạt: **A 08:00–12:00**, maintenance **12:00–13:00**, setup **13:00–14:00**, **B 14:00–17:00**.
- Đảo B trước: B 08–11, setup 11–12, maintenance 12–13, A 13–17; **A trễ hạn 12:00**.
- Dừng thêm 30 phút sau 13:00: **B sớm nhất kết thúc 17:30 nếu tăng ca được duyệt**; không có phê duyệt thì **chuyển sang ca khả dụng tiếp theo**, báo lại giao hàng.
- A fixed từ 08–12 nên **không chèn** lệnh gấp 60 phút; cần thêm công suất hợp lệ hoặc đổi cam kết. Trên PP/DS phải kiểm operation/PDS/resource, downtime, capacity calendar, setup, firming và alerts.

### Bài 4

- Số đo 2.001 xảy ra **16:00 21/06**, chỉ nhập **08:00 22/06**; lượt kiểm **08:15** thấy vượt ngưỡng, còn lượt cuối ngày 21 chỉ thấy **1.995**.
- Không được suy `EQ-01` tự động trùng `MX-01`. Cần thiết bị/vị trí bảo trì, asset-to-work-center/resource mapping và downtime được áp trên resource PP/DS.
- Nếu board vẫn chạy trong 12–13, kiểm: **(1) PM event/timestamp**, **(2) equipment↔resource integration**, **(3) calendar/downtime và finite scheduling**. Chỉ sau đó phân công fix và retest.

### Bài 5

- Item 10 `MO-M10`: cần **10 X**, có **6**, bốn còn lại **25/06**; giao **6 bộ ngày 24/06 + 4 bộ ngày 25/06**. Item 20 `MO-M20`: đủ **5 bộ từ 23/06**, giao **5 bộ ngày 25/06**.
- Không dùng 4 bộ tồn riêng item 20 cho item 10: vi phạm ràng buộc dòng đơn/stock được phép xuất; pegging và stock segmentation phải được kiểm theo chiến lược SAP thực tế.
- Tổng cuối 25/06: doanh thu **2.200.000**, giá vốn **1.400.000**, lãi gộp **800.000 đồng**. Đây là nhánh **SO-M6** độc lập, không cộng vào MO-06.

### Bài 6

- Một ảnh BOM B2 **không chứng minh** PDS đang được chọn cho order đang xét; schedule board B 12:30–15:30 **đè lên downtime 12–13** và chưa đủ kiểm sequence/setup/A due date.
- Thiếu ít nhất **PDS/source ID + validity, product-location, resource mapping, calendar/downtime event, firming, setup log, operation start/end, approval/timezone, test run**.
- Chưa được đánh `PASS`; nếu ảnh board có đủ thông tin xác nhận B thực sự chạy trong downtime bị cấm, đánh **FAIL** và tạo defect resource scheduling. Nếu chỉ có screenshot thiếu ngữ cảnh/không xác minh được build/time/calendar, ghi **PENDING VERIFICATION/INCOMPLETE** đến khi có log để kết luận.
- Owner chính **PP/DS capacity planner** phối hợp **PP master-data/PM integration**; sửa PDS chỉ khi root cause nằm ở PDS. Không sửa BOM để xử lý lỗi resource calendar.

</details>

## 15. Checklist hoàn thành bài kiểm PDS

- [ ] Ngữ cảnh dùng đúng **`nha-may`, NM01, tháng 06/2026, giờ Việt Nam**; các nhánh được giữ độc lập.
- [ ] Product-location `V6` tại NM01 đã được truy đúng **SAP location/plant key**, không suy từ nhãn nhà máy.
- [ ] Có kiểm product master, procurement type, UoM, production version, **BOM validity, lot-size range, routing/recipe và PDS source** trước khi kết luận source hợp lệ.
- [ ] `MO-06` giữ **B1** theo `EC-06`: **100 thân + 200 G1**; không bị tự đổi sang B2.
- [ ] `MO-07` bản sao dùng **B2**: **10 thân + 20 G2**; **tồn và ngày có G2 chưa được khẳng định**.
- [ ] Phân biệt loại vòng **G1/G2** với **lô `G-14`/`G-16`**; không biến issue thêm do rework thành định mức PDS mới.
- [ ] Nhánh chính `MO-06` có stock cuối **5 thân, 14 G1** sau tổng **206 vòng G1** cấp; 95 tốt, 5 phế và tồn thành phẩm 65 sau xuất 30.
- [ ] Bản sao chỉ có **190 G1** thiếu ban đầu **10** và tổng **16** sau rework; phương án bổ sung phải có **availability date/source**.
- [ ] MX-01 hữu hạn **08:00–17:00**, dừng **12:00–13:00**, lịch **A 08–12; setup 13–14; B 14–17** đạt hạn.
- [ ] Lịch A/B không bị tự gán vật tư/PDS của V6 khi đề chưa cho; resource/activity mapping cần bằng chứng thực tế.
- [ ] Breakdown thêm 30 phút chỉ có thể kết thúc B **17:30 với tăng ca được duyệt**; không tự thêm công suất.
- [ ] `EQ-01`/`FL-01` và `MX-01` được kiểm **mapping riêng**; PM order không mặc định block PP/DS nếu chưa có integration.
- [ ] Nhánh SO-M6 có đúng sản phẩm–địa điểm, nguồn X, **tồn riêng theo dòng**, giao **6+4 bộ item 10**, **5 bộ item 20**, không cấp nhầm.
- [ ] Kết quả có **expected vs actual, selected source/PDS, SAP system/client, user role, order/resource log, owner**, không gắn `PASS` trước khi chạy thật.
- [ ] Sai lệch được phân loại đúng giữa **BOM/version**, **product-location**, **material source**, **capacity/downtime**, **pegging/stock segment** và **FI/CO posting**; có retest/regression tương ứng.

**Nguyên tắc kết luận:** PDS chỉ giúp PP/DS diễn giải **sản xuất cái gì, ở đâu, theo cấu trúc và nguồn lực nào**. Muốn gọi một lịch là khả thi còn phải đối chiếu **đúng product-location, nguồn cung và thời điểm nguyên liệu khả dụng, production version/PDS hợp lệ, resource/calendar hữu hạn, và ràng buộc assignment theo đơn**. Chỉ khi chuỗi dữ liệu đó được chứng minh, lập lịch và kiểm chứng SAP Functional mới có cơ sở nghiệm thu.
