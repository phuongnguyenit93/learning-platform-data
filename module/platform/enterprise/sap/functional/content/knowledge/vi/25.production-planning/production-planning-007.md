# Chuyển planned order thành production order hoặc đề xuất mua

> **Phạm vi:** Bài học thuộc **SAP_FUNCTIONAL**, chương **Hoạch định sản xuất**, tập trung vào quyết định chuyển một **planned order (lệnh kế hoạch)** sau MRP thành **production order (lệnh sản xuất)** cho phương án tự sản xuất hoặc **purchase requisition — PR (yêu cầu/đề xuất mua hàng)** cho phương án mua ngoài. Nội dung nhấn mạnh kiểm chứng dữ liệu chủ, số lượng, ngày cần, chứng từ MM–PP và ảnh hưởng đến kho, chi phí, kế toán. Các giao diện, transaction code, phạm vi tự động hóa và tên trường phụ thuộc SAP ECC, SAP S/4HANA, phương án sản xuất rời rạc/quy trình và cấu hình từng hệ thống.

## 1. Kết quả học tập

Sau khi học, người thực hiện nghiệp vụ có thể:

1. Giải thích vì sao MRP tạo planned order và điều kiện để chuyển lệnh kế hoạch sang nhánh **sản xuất nội bộ** hoặc **mua ngoài**.
2. Kiểm tra **procurement type**, **special procurement**, material master, MRP area, production version, BOM, routing, lịch sản xuất, dữ liệu mua hàng và các yêu cầu đặc thù của đơn hàng.
3. Thực hiện chuỗi kiểm soát trước–trong–sau chuyển đổi, xác định **chứng từ đích**, trạng thái và mối quan hệ với planned order nguồn.
4. Xử lý các lỗi thường gặp về thiếu dữ liệu, nguồn cung, lot size, ngày, đơn vị tính, quyền, khóa và trạng thái đã chuyển.
5. Đối chiếu số lượng và chứng từ liên phân hệ **PP–MM–SD–CO–FI**, hiểu chính xác bước nào có thể phát sinh chuyển động tồn kho hoặc hạch toán.
6. Xây dựng dữ liệu UAT và kiểm thử trường hợp bình thường, ngoại lệ, đổi phương thức cung ứng và chống tạo trùng cung ứng.

## 2. Planned order là gì và chuyển đổi nhằm mục đích gì?

Trong MRP, **planned order** biểu diễn một **đề xuất cung ứng** với vật tư, nhà máy, số lượng và ngày dự kiến. MRP có thể tạo đề xuất dựa trên nhu cầu độc lập, đơn bán hàng, yêu cầu phụ thuộc BOM, tồn kho, đơn cung ứng đã có, lot sizing và thời gian cung ứng. Planned order có thể được tạo thủ công; cách tạo và việc hệ thống cố định (firm) đề xuất phụ thuộc quy trình.

Một planned order **chưa phải** lệnh sản xuất đã được thực thi hay yêu cầu mua được phê duyệt. Nó giúp planner quyết định **làm gì, bao nhiêu, khi nào**; bước chuyển đổi tạo đối tượng tác nghiệp để bộ phận sản xuất hoặc mua hàng có thể xử lý tiếp.

| Đối tượng | Bản chất | Người dùng chính | Điều chưa tự động xảy ra khi đối tượng được tạo |
| --- | --- | --- | --- |
| **Planned order** | Đề xuất cung ứng trong hoạch định | MRP planner | Chưa tự đặt mua, chưa xuất/nhập kho, chưa phát sinh bút toán thực tế |
| **Production order** | Lệnh thực hiện sản xuất nội bộ, mang thông tin vật tư, thành phần, công đoạn và theo dõi chi phí tùy cấu hình | PP, sản xuất, kho, CO | Chưa mặc định được **release**, chưa tự xuất nguyên liệu, xác nhận công đoạn hoặc nhập thành phẩm |
| **Purchase requisition (PR)** | Yêu cầu mua hàng nội bộ gửi bộ phận mua hàng | MM Purchasing, planner | Chưa phải **purchase order (PO)** gửi nhà cung cấp; chưa tự tạo công nợ hoặc nhập kho |
| **Purchase order (PO)** | Đơn mua được phát hành theo quy trình mua hàng | MM Purchasing | Tự tạo PO chưa đồng nghĩa với đã nhận hàng/đã ghi hóa đơn |

**Cốt lõi của chuyển đổi:** duy trì cung ứng tương ứng trong danh sách **Stock/Requirements** mà không vô tình làm nhu cầu được đáp ứng hai lần. Sau chuyển đổi thành công, planned order nguồn thông thường được thay thế bằng đối tượng đích trong bức tranh cung–cầu; cách hiển thị và xử lý phần còn lại phụ thuộc phiên bản và chức năng chuyển đổi. Phải kiểm chứng thực tế thay vì giả định hệ thống luôn xóa mọi dấu vết.

### 2.1. Sơ đồ quyết định

```mermaid
flowchart TD
    A["MRP tạo/Planner xem planned order"] --> B["Kiểm tra material, plant, MRP area, ngày, lượng, nguồn nhu cầu"]
    B --> C{"Đường cung ứng theo material master và chính sách?"}
    C -- "Tự sản xuất" --> D["Xác nhận production version, BOM, routing, khả năng nguồn lực"]
    D --> E["Chuyển thành production order hoặc process order theo quy trình"]
    E --> F["Kiểm tra order type, số lượng, ngày, cấu phần, công đoạn, trạng thái"]
    C -- "Mua ngoài" --> G["Kiểm tra thời gian mua, tổ chức mua, source of supply"]
    G --> H{"MRP đã tạo PR trực tiếp?"}
    H -- "Có" --> I["Kiểm tra PR đã có; không tạo trùng"]
    H -- "Chưa" --> J["Chuyển planned order thành purchase requisition"]
    J --> K["Kiểm tra PR, item, ngày giao, loại cung ứng, phê duyệt"]
    C -- "Điều chuyển / gia công / ngoại lệ" --> L["Theo quy trình special procurement phù hợp"]
    F --> M["Đối chiếu Stock/Requirements và chứng từ đầu ra"]
    I --> M
    K --> M
    L --> M
```

Đây là luồng chức năng, không phải sơ đồ thao tác trên một màn hình SAP cố định.

## 3. Chọn nhánh cung ứng dựa trên dữ liệu chủ

Điều cần kiểm tra trước tiên thường là **material master tại plant/MRP area** và chính sách cung ứng, **không** phải nhân viên thích bấm nút “sản xuất” hay “mua”.

| Trường/khái niệm | Ý nghĩa | Hệ quả cho chuyển đổi |
| --- | --- | --- |
| **Material / Plant / MRP area** | Định danh vật tư, phạm vi hoạch định và tồn kho áp dụng | Chọn sai plant/MRP area làm nhầm nhu cầu, lịch hoặc nguồn cung |
| **Procurement type E** | Chủ yếu **in-house production** | Planned order thường là cơ sở để tạo production/process order |
| **Procurement type F** | **External procurement** | Nhu cầu thường được đáp ứng bằng PR/PO; planned order chỉ xuất hiện nếu cách tạo PR của MRP cho phép |
| **Procurement type X** | Có thể tự sản xuất hoặc mua ngoài | Quyết định phụ thuộc quy tắc chọn nguồn cung, production version, special procurement và thiết kế cụ thể; không mặc định cả hai hướng cùng hợp lệ |
| **Special procurement key** | Điều chuyển nhà máy, gia công ngoài, sản xuất tại nơi khác hoặc trường hợp đặc thù | Có thể dẫn đến stock transfer requisition, subcontracting PR hay chuỗi khác; không gộp vào chuyển đổi chuẩn |
| **MRP type / lot size** | Quy tắc hoạch định và gom/tách lượng | Kiểm tra rounding value, minimum/maximum lot size, fixed lot, đơn vị tính |
| **MRP creation indicator / phạm vi MRP** | Quyết định khi nào hệ thống tạo PR trực tiếp hay planned order cho mua ngoài | Không suy luận rằng mọi vật tư mua ngoài đều có planned order để chuyển |
| **Production version** | Liên kết phương án sản xuất, BOM/routing hoặc master recipe tùy kịch bản | Thiếu, hết hiệu lực hoặc ngoài dải lot size có thể làm chuyển đổi lỗi hoặc chọn sai cấu trúc |
| **BOM và routing/master recipe** | Thành phần và công đoạn/nguồn lực | Ảnh hưởng reservation, capacity, scheduling, costing và tính khả thi lệnh sản xuất |
| **Planned delivery time, GR processing time** | Thời gian cung ứng mua ngoài và xử lý nhập kho | Ảnh hưởng ngày cần PR/PO và ngày nguyên liệu thực sự sẵn sàng dùng |
| **Purchasing organization/group, source list, info record** | Tổ chức mua và nguồn cung theo thiết kế | Có thể cần ở bước xác định nhà cung cấp/PO; thiếu nguồn mua không nhất thiết ngăn tạo PR trống nhà cung cấp |
| **Sales order / project / special stock** | Nguồn yêu cầu có ràng buộc khách hàng, WBS hoặc tồn kho riêng | Phải giữ đúng account assignment, số đơn, dòng đơn và chỉ dấu tồn kho |

**Lưu ý quan trọng:** MRP có thể tạo **purchase requisition trực tiếp** cho nhu cầu mua ngoài, hoặc tạo planned order rồi mới chuyển thành PR, tùy tham số tạo PR và cách chạy MRP. Khi danh sách Stock/Requirements đã có PR, không tạo thêm PR bằng cách “tự bù” một planned order không tồn tại.

Đối với **sản xuất quy trình** (PP-PI), đối tượng tác nghiệp phù hợp có thể là **process order**, tùy master data và thiết kế. Bài này lấy **production order** của sản xuất rời rạc làm nhánh minh họa chính.

## 4. Các trường cần đọc trên planned order trước khi chuyển

| Nhóm | Trường dữ liệu/điều kiện | Câu hỏi kiểm soát |
| --- | --- | --- |
| Định danh | Planned order number, material, plant, MRP area | Đây đúng đề xuất cung ứng của vật tư và địa điểm cần xử lý? |
| Nguồn nhu cầu | Sales order, independent requirement, dependent requirement, WBS, special stock nếu có | Lệnh có phục vụ đúng nhu cầu và đối tượng hạch toán? |
| Lượng | Order quantity, base unit, production unit, rounding/lot size | Chuyển đổi đúng số lượng sau quy đổi và làm tròn? |
| Ngày | Basic start/finish, availability date, requirement date | Lịch có phù hợp ngày cần, thời gian sản xuất/mua/GR? |
| Quy tắc cung ứng | Procurement type, special procurement, production version | Hướng chuyển đổi có phù hợp dữ liệu chủ? |
| Trạng thái | Firming indicator, conversion indicator/status, ngoại lệ MRP | Đề xuất đã khóa, đã được xử lý hay có cảnh báo nào cần giải quyết? |
| Kỹ thuật | BOM, routing, work center, validity, lot-size range | Đủ dữ liệu tạo lệnh khả thi không? |
| Mua hàng | Purchasing group, planned delivery time, GR time, source determination | PR có ngày và nhóm chịu trách nhiệm đúng không? |

**Không nhầm giữa “ngày nhu cầu” và “ngày đặt mua”:** ngày nguyên vật liệu cần sẵn sàng để xuất cho sản xuất có thể muộn hơn ngày nhà cung cấp phải giao, vì còn thời gian kiểm hàng, nhập kho hoặc kiểm tra chất lượng. Ở phía sản xuất, basic dates không đương nhiên chứng minh công suất khả dụng của work center.

## 5. Nhánh A: chuyển planned order thành production order

### 5.1. Điều kiện tối thiểu

- Material tại plant có đường cung ứng **tự sản xuất**, hoặc policy cho phép chọn sản xuất cho vật tư có nhiều nguồn.
- Có đủ dữ liệu kế hoạch sản xuất theo thiết kế: **production version**, BOM hợp lệ theo ngày và dải số lượng; **routing/work center** hoặc master data công nghệ cần thiết. Một số cấu hình có thể cho tạo order dù chưa đầy đủ routing; vẫn phải kiểm tra khả năng release/chi phí/vận hành, không coi “tạo thành công” là “sẵn sàng sản xuất”.
- Đã kiểm tra **order quantity**, đơn vị tính, đơn vị xuất kho, basic start/finish, scheduling và ngày giao hàng mục tiêu.
- Xác định được **order type** thích hợp, plant, production scheduler, storage location nếu có, dữ liệu batch/serial nếu vật tư bắt buộc.
- Có quyền chức năng tạo/chuyển đổi, không bị khóa bởi chỉnh sửa đồng thời hoặc trạng thái không hợp lệ.

### 5.2. Các bước thao tác chức năng

1. **Mở danh sách Stock/Requirements** của đúng material/plant/MRP area, chẳng hạn giao diện tương ứng **MD04** trong hệ thống hỗ trợ hoặc ứng dụng Fiori xem tình hình cung–cầu.
2. **Chọn planned order cụ thể**, đọc số lệnh, lượng, ngày, nguồn yêu cầu, tình trạng firming, các thông báo ngoại lệ. Kiểm tra xem có production order/PR/PO khác đã đáp ứng cùng nhu cầu chưa.
3. **Kiểm tra phương án sản xuất:** production version, BOM explosion, routing, work center, ngày hiệu lực, dải lot size và khả năng nguyên liệu. Nếu không đủ dữ liệu thì xử lý master data/quyết định nghiệp vụ trước.
4. **Thực hiện chức năng Convert to Production Order** của hệ thống. Chọn/order type hoặc các thông số cần bổ sung nếu màn hình yêu cầu; xem bản xem trước/lỗi nếu có.
5. **Kiểm tra production order được tạo:** mã lệnh sản xuất, material, plant, quantity, order type, ngày, các thành phần, operation, work center, storage location, cost/settlement assignment và trạng thái ban đầu.
6. **Lưu**, ghi nhận mã production order và quan hệ truy vết với planned order. Mở lại Stock/Requirements để chắc chắn đối tượng cung ứng đích đã thay thế đúng đề xuất tương ứng và không phát sinh cung ứng trùng.
7. **Bàn giao sang bước tác nghiệp riêng:** kiểm tra đủ điều kiện **release**, chuẩn bị nguyên liệu, kiểm tra năng lực, in chứng từ nếu dùng, sau đó xuất nguyên liệu/confirm/nhập thành phẩm theo quy trình được phê duyệt.

Các giao diện SAP khác nhau có thể hỗ trợ **chuyển đổi riêng lẻ** hoặc **chuyển đổi hàng loạt**; đối với hàng loạt, phải đọc kết quả theo **từng planned order**, vì có thể một số dòng thành công và số khác lỗi.

### 5.3. Cái gì được kế thừa, cái gì phải kiểm tra lại?

| Từ planned order | Trên production order | Lưu ý |
| --- | --- | --- |
| Material, plant | Header material/plant | Không lẫn với plant khác hoặc lệnh sản xuất cho bán thành phẩm |
| Planned order quantity | Order quantity | So với lot size, scrap, quy đổi UoM và chính sách tách lệnh |
| Basic dates | Basic start/finish, scheduled dates nếu scheduling chạy | Tác động từ production version, routing, capacity, scheduling parameters |
| BOM components | Component list/reservations phục vụ order | Kiểm tra effective date, alternative BOM, số lượng, scrap, phantom assemblies |
| Routing/work center | Operations/work centers | Có thể được hệ thống chọn/lập lịch lại lúc tạo order |
| Demand assignment | Liên kết sales order/WBS hoặc special stock khi áp dụng | Đối chiếu chính xác mã và item; đặc biệt với make-to-order/project stock |
| Cost objects | Production order là đối tượng ghi nhận và kiểm soát chi phí tùy cấu hình | Có **planned cost**/đối tượng CO không có nghĩa đã có chi phí thực tế hoặc FI posting |

**Release production order là bước khác conversion.** Sau khi tạo, order có thể ở trạng thái *Created (CRTD)* hoặc trạng thái khác theo thiết kế; **Released (REL)** là điều kiện cho nhiều giao dịch tiếp theo trong nhiều hệ thống, nhưng phải kiểm tra cài đặt cụ thể. Không đánh đồng “order tồn tại” với “đã cấp nguyên vật liệu” hoặc “đã hoàn thành sản xuất”.

## 6. Nhánh B: chuyển planned order thành purchase requisition

### 6.1. Điều kiện tối thiểu

- Procurement type và special procurement cho phép **mua ngoài** theo chính sách của plant.
- Planned order **thực sự tồn tại** để chuyển. Nếu MRP đã tạo PR trực tiếp, kiểm tra chính PR đó thay vì tạo thêm.
- Có vật tư, plant/MRP area, quantity, unit, ngày cần, purchasing group hoặc các trường bắt buộc tại hệ thống.
- Xác định đúng **mục đích mua**: nhập tồn kho, gia công ngoài, tiêu dùng trực tiếp, mua cho đơn bán hàng, mua cho WBS. Dữ liệu account assignment/special stock phải tương thích.
- Khi mua ngoài cần thời gian vận chuyển và nhận hàng: kiểm tra **planned delivery time**, **GR processing time**, lịch nhà máy và thời gian phê duyệt/đặt hàng.

### 6.2. Các bước thao tác chức năng

1. Tại danh sách Stock/Requirements, chọn planned order của vật tư mua ngoài và xác minh **không có PR/PO trùng** cho cùng nhu cầu.
2. Đọc lại quantity, yêu cầu dự kiến, ngày nguyên liệu sẵn sàng dùng, plant, special stock và yêu cầu tiêu dùng cụ thể.
3. Thực hiện chức năng **Convert to Purchase Requisition** tương ứng. Nếu hệ thống yêu cầu bổ sung purchasing group, account assignment, item category hoặc ngày, nhập theo chính sách.
4. Mở PR được tạo, kiểm tra **PR number/item**, material, quantity, UoM, plant, delivery date, purchasing group, item category, account assignment và nguồn nhu cầu.
5. Nếu dùng source determination, kiểm tra vendor, source list, quota arrangement, purchasing info record và hợp đồng khung theo cài đặt. **Không mặc định PR phải có supplier mới hợp lệ**; bộ phận mua có thể chọn nguồn cung sau.
6. Kiểm tra **workflow phê duyệt/release của PR** nếu áp dụng. Chỉ khi được xử lý theo luồng mua hàng, PR mới có thể trở thành **PO**; khi đó mới theo dõi giao hàng, nhập kho, hóa đơn.
7. Mở lại danh sách Stock/Requirements, đối chiếu rằng đề xuất planned order đã được xử lý chính xác và PR là đối tượng cung ứng còn hiệu lực. Ghi lại mã PR/item cho truy vết.

### 6.3. Phân biệt ba thời điểm quan trọng

| Thời điểm | Diễn giải | Tác động ví dụ |
| --- | --- | --- |
| **Ngày cần dùng (requirement/availability)** | Nguyên vật liệu phải sẵn sàng để xuất cho sản xuất | B cần dùng cho production order ngày 15/03 |
| **Ngày giao trên PR/PO (delivery date)** | Nhà cung cấp dự kiến giao đến địa điểm nhận hàng | Cần giao trước ngày cần dùng nếu có GR processing time |
| **Ngày bắt đầu mua/đặt hàng** | Planner/MM phải phát hành yêu cầu/đơn mua đủ sớm | Phụ thuộc planned delivery time, phê duyệt, lịch làm việc |

**PR ≠ PO.** Khi converted PR đã sinh ra, bộ phận mua vẫn cần chọn nhà cung cấp, đàm phán, xét duyệt, tạo/phát hành PO theo quy trình thực tế. Chưa có cơ sở ghi nhận hàng tồn kho hay khoản phải trả chỉ vì PR đã được tạo.

## 7. Khi nào MRP tạo PR trực tiếp, khi nào cần chuyển đổi?

Đây là điểm dễ gây nhầm khi học chuyển planned order thành đề xuất mua:

- Ở một số cài đặt MRP, **external procurement** được biểu diễn bằng planned order trong giai đoạn kế hoạch và planner sẽ chuyển sang PR sau khi xác nhận phương án.
- Ở cài đặt khác, MRP có thể **tạo PR ngay**, có thể theo phạm vi thời gian, opening period hoặc chỉ báo tạo purchase requisition tương ứng. Khi đó **không có bước chuyển một planned order mua ngoài** tại nhu cầu đã được PR đáp ứng.
- Với special procurement như **stock transfer** hoặc **subcontracting**, chứng từ cung ứng và thông tin thành phần/người giao có thể khác luồng PR mua tiêu chuẩn.
- Nếu vật tư có phương án **E/F/X** hoặc một quy tắc cung ứng đặc biệt, không được chọn hướng conversion tùy ý để thay đổi chiến lược cung ứng. Trước tiên cần giải thích dữ liệu chủ/quy tắc MRP đã tạo ra đề xuất hiện có.

Một thiết kế kiểm soát tốt mô tả được điều kiện **planned order → production order**, **planned order → PR**, **MRP → PR trực tiếp** và **MRP → chứng từ điều chuyển/gia công**; kèm cách đánh giá để tránh hai đường cùng đáp ứng một nhu cầu.

## 8. Ví dụ định lượng xuyên PP–MM

### 8.1. Dữ kiện

Giả định một tình huống học tập tại **plant 1000**, **không có nhu cầu hay chứng từ khác ngoài bảng**, không có hao hụt/scrap, không xét tồn kho bị khóa hoặc kiểm định, các receipt có trong bảng đều đến đúng hạn và khả dụng. Mục tiêu là kiểm tra logic số lượng; số ngày chi tiết chịu lịch nhà máy thực tế.

| Đối tượng | Thông tin | Giá trị |
| --- | --- | --- |
| Thành phẩm | Material | **FG-100** |
| Nhu cầu thành phẩm | Đơn hàng/nhu cầu giao ngày 18/03/2027 | **120 EA** |
| Tồn kho FG có thể dùng | Đầu kỳ | **20 EA** |
| Receipt FG đã xác nhận, không thuộc planned order đang xét | Trước ngày giao | **10 EA** |
| Safety stock FG | Mức cần giữ sau khi đáp ứng nhu cầu | **10 EA** |
| Quy tắc sản xuất FG | Procurement type **E**, production version **PV01** hợp lệ | Lệnh sản xuất nội bộ |
| BOM FG-100 | 1 FG-100 cần 2 COMP-B | **2 EA/FG** |
| Ngày dự kiến xuất COMP-B | Ngày sản xuất bắt đầu | **15/03/2027** |
| Tồn kho COMP-B có thể dùng | Đầu kỳ | **40 EA** |
| Receipt COMP-B đã xác nhận | Có trước hoặc đúng 15/03 | **20 EA** |
| Safety stock COMP-B | Giả định | **0 EA** |
| Quy tắc COMP-B | Procurement type **F**; MRP được cấu hình tạo **planned order trước khi có PR** | Chuyển thành đề xuất mua |

Số liệu này thể hiện **một kỳ hoạch định đơn giản**, không thay thế thuật toán MRP đầy đủ với thời điểm có nhu cầu, MRP area, fixed lot size, scrap, rounding, multiple storage locations và các ngoại lệ khác.

### 8.2. Tính số lượng cần bổ sung

Với giả định mọi nguồn cung trong bảng đúng hạn:

```text
Net required FG-100
= Customer requirement + Safety stock - Usable stock - Existing valid receipts
= 120 + 10 - 20 - 10
= 100 EA

Component requirement for 100 FG-100
= 100 × 2 = 200 EA COMP-B

Net required COMP-B
= 200 + 0 - 40 - 20
= 140 EA
```

Kết quả MRP mong đợi trong tình huống mô phỏng:

1. Planned order **PL-700001** cho **FG-100: 100 EA**, do vật tư cần **tự sản xuất**.
2. Planned order **PL-700002** cho **COMP-B: 140 EA**, vì vật tư cần **mua ngoài** nhưng cách chạy MRP trong ví dụ đang tạo planned order trước.
3. Khi chuyển đổi, tạo production order **PRD-500001** cho **100 EA FG-100** và PR **REQ-100001, item 10** cho **140 EA COMP-B**. Các mã là mã minh họa, không phải kết quả hệ thống thật.

### 8.3. Đối chiếu số lượng sau conversion

| Giai đoạn | FG-100 | COMP-B | Điều cần so |
| --- | --- | --- | --- |
| Trước chuyển | Planned order 100 EA | Planned order 140 EA | Đúng vật tư, plant, nguồn nhu cầu |
| Sau chuyển | Production order 100 EA | PR item 10: 140 EA | Không còn cung ứng kế hoạch bị đếm trùng cùng lượng |
| Nhu cầu thành phần từ lệnh SX | 100 FG cần sản xuất | **200 EA COMP-B** theo BOM | Order components/reservations đúng số lượng |
| Sau khi nguồn cung về và được xuất theo quy trình | Có thể nhập **100 FG** khi hoàn tất | Có thể xuất **40 + 20 + 140 = 200 EA COMP-B** | Chỉ kiểm chứng tồn kho thực tế khi đã có goods movements |

Với giả định tất cả receipt đến đúng hạn và việc sản xuất hoàn thành đủ 100 EA, tồn kho lý thuyết sau khi xuất 200 COMP-B là **0 EA COMP-B**; FG có **20 + 10 + 100 = 130 EA**, dùng giao 120 EA thì còn **10 EA safety stock**. Các kết quả tồn kho **không** tự xuất hiện ngay khi conversion; chúng chỉ là phép kiểm tra chuỗi tác nghiệp giả định.

### 8.4. Bài tập về ngày và lead time

Giả định production order cần **COMP-B sẵn sàng ngày thứ Hai 15/03/2027**. Bộ phận mua đánh giá thời gian xử lý nhập kho là **1 ngày làm việc**, nhà cung cấp cần **5 ngày làm việc** từ lúc PO có hiệu lực đến ngày giao. Trong ví dụ không có ngày nghỉ lễ; lịch làm việc thứ Hai–thứ Sáu.

Một phương án lập lịch lý tưởng: hàng **đến ngày thứ Sáu 12/03/2027** để xử lý nhập kho ngày **15/03/2027**; PO phải được phát hành **đủ sớm theo lead time 5 ngày làm việc**, chưa kể thời gian nội bộ phê duyệt PR/chọn nhà cung cấp. Có thể đặt mục tiêu phát hành PO muộn nhất **thứ Sáu 05/03/2027** nếu định nghĩa lead time đếm từ ngày làm việc kế tiếp (08–12/03).

**Điểm tự kiểm tra:** đây là quy ước đếm ngày của bài học; trong SAP cần đọc lại **factory calendar, purchasing processing time, planned delivery time, GR processing time, điều kiện nhà cung cấp và lịch làm việc**, vì tính lùi trên hệ thống có thể cho mốc khác nếu cấu hình khác. PR tạo ngày 10/03 nhưng hàng cần dùng 15/03 sẽ tạo **thiếu thời gian cung ứng** theo giả định, dù tài liệu conversion được tạo thành công.

## 9. Lệnh sản xuất và yêu cầu mua tác động thế nào tới FI/CO?

SAP_FUNCTIONAL yêu cầu phân biệt **chứng từ hoạch định**, **chứng từ tác nghiệp** và **bút toán thực tế**. Cách xác định cost object, account assignment, định giá tồn kho, GR/IR và settlement phụ thuộc thiết kế kế toán chi phí và loại chuyển động.

| Bước | Đối tượng chính | Tồn kho vật lý/giá trị | FI/CO |
| --- | --- | --- | --- |
| MRP tạo planned order | Planned order | Không tự biến động | Không phải bút toán FI thực tế |
| Convert planned order → production order | Production order | Chưa tự xuất/nhập kho | Có đối tượng quản lý chi phí và có thể tính **planned costs**, chưa mặc nhiên có actual posting |
| Convert planned order → PR | PR | Không tự biến động | Không tự ghi nhận công nợ hay chi phí thực tế; commitments CO có thể được ghi tùy phạm vi/cấu hình |
| PR → PO | PO | Chưa nhận hàng | Có thể phát sinh commitment theo hệ thống, nhưng chưa phải hóa đơn nhà cung cấp |
| Goods receipt mua hàng cho tồn kho | Material document, accounting document nếu định giá | Có tăng tồn kho nếu GR thành công | Thông thường cập nhật inventory/GR-IR theo quy tắc định giá; kiểm tra account determination |
| Goods issue nguyên liệu cho order sản xuất | Material document, có thể có accounting document | Giảm tồn kho nguyên liệu | Thông thường ghi actual consumption/chi phí vào production order hoặc cost object liên quan |
| Xác nhận sản xuất / ghi hoạt động | Confirmation / activity allocation | Không đồng nghĩa ngay với nhập kho thành phẩm | Có thể cập nhật giờ máy/nhân công và actual cost theo cấu hình |
| Goods receipt thành phẩm từ production order | Material document và chứng từ giá trị khi phù hợp | Tăng tồn kho thành phẩm | Có thể ghi có/giảm số dư trên production order theo cơ chế ghi nhận của hệ thống |
| Hóa đơn nhà cung cấp | Supplier invoice | Không tự tăng tồn kho nếu GR đã ghi riêng | Ghi nhận công nợ/GR-IR, thuế, chênh lệch giá theo trường hợp |
| Cuối kỳ | WIP/variance/settlement theo quy trình | Có thể ảnh hưởng giá trị tồn kho/giá vốn | Xử lý CO/FI theo cấu hình và chính sách kế toán |

Không kết luận bút toán luôn dùng cùng một cặp tài khoản cho mọi doanh nghiệp: vật tư đánh giá giá chuẩn hay giá trung bình, hàng tiêu dùng trực tiếp, hàng gia công, special stock, price difference và Material Ledger có thể tạo luồng ghi nhận khác nhau.

**Quy tắc đối chiếu:** thông qua số production order hoặc PR/PO để truy từ **planned quantity → execution quantity → goods movements → actual costs/accounting documents**; không yêu cầu tìm FI document ngay sau khi mới chuyển planned order.

## 10. Cách kiểm soát rủi ro tạo trùng cung ứng

Tình huống lỗi thường gặp: planner đã chuyển planned order PL-700002 thành PR 140 EA, nhưng Stock/Requirements lại xuất hiện thêm PR cùng số lượng do chạy MRP hoặc tạo tay mà không kiểm tra nguồn. Kết quả là doanh nghiệp có thể đặt mua thừa.

Cách kiểm soát:

1. Trước conversion, chụp/ghi nhận tình trạng **Stock/Requirements** của vật tư/plant/MRP area cùng ngày cần, đặc biệt các PR, PO, production order, planned order và stock transfer đang có.
2. Kiểm tra **firming** và các ngoại lệ MRP. Không cố chuyển hoặc xóa đề xuất đã được một người khác xử lý nếu chưa xác minh.
3. Khi lưu conversion, ghi **number đích và item**, trạng thái từng dòng và thông báo lỗi.
4. Refresh danh sách cung–cầu ngay sau conversion: số lượng cung ứng và thời điểm phải tương ứng nhu cầu nguồn; xem đề xuất nguồn còn tồn tại hợp lý hay không.
5. Với hàng loạt, đọc **conversion log** và các dòng thất bại riêng, tránh nhấn lại toàn bộ danh sách khi có dòng đã hoàn tất.
6. Khi chạy MRP lại, xem thông báo thiếu/thừa hoặc rescheduling. Không xóa PO/production order chỉ vì MRP đề xuất thay đổi; thay đổi đơn thực tế phải qua quy trình có thẩm quyền.

Nếu cần đổi hướng **mua ngoài → tự sản xuất** hoặc ngược lại sau khi đã có production order/PR, phải đánh giá và xử lý chứng từ đã tồn tại (đặc biệt đã release, đã có PO, GI hoặc GR). Không tạo một chứng từ mới rồi bỏ chứng từ cũ đang mở.

## 11. Các lỗi điển hình và cách khoanh vùng

| Biểu hiện | Dữ liệu cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Không có tùy chọn convert to production order | Procurement type/special procurement, loại planned order, quyền và phiên bản SAP | Xác định nhánh cung ứng hợp lệ; không ép tạo order sai master data |
| Không chọn được production version hoặc version lỗi | Hiệu lực ngày, dải lot size, plant, BOM/routing liên kết | Cập nhật dữ liệu được phê duyệt, chạy lại kiểm tra hiệu lực |
| Production order thiếu component hoặc công đoạn | BOM alternative, BOM usage, routing, selection date, production version | So đầu vào planned order với production order và master data áp dụng |
| Planned order số lượng 100 nhưng order đích khác | Lot size, UoM conversion, rounding, scrap, tách lệnh | Tính lại logic lượng và kiểm tra chính sách chuyển đổi |
| Deadline không đủ thời gian | In-house production time, routing schedule, factory calendar, purchasing/GR lead time | Đọc exception message; xử lý khả năng cung ứng hoặc thương lượng ngày |
| PR đã được MRP tạo, người dùng muốn tạo tiếp | MRP creation indicator, danh sách PR và planned order | Kiểm tra PR hiện hữu; tránh tạo trùng |
| PR không có nhà cung cấp | Source determination, source list, quota, info record, hợp đồng | Phân biệt trường hợp cho phép PR chưa gán source với quy trình buộc có source |
| PR không thể chuyển PO | Phê duyệt, vendor, purchasing org, nguồn cung, giá, account assignment | Gỡ đúng nút thắt MM, không sửa quantity/date tùy tiện |
| Production order tạo được nhưng không release | Thiếu master data, kiểm tra material availability, routing/operation, validation của order type | Xem thông báo lỗi và điều kiện release tại hệ thống |
| PR hoặc order gắn nhầm đơn bán/WBS | Planning strategy, special stock, account assignment | Đối chiếu mã nguồn yêu cầu và dòng đơn chi tiết trước khi tiếp tục |
| Tồn kho/phát sinh CO không khớp | GI/GR thực tế, movement type, component quantity, xác nhận và settlement | Truy theo material documents, order history và accounting documents |
| Hai lần conversion tạo hai chứng từ đích | Nút tạo hàng loạt chạy lại, thiếu kiểm tra trạng thái, đồng thời nhiều người xử lý | Đối soát mã đích, khóa/authorization và log; thực hiện điều chỉnh có kiểm soát |

## 12. Ma trận kiểm thử UAT

Từng test cần có **dữ liệu đầu vào, bước thao tác, kết quả kỳ vọng, kết quả thực tế, bằng chứng và Pass/Fail**. Mã vật tư/số chứng từ dưới đây là minh họa, cần thay bằng bộ dữ liệu được phê duyệt trong hệ thống thử nghiệm.

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| TC01 | Vật tư FG-100 procurement E, đủ BOM/routing/PV | Planned order 100 EA chuyển thành production order đúng quantity/plant/order type |
| TC02 | Vật tư COMP-B procurement F, MRP tạo planned order | Planned order 140 EA chuyển thành PR cùng material/plant/quantity, có PR number/item |
| TC03 | MRP đã tạo PR trực tiếp | Nhận diện PR có sẵn, không tạo conversion giả hoặc PR trùng |
| TC04 | Procurement X, thay đổi source of supply | Kết quả đúng theo chính sách được cấu hình; kiểm tra chứng từ đích |
| TC05 | Ngày sản xuất nằm ngoài hiệu lực production version | Báo lỗi/cảnh báo theo hệ thống; không dùng BOM/routing không hợp lệ |
| TC06 | BOM 2 COMP-B cho 1 FG-100, order FG 100 EA | Thành phần yêu cầu 200 EA trước khi xét scrap và thay thế |
| TC07 | BOM có scrap/rounding và UoM khác | Quantity/đơn vị thực tế đúng quy tắc đã định; không làm tròn âm thầm |
| TC08 | Mua ngoài có GR processing time và thời gian phê duyệt | PR/PO đề xuất đủ sớm, hoặc MRP exception thể hiện thiếu thời gian |
| TC09 | PR chưa xác định vendor | Phù hợp quy tắc MM; không nhầm PR chưa có source với lỗi conversion chắc chắn |
| TC10 | Production order vừa tạo, chưa release | Trạng thái đúng; không tự có goods issue, confirmation, goods receipt |
| TC11 | PR vừa tạo, chưa thành PO | Không có PO/hóa đơn/công nợ chỉ vì conversion |
| TC12 | Material có special procurement subcontracting | PR và yêu cầu component/nguồn cung đúng theo luồng subcontracting được thiết kế |
| TC13 | Material transfer giữa plant | Kiểm tra luồng stock transfer thay vì gán máy móc vào PR mua ngoài tiêu chuẩn |
| TC14 | Make-to-order hoặc project stock | Sales order/item/WBS, special stock và account assignment được giữ đúng |
| TC15 | Người dùng không đủ quyền hoặc planned order đang bị khóa | Không tạo chứng từ trái phép; ghi thông báo cụ thể |
| TC16 | Chuyển đổi theo lô có dòng thành công và dòng thất bại | Đối soát theo từng planned order; chạy lại chỉ dòng cần xử lý |
| TC17 | Refresh Stock/Requirements sau chuyển đổi | Không bị đếm trùng cung ứng; các quantity/date đích khớp nhu cầu |
| TC18 | MRP chạy lại sau khi đã có production order/PR | Đúng exception/rescheduling; không nhân đôi chứng từ |
| TC19 | Goods issue cho production order hoặc GR theo PO phát sinh thực tế | Truy được material document, quantity và bút toán tương ứng theo cấu hình |
| TC20 | Planned order có ngày trễ so với nhu cầu nguồn | Cảnh báo ngày và phương án xử lý được thống nhất, không sửa lùi timestamp để che trễ |

### 12.1. Mẫu bằng chứng kiểm thử

```text
Case ID: TC02
Input: PL-700002 / COMP-B / plant 1000 / 140 EA / external procurement F
MRP behavior: Planned order first; no existing PR/PO for the same supply
Action: Convert planned order to purchase requisition
Expected: PR REQ-100001 item 10, COMP-B 140 EA, plant 1000,
          required delivery aligned with component availability
Actual: <Ghi mã PR/item, quantity, date, status từ hệ thống test>
Checks: Stock/Requirements before vs after; PR item detail;
        approval state; no duplicate supply
Evidence: <Ảnh màn hình hoặc bản xuất kiểm thử được phép>
Result: PASS / FAIL
```

Đối với production order, bổ sung các bằng chứng **production version, BOM components, routing operations, order type, initial/release status**. Đối với PR, bổ sung **purchasing group, item category, account assignment, source determination, workflow status** khi áp dụng.

## 13. Câu hỏi tự kiểm tra và đáp án

1. **Nếu vật tư có procurement F thì MRP có nhất thiết tạo planned order để planner chuyển thành PR không?** Không. MRP có thể tạo PR trực tiếp tùy cài đặt và giai đoạn hoạch định.
2. **Production order đã được tạo có nghĩa nguyên liệu đã bị trừ kho?** Không. Trừ kho chỉ khi goods issue hoặc cơ chế backflush thực sự ghi chuyển động phù hợp.
3. **PR 140 EA có tương đương PO 140 EA đã gửi nhà cung cấp?** Không. PR là đề xuất mua nội bộ; PO chỉ hình thành qua nghiệp vụ mua hàng tiếp theo.
4. **Một planned order đã được chuyển đổi rồi lại chạy MRP, kiểm tra gì đầu tiên?** Kiểm tra Stock/Requirements của vật tư/plant/MRP area, số chứng từ đích, source of supply và các ngoại lệ để tránh tạo trùng.
5. **Trong ví dụ, cần mua bao nhiêu COMP-B?** 100 FG × 2 COMP-B = 200 COMP-B; trừ 40 tồn và 20 receipt hợp lệ nên cần 140 EA.
6. **Có thể thấy FI accounting document ngay sau khi chuyển planned order thành production order hoặc PR không?** Thông thường không, vì conversion chưa tự phát sinh goods movement hay invoice; cần truy các bước tác nghiệp tạo actual posting về sau.
7. **Nếu production version hết hiệu lực thì cách xử lý chuẩn là gì?** Kiểm tra hiệu lực, BOM/routing, lot size, quyền và phương án sản xuất; sửa dữ liệu chủ theo phê duyệt rồi kiểm thử lại, không bỏ qua validation.
8. **Đề xuất mua đã chuyển thành PR nhưng chưa có vendor là sai chắc chắn?** Không. Tùy chính sách, vendor được xác định sau ở bước sourcing/PO.
9. **Vì sao phải đối chiếu số lượng ở cả planned order, production order và PR?** Để xác nhận chuyển đổi không làm sai lot size, UoM, nhu cầu phụ thuộc hoặc tạo double supply.
10. **Tại sao lệnh PP có thể có planned cost nhưng chưa thấy actual CO cost?** Planned cost là dự tính; actual thường phát sinh từ chuyển động vật tư, xác nhận hoạt động và các nghiệp vụ thực tế tiếp theo.

## 14. Tiêu chí hoàn thành nghiệp vụ

Một ca chuyển planned order được chấp nhận khi có đủ bằng chứng rằng **(1)** đề xuất nguồn thuộc đúng vật tư/plant/MRP area và nhu cầu; **(2)** nhánh cung ứng phù hợp master data và chính sách; **(3)** production order hoặc PR có material, quantity, UoM, ngày và đối tượng liên kết chính xác; **(4)** trạng thái và bước phê duyệt/release được phân biệt đúng; **(5)** Stock/Requirements sau chuyển đổi không tạo nhu cầu được đáp ứng hai lần; **(6)** không ghi nhận sai rằng conversion đã tạo hàng tồn kho, công nợ hay actual FI/CO; **(7)** các ngoại lệ được lưu log và xử lý theo thẩm quyền.

**Hồ sơ đầu ra cần lưu cho dự án SAP_FUNCTIONAL:** bảng điều kiện chọn in-house/external/special procurement; mapping planned order → production order/PR; danh sách trường cần kiểm tra trước và sau; tính toán nhu cầu/BOM; mốc thời gian cung ứng; test cases kèm kết quả; và tài liệu đối chiếu PP–MM–SD–CO–FI cho từng luồng. Người làm SAP Functional dùng bộ hồ sơ này để chứng minh kế hoạch đã được chuyển thành đúng chứng từ tác nghiệp, có thể tiếp tục theo quy trình và được kiểm soát xuyên phân hệ.
