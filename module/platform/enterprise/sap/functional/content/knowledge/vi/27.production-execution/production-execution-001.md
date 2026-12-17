# Order type và các tham số điều khiển production order

> **Chương:** Thực hiện sản xuất  
> **Module:** SAP_FUNCTIONAL — Cấu hình và kiểm chứng quy trình nghiệp vụ trên SAP về tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics; đối chiếu dữ liệu chủ, chứng từ và bút toán giữa các phân hệ để xác định sai lệch.  
> **Phạm vi kỹ thuật:** Production order của sản xuất rời rạc (discrete manufacturing, SAP PP/Shop Floor Control) trên SAP S/4HANA. Tên giao dịch SAP GUI nêu trong bài là tham chiếu thường gặp ở S/4HANA on-premise/private edition; với SAP S/4HANA Cloud Public Edition, cần sử dụng configuration activities/app tương ứng trong phạm vi được hỗ trợ.

## 1. Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Giải thích **order type** quyết định những gì trong vòng đời production order và phân biệt nó với **order category**, **production version**, **production scheduling profile** và **operation control key**.
2. Xác định đúng nơi cấu hình: thiết lập chung của order type; thiết lập theo **plant + order type**; tham số lập lịch; kiểm tra vật tư; xác nhận sản lượng; trạng thái; và kiểm soát chi phí.
3. Dự đoán hệ quả khi tạo, release, xuất nguyên liệu, confirmation, nhập thành phẩm, technical completion và settlement.
4. Thiết kế ca kiểm thử từ **planned order → production order → goods issue/confirmation/goods receipt → FI/CO**, truy vết được vì sao hai production order khác hành vi.

**Thông điệp trọng tâm:** Chọn đúng order type là bước định tuyến một tập quy tắc xử lý. Tuy nhiên, **không phải mọi hành vi của production order đều do một trường order type quyết định**: kết quả cuối cùng là sự kết hợp giữa cấu hình order type, plant, master data, trạng thái đơn, quyền người dùng và các tích hợp đang kích hoạt.

## 2. Khái niệm: order type có vai trò gì?

Production order là chứng từ điều hành sản xuất, thường gồm **header** (mã vật tư, plant, số lượng, ngày, loại lệnh), **operations/routing**, **components/BOM**, thông tin năng lực, xác nhận, chứng từ xuất/nhập kho và dữ liệu chi phí. Production order có thể được tạo thủ công hoặc chuyển đổi từ một planned order do MRP tạo ra.

**Order type** (trường kỹ thuật thường gặp **AUART**) là mã phân loại lệnh sản xuất theo mục đích nghiệp vụ, đồng thời là khóa để hệ thống áp dụng nhiều quy tắc. Ví dụ minh họa:

| Order type minh họa | Nghiệp vụ dự kiến | Yêu cầu kiểm soát đặc thù |
|---|---|---|
| **ZP01** | Sản xuất thành phẩm thường xuyên, make-to-stock | Tự động chọn production version, kiểm tra vật tư trước release, tính chi phí theo lệnh |
| **ZR01** | Rework/sửa lỗi sản phẩm đã sản xuất | Chỉ được release khi người phụ trách chất lượng chấp thuận; kiểm soát chi phí sửa chữa riêng |
| **ZT01** | Chạy thử/đánh giá công nghệ | Theo dõi riêng vật tư tiêu hao, sản lượng thử và đối tượng nhận chi phí |

Các mã bắt đầu bằng **Z** ở đây đều **giả lập**; không có nghĩa hệ thống thực tế đã được định nghĩa như vậy. Một dự án có thể dùng các mã khác và có thêm phân biệt make-to-order, gia công ngoài hay loại sản phẩm.

### Order type khác order category

- **Order category** xác định nhóm đối tượng ở mức kỹ thuật SAP. Trong mô hình truyền thống, production order thường thuộc category **10**, trong khi process order thuộc category **40**. Chúng là loại đối tượng khác nhau và có nhánh cấu hình khác nhau.
- **Order type** là mã dùng trong nghiệp vụ để phân biệt các cách điều hành của cùng nhóm đối tượng; doanh nghiệp có thể định nghĩa nhiều order type trong category production order.
- Một mã order type không tự sinh ra production version, BOM, routing, work center, material master hay tài khoản kế toán; những dữ liệu/quy tắc đó phải tồn tại và hợp lệ.

**Không nhầm với purchase order type** của MM hoặc order type của bảo trì (PM): tên gọi chung là “order type” nhưng ý nghĩa và đường dẫn cấu hình thuộc phân hệ khác.

## 3. Cấu hình có nhiều tầng, không nằm ở một màn hình

### 3.1. Bản đồ các nhóm tham số

| Nhóm | Khóa/phạm vi áp dụng | Thường quy định gì? | Nơi kiểm tra tham khảo |
|---|---|---|---|
| **Define Order Types** | Order type | Định nghĩa loại lệnh; order category, điều khiển số lệnh/number range, settlement profile, user status profile và thuộc tính tùy phiên bản | SAP IMG: **Production → Shop Floor Control → Master Data → Order → Define Order Types**; giao dịch **OPJH** ở môi trường hỗ trợ |
| **Define Order-Type-Dependent Parameters for Production Orders** | **Plant + Order type** | Chọn production version/BOM/routing; hành vi khi chuyển đổi planned order, một số tùy chọn thực hiện; costing variants, quy tắc chi phí/settlement mặc định | Cùng nhánh IMG, mục **Define Order-Type-Dependent Parameters**; **OPL8** ở môi trường hỗ trợ |
| **Define Scheduling Parameters for Production Orders** | **Plant + Order type + production supervisor** (tùy phiên bản/thiết kế) | Forward/backward scheduling, tạo capacity requirements, cách điều chỉnh ngày và giảm buffer | Configuration activity về scheduling trong Shop Floor Control |
| **Define Checking Control** | **Plant + Order type + sự kiện** (tạo/release) | Có kiểm tra tồn/PRT tự động không; checking rule; release khi thiếu vật tư được phép hay bị chặn | Checking Control cho production order; kết hợp checking group/scope of check |
| **Confirmation Parameters** | Thường theo **Plant + Order type**, cùng các tùy chọn khác | Kiểm soát phương thức xác nhận, kiểm tra dữ liệu, cập nhật/hậu xử lý chứng từ và xử lý lỗi theo cấu hình | Cấu hình confirmations của Shop Floor Control; thường tra **OPK4** nếu giao diện cổ điển hỗ trợ |
| **Production Scheduling Profile** | Profile gán vào material hoặc production supervisor | Default order type theo chiến lược sản xuất; có thể tự release, in lệnh, schedule hay trigger automatic GR | Định nghĩa profile và kiểm tra gán vào material/prod. supervisor |
| **Status Management** | System status cố định của SAP; user status profile gán theo order type | Những hành động nào được phép/chặn khi lệnh ở trạng thái nhất định | Order header/status history, status profile, business transaction controls |
| **Material/BOM/routing/work center** | Theo product, plant, production version, ngày hiệu lực… | Số lượng và thành phần vật tư, bước thao tác, standard values, năng lực và giá hoạt động | Master data; không thể thay thế hoàn toàn bằng order type |

Điểm phân biệt quan trọng: người dùng nhìn thấy **AUART = ZP01** ở hai plant nhưng chưa chắc hai lệnh xử lý giống nhau; cấu hình **OPL8** và các thiết lập liên quan có thể khác theo plant.

### 3.2. Chọn nơi sửa theo triệu chứng

| Triệu chứng | Kiểm tra theo thứ tự thực tế |
|---|---|
| Tạo lệnh báo không tìm thấy BOM/routing | Production version hiệu lực và dải lot size; BOM/routing có hiệu lực; thiết lập lựa chọn master data theo plant–order type |
| Lệnh lấy production version sai | Planned order nguồn, production version được sao chép, OPL8 và quy tắc manual/automatic selection |
| Lệnh không lập lịch hoặc ngày bất thường | Routing/work center/formula, factory calendar, scheduling margin key, scheduling parameters theo plant–order type–production supervisor |
| Lệnh vẫn release dù thiếu nguyên liệu | Checking control tại thời điểm release, checking group/rule/scope, chính sách chặn hay chỉ cảnh báo |
| Tạo lệnh là tự REL ngay | Production scheduling profile đang áp dụng, thiết lập tự động release và quyền quy trình |
| Confirmation tự nhập kho thành phẩm ngoài ý muốn | Production scheduling profile, trigger GR, các thiết lập confirmation và posting log |
| Planned cost/settlement rule khác kỳ vọng | Order type, plant–order type, costing variants, valuation variant, settlement profile/default rule, phương pháp cost object controlling |
| User không xuất kho/nhập kho được | System/user status, quyền, batch/QM/stock type, cấu hình goods movements và lỗi chứng từ |

**Phương pháp kiểm tra:** Đối chiếu toàn bộ các khóa áp dụng cho từng production order — *order type, plant, material, production supervisor, production version, thời điểm tạo và trạng thái* — trước khi quy lỗi cho một customizing activity.

## 4. Các tham số kiểm soát trực tiếp vòng đời lệnh

### 4.1. Chọn BOM, routing và production version

Khi tạo production order, hệ thống xác định cách sản xuất dựa trên dữ liệu chủ:

- **Production version** liên kết lựa chọn BOM và routing/task list, thường có **khoảng hiệu lực ngày** và **dải số lượng**. Lệnh 100 EA có thể dùng version khác lệnh 10.000 EA.
- Với lệnh chuyển từ **planned order**, production version đã được chọn trong bước planning thường được mang sang production order; tùy cấu hình có thể cho phép re-explode BOM để lấy thay đổi mới.
- Với lệnh tạo **thủ công**, hệ thống chọn theo cơ chế được cấu hình: tự động, yêu cầu chọn thủ công hoặc cho phép trường hợp đặc biệt không có BOM/routing. Nếu không có routing hoặc BOM, các operation/component phải được xử lý theo quy tắc cho phép, không mặc định lệnh đã đủ dữ liệu để thực thi.
- **Routing selection key/selection ID** và **BOM explosion** là những ví dụ kiểm soát nằm trong thiết lập phụ thuộc order type/plant; còn BOM/routing thực tế là master data và có trạng thái/hiệu lực riêng.

**Cạm bẫy:** Đổi BOM master sau khi production order được tạo **không có nghĩa** toàn bộ component của lệnh cũ tự cập nhật. Cần xác định đã re-read master data/re-explode hay chưa, và đánh giá ảnh hưởng đến nguyên liệu đã đặt mua hoặc đã xuất.

### 4.2. Scheduling và capacity requirements

Ngày lệnh chịu tác động của routing operation, work center, thời gian setup/process/teardown, queue/move/wait time, factory calendar, scheduling margin key và các scheduling parameters.

- **Backward scheduling:** xác định các mốc ngược từ ngày hoàn tất mong muốn.
- **Forward scheduling:** lập lịch xuôi từ ngày bắt đầu.
- **Generate capacity requirements:** quyết định có tạo nhu cầu năng lực khi lập lịch hay không, tùy thiết kế.
- **Automatic rescheduling/adjust basic dates:** ảnh hưởng thời điểm cập nhật ngày khi thay đổi số lượng hoặc điều kiện.

Không suy ra từ order type rằng hệ thống “tự giải quyết hết quá tải máy”. Lập lịch theo thời lượng và kiểm tra/điều độ hữu hạn năng lực có phạm vi và công cụ riêng. Thiếu đúng bộ tham số theo **plant + order type + production supervisor** có thể làm phát sinh lỗi khi tạo hoặc schedule.

### 4.3. Kiểm tra vật tư trước release

Một production order có thể được kiểm tra tại lúc **creation**, **release** hoặc theo thao tác người dùng. Kết quả phụ thuộc:

1. Checking group ở component material master.
2. Checking rule và checking control phù hợp plant, order type, thời điểm.
3. **Scope of check**: loại tồn được tính (unrestricted, quality inspection…), nguồn nhận dự kiến (PO, planned order…), yêu cầu đã giữ chỗ, thời gian xem xét.
4. Chính sách **có chặn release nếu thiếu nguyên liệu/PRT hay không**.

Ví dụ, chỉ xét unrestricted stock khi release có thể cho kết quả thiếu, mặc dù tổng tồn kho còn hàng ở quality inspection. Kết quả kiểm tra thiếu có thể gắn trạng thái **MSPT (Material shortage)**; quy tắc kiểm tra và release quyết định tiếp tục hay bị chặn. **Có check không đồng nghĩa với bắt buộc phải block**; cần kiểm thử bằng một trường hợp thiếu rõ ràng.

### 4.4. Trạng thái và quyền thực hiện giao dịch

Các system status tiêu biểu:

| Trạng thái | Ý nghĩa cần kiểm tra | Lưu ý |
|---|---|---|
| **CRTD** | Lệnh đã tạo | Thường chưa cho phép GI/confirmation/GR cho đến khi release |
| **REL** | Đã release | Cho phép hoạt động thực thi theo cấu hình và quyền; không chứng minh vật tư đã đủ |
| **PCNF** | Xác nhận một phần | Cần xem operation nào, good/scrap/rework và số lượng đã xác nhận |
| **CNF** | Xác nhận hoàn tất theo logic confirmation | **Không đồng nghĩa** toàn bộ thành phẩm đã vào kho |
| **PDLV / DLV** | Giao/nhập thành phẩm một phần hoặc đủ theo cơ chế delivery | Không dùng làm bằng chứng duy nhất cho việc đã settlement |
| **TECO** | Technically completed | Thông báo kết thúc xử lý tác nghiệp; không phải đóng sổ kế toán hoàn tất trong mọi trường hợp |
| **CLSD** | Closed | Đóng lệnh theo điều kiện và quy trình; cần đối chiếu số dư/settlement liên quan |

Trong các hệ thống sản xuất điển hình, user status profile có thể tạo kiểm soát bổ sung như “chờ QA” hoặc “chặn GR đến khi xác nhận xong”; nhưng **user status không được nhầm với system status**. Một production order có thể đồng thời mang nhiều trạng thái; không nên diễn giải bảng như một chuỗi đơn tuyến bắt buộc.

### 4.5. Xác nhận sản lượng (confirmation) và chuyển động hàng

Production order cần phân biệt ba sự kiện:

- **Goods issue (GI)** nguyên vật liệu cho order, ví dụ movement type **261** trong quy trình thông dụng. Có thể ghi thủ công hoặc được trigger tự động bởi backflush tùy cách gán component, operation, material master và cơ chế xác nhận.
- **Confirmation** của operation/order: cập nhật good yield, scrap, rework, actual work/time, progress. Thời điểm xác nhận và thời điểm goods movement có thể khác nhau.
- **Goods receipt (GR)** thành phẩm, ví dụ movement type **101** trong quy trình thông dụng. Có thể ghi thủ công hoặc được kích hoạt tự động theo production scheduling profile/thiết kế xác nhận.

**Operation control key** có ảnh hưởng đến thao tác nào cần xác nhận, external processing, costing/capacity relevancy… nhưng không thay thế cấu hình order type. **Backflush** không chỉ là một checkbox “trên order type”; cần kiểm tra cả dữ liệu component và điều kiện post.

Nếu automatic GI/GR bị lỗi, một confirmation có thể đã được lưu nhưng hàng chưa được post tương ứng; phải xem log lỗi và danh sách chuyển động hàng còn chờ. Không được lấy good yield của confirmation làm số tồn kho đã ghi nhận nếu GR chưa thành công.

### 4.6. Costing, WIP và settlement

Từ góc độ FI/CO, production order thường là **cost object** cho sản xuất theo lệnh (*product cost by order*), trừ trường hợp doanh nghiệp sử dụng **product cost collector**/costing theo kỳ hoặc thiết kế khác.

- **Planned/preliminary costing:** tính chi phí dự kiến từ lượng component, giá vật tư, hoạt động của work center, overhead… theo costing variant và valuation variant áp dụng.
- **Actual cost:** ghi nhận theo các giao dịch phát sinh, ví dụ xuất nguyên vật liệu, ghi nhận giờ công/hoạt động, dịch vụ và overhead tùy cấu hình.
- **WIP/variance:** phương pháp và thời điểm xác định phụ thuộc phương án production accounting, đối tượng chi phí, trạng thái và cấu hình. S/4HANA có các lựa chọn **event-based** hoặc **period-end/manual** phù hợp phiên bản/phạm vi giải pháp.
- **Settlement rule/profile:** xác định cách phân phối số dư chi phí cho đối tượng nhận; trong sản xuất cho tồn kho, vật tư thành phẩm thường là đối tượng nhận theo thiết kế thích hợp, nhưng không mặc định mọi order type có cùng quy tắc.

Trong mô hình order-based costing thường gặp, **default settlement rule PP1** tương ứng xử lý full settlement; nếu sử dụng product cost collector, cấu hình có thể dùng **PP2 (periodic)** và chi phí được tập hợp trên collector. Không áp dụng PP1/PP2 máy móc khi chưa xác định mô hình Product Cost Controlling của dự án.

**Tác động liên phân hệ:** Chọn sai order type/costing variant có thể khiến cùng một BOM/routing được định giá khác hoặc không lấy được settlement rule phù hợp. Lỗi này xuất hiện khi kế toán kỳ cuối, dù các bước sản xuất vật lý đã chạy.

## 5. Cơ chế xác định order type khi tạo lệnh

Order type có thể được người dùng chọn khi **tạo thủ công** hoặc được hệ thống đề xuất khi **chuyển đổi planned order**. Nguồn xác định có thể phụ thuộc **production scheduling profile**, **MRP group**, cấu hình MRP theo plant và tình huống tích hợp PP/DS. Thứ tự ưu tiên không nên suy đoán cho mọi quy trình; ví dụ SAP có quy tắc xác định cụ thể khi **chuyển planned order từ PP/DS**.

Điểm kiểm chứng của SAP Functional:

1. Trên material, xác nhận plant, production supervisor, MRP group và production scheduling profile được gán.
2. Tại luồng tạo lệnh đang thử (manual CO01, conversion từ MRP, PP/DS, mass conversion…), ghi lại **nguồn** và **order type thực tế**.
3. Nếu chạy nhiều plant, kiểm tra tham số cặp **plant–order type** và quyền sử dụng order type tại mỗi plant.
4. Với order đã được tạo, kiểm tra **dữ liệu header đã lưu** thay vì chỉ đoán từ cấu hình hiện tại, vì lệnh có thể đã được tạo trước khi transport thay đổi.

Đặc biệt, production scheduling profile có thể được gán trực tiếp vào material hoặc thông qua production supervisor. Khi cả hai tồn tại, profile gán **trực tiếp vào material** có độ ưu tiên cao hơn trong trường hợp được SAP mô tả cho production order.

## 6. Quy trình thực thi mẫu và nơi order type phát huy tác dụng

~~~mermaid
flowchart TD
    A["Planned order từ MRP hoặc yêu cầu tạo thủ công"] --> B["Xác định order type + plant"]
    B --> C["Áp dụng order type / tham số phụ thuộc plant"]
    C --> D["Chọn production version, BOM, routing; tính plan costs"]
    D --> E["Scheduling + kiểm tra vật tư/năng lực"]
    E --> F{"Đủ điều kiện release?"}
    F -- "Chưa" --> G["Khắc phục shortage, master data hoặc điều kiện phê duyệt"]
    G --> E
    F -- "Đủ" --> H["REL — release production order"]
    H --> I["GI nguyên liệu 261 (thủ công/backflush)"]
    I --> J["Confirmation: good, scrap, activity time"]
    J --> K["GR thành phẩm 101 (thủ công/tự động)"]
    K --> L["Đối chiếu actual, xử lý TECO/WIP/variance/settlement"]
~~~

Luồng trên mô tả tình huống điển hình, **không áp đặt thứ tự cứng** giữa mọi GI, confirmation và GR. Một số quy trình có thể ghi nhận từng phần, backflush khi xác nhận, GR ở nhiều đợt hoặc đưa QA/EWM vào giữa. Kiểm thử phải bám luồng đã được doanh nghiệp phê duyệt.

| Thời điểm | Bằng chứng cần chụp | Điều gì có thể do cấu hình điều khiển? |
|---|---|---|
| Tạo production order | Header AUART, plant, material, qty, order number; component/operation | Order type, number range, production version, routing/BOM selection, costing |
| Lập lịch | Basic/scheduled dates, capacity requirements | Scheduling parameters, work center, operation durations, calendars |
| Kiểm tra/release | Availability log, shortage list, CRTD/REL, user status | Checking control, checking rule/scope, profile tự release, status authorization |
| Xuất nguyên vật liệu | Material documents theo order và component, qty/UoM | Backflush, stock/batch restrictions, warehouse integration |
| Xác nhận sản xuất | Operation, yield, scrap, time, confirmation number | Confirmation parameters, control key, trigger goods movement |
| Nhập thành phẩm | Material document GR, qty, batch, stock type | Automatic GR/profile, QM inspection, movement type và quản lý kho |
| Kết thúc/CO | Actual costs, order balance, settlement rule, WIP/variance | Costing/settlement setting, status, sự kiện hạch toán và kết chuyển |

## 7. Tình huống cấu hình và tính toán kiểm chứng

### 7.1. Đề bài giả lập

Nhà máy **1010** cần sản xuất **100 EA** thành phẩm **FG-100**. Giả sử order type **ZP01**, plan date thuộc hiệu lực của production version **0001**, routing gồm thao tác lắp ráp và kiểm tra cuối. Mô hình dữ liệu:

| Thành phần | Dự toán cho 1 FG-100 | Giá giả lập | Lượng cho lệnh 100 EA | Thành tiền dự kiến |
|---|---:|---:|---:|---:|
| RM-A | 2 EA | 15.000 VND/EA | 200 EA | 3.000.000 VND |
| RM-B | 0,5 KG | 20.000 VND/KG | 50 KG | 1.000.000 VND |
| Hoạt động máy/nhân công | 8 giờ/lệnh | 100.000 VND/giờ | 8 giờ | 800.000 VND |
| **Tổng** | | | | **4.800.000 VND** |

Giả định: không có overhead, phí gia công ngoài, chênh lệch tỷ giá, định giá khác hay hao hụt BOM trong mô hình tính tay; giá dùng để giải thích, **không suy ra là actual price do SAP ghi nhận**.

**Thông số cấu hình mục tiêu, chỉ để lập test case:**

- ZP01 được khai báo là production order type phù hợp; số lệnh tự cấp theo number range được phép.
- Cặp **plant 1010 / ZP01** tự chọn production version hợp lệ và tính planned cost theo costing setup được chỉ định.
- Tại release, yêu cầu kiểm tra nguyên liệu; nếu thiếu sẽ **chặn release** (cần cấu hình checking control tương ứng).
- Production scheduling profile được chọn **không tự release** và **không tự GR**, để kiểm thử riêng hai bước.
- Cost object là **production order**; tạo được settlement rule thích hợp. Các giá trị cụ thể phải được chuyên gia CO xác nhận ở môi trường kiểm thử.

### 7.2. Kết quả kỳ vọng trước khi thực thi

1. Tạo production order số lượng **100 EA**, order type **ZP01**, plant **1010**, production version **0001**.
2. Components sau BOM explosion: **RM-A = 200 EA** và **RM-B = 50 KG**.
3. Planned cost theo bảng = 3.000.000 + 1.000.000 + 800.000 = **4.800.000 VND**.
4. Nếu thiếu RM-A theo phạm vi kiểm tra đã quy định: lệnh **không được release**; nếu đủ: lệnh chuyển **REL** khi người dùng thực hiện release.
5. Vì profile được giả định không tự GR, lưu confirmation **không thể được coi là bằng chứng** của GR; cần kiểm tra chứng từ nhập kho riêng.

### 7.3. Dữ liệu actual cho một đợt sản xuất

Giả sử lệnh hoàn thành với **96 EA đạt** và **4 EA scrap**, đồng thời có các sự kiện:

| Sự kiện thực tế | Khối lượng | Diễn giải đối chiếu |
|---|---:|---|
| Goods issue RM-A | 210 EA | Cao hơn định mức dự toán cho lệnh 10 EA |
| Goods issue RM-B | 47,5 KG | Thấp hơn định mức dự toán cho lệnh 2,5 KG |
| Confirmation hoạt động | 9,5 giờ | Cao hơn dự toán 1,5 giờ |
| Good yield đã xác nhận | 96 EA | Cần xác nhận số lượng good đã nhập kho tương ứng |
| Scrap đã xác nhận | 4 EA | Không được cộng vào good GR |
| Goods receipt thành phẩm thực tế | 96 EA | Chỉ tính là tồn thực nhận nếu chứng từ GR post thành công |

**Tính tay theo đúng đơn giá giả định:**

- RM-A actual mô phỏng = 210 × 15.000 = **3.150.000 VND**.
- RM-B actual mô phỏng = 47,5 × 20.000 = **950.000 VND**.
- Hoạt động actual mô phỏng = 9,5 × 100.000 = **950.000 VND**.
- **Tổng chi phí actual theo mô hình đơn giản = 5.050.000 VND**.
- Chênh lệch số học so tổng planned 4.800.000 = **+250.000 VND**; mức tăng chi phí tuyệt đối ≠ kết quả **variance category** mà SAP xác định khi phân tích sản lượng thực tế, giá trị GR và nguyên tắc valuation/settlement.

Trong hệ thống SAP thực tế, controller phải đối chiếu số đã post bằng chứng từ FI/CO và quy tắc định giá. Nếu GR 96 EA được valuate với giá chuẩn, lệnh có thể có credit từ GR và dư nợ phải xử lý theo WIP/variance/settlement; **không thể kết luận số dư 250.000 VND** chỉ từ bảng mô phỏng trên.

### 7.4. So hai order type để tìm nguyên nhân

Cùng FG-100 và plant 1010, hãy tưởng tượng order type **ZR01** cho sửa chữa:

- Một phần vật tư thực tế sẽ được gán thủ công nếu không dùng BOM chuẩn, nhưng vẫn phải tuân thủ chính sách đã thiết kế.
- Lệnh phải có user status **QA_PENDING** cho đến khi người có thẩm quyền chấp thuận; user status **chỉ là ví dụ tên**, muốn chặn release phải cấu hình business transaction control đúng.
- Giá trị/đối tượng nhận chi phí có thể khác, do vậy phải được FI/CO duyệt từ đầu.

Tạo hai lệnh có cùng số lượng nhưng khác order type rồi so sánh routing, các component, thời điểm release và rule settlement. **Sự khác biệt không tự chứng minh do order type**: phải so lại plant–type customizing, profile, production version, status và master data được copy.

## 8. Quy trình kiểm thử cấu hình theo dạng Given–When–Then

| ID | Given — điều kiện | When — thao tác | Then — tiêu chí đạt |
|---|---|---|---|
| **PP-OT-01** | ZP01 hợp lệ, plant 1010, material FG-100 có production version 0001 còn hiệu lực | Tạo order 100 EA | Header đúng AUART/plant, số lệnh cấp hợp lệ, đúng BOM/routing |
| **PP-OT-02** | Hai production versions có dải lot size hoặc hiệu lực khác | Tạo lệnh ở các mức lượng/ngày khác nhau | Hệ thống chọn hoặc yêu cầu chọn version theo quy tắc đã cấu hình |
| **PP-OT-03** | Component thiếu tồn khả dụng tại thời điểm release | Kiểm tra và release | Thiếu hiển thị đúng; release được chặn nếu chính sách yêu cầu block |
| **PP-OT-04** | Material đủ, profile không auto release | Lưu lệnh mới | Ban đầu CRTD; chỉ thành REL sau thao tác release |
| **PP-OT-05** | Lệnh đã REL, manual GI theo thiết kế | Post RM-A 210 EA và RM-B 47,5 KG | Material documents đúng order/component/UoM; không post trùng |
| **PP-OT-06** | Operation cho phép confirmation | Xác nhận 96 good/4 scrap và 9,5 giờ | Confirmation, operation status và activity values được lưu chính xác |
| **PP-OT-07** | Không bật automatic GR | Hoàn tất confirmation | Không tự sinh GR; sau post GR 96 EA mới có material document và tồn theo stock type |
| **PP-OT-08** | Có costing và settlement rule hợp lệ | Xem planned/actual cost, TECO và quy trình kết kỳ | Có thể giải thích mọi debit/credit và receiver; kết quả theo mô hình CO đang dùng |
| **PP-OT-09** | Order type/plant 1010 và 1020 có tham số khác | Tạo cùng material ở cả hai plant (đủ master data) | Khác biệt chỉ xuất hiện đúng nơi cấu hình từng plant quy định |
| **PP-OT-10** | Lệnh đã tạo trước khi thay đổi customizing | Tạo thêm lệnh mới sau transport | Ghi rõ thuộc tính nào chỉ áp dụng lệnh mới, thuộc tính nào cần thao tác re-read/reset; không giả định lệnh cũ tự đổi |

**Bằng chứng UAT nên lưu:** order number, material/plant/order type, production version, planned/actual component list, status log, kiểm tra tồn, operation confirmation, material document, posting date, giá trị FI/CO và bước đóng lỗi có owner. Dùng cùng bộ dữ liệu trước và sau thay đổi để phân biệt lỗi cấu hình với biến động thực tế.

## 9. Hướng dẫn chẩn đoán lỗi phổ biến

### Lỗi 1 — “Đã định nghĩa ZP01 nhưng không tạo được lệnh tại plant 1010”

**Khả năng:** thiếu thiết lập cặp plant–type, scheduling parameters, production version/BOM/routing không hợp lệ, dữ liệu material không đủ hoặc vai trò người dùng chưa được cấp phép. **Cách tìm:** ghi chính xác thông báo lỗi; kiểm tra màn hình order header và trạng thái master data; xác nhận nơi khai báo theo plant, order type và production supervisor; sửa nguyên nhân nhỏ nhất rồi test lại.

### Lỗi 2 — “Vừa lưu production order đã REL, dù muốn phê duyệt trước”

**Khả năng:** production scheduling profile kích hoạt **automatic release**. Kiểm tra profile được lấy từ material hay production supervisor, phân biệt với user status của order type. Nếu muốn kiểm soát QA, cần xác định liệu status chặn release đã được cấu hình và có đang áp dụng hay không.

### Lỗi 3 — “Kho báo thiếu nguyên liệu nhưng order vẫn release”

**Khả năng:** checking control chỉ cảnh báo, không chặn; checking rule tính cả nguồn nhận dự kiến hoặc stock type mà người dùng không xét; check chưa chạy tại release. So lại **checking group + checking rule + scope**, missing-parts log và cấu hình chính sách release.

### Lỗi 4 — “BOM sau chuyển planned order khác BOM chuẩn”

**Khả năng:** planned order đã xác định production version cũ, order không re-explode, BOM master đã đổi hiệu lực hoặc order quantity rơi vào lot-size range khác. Không sửa trực tiếp hàng loạt component trước khi chứng minh nguồn chọn BOM.

### Lỗi 5 — “Confirmation đúng nhưng kho không tăng”

**Khả năng:** automatic GR không bật, goods movement báo lỗi, batch/QM/warehouse step còn chờ, hoặc GR về loại tồn khác. Đối chiếu **confirmation record**, **material document 101**, loại tồn, batch và log cập nhật; tránh tạo 101 trùng nếu đã có chứng từ xử lý sau.

### Lỗi 6 — “Order sản xuất xong nhưng kế toán không settle được”

**Khả năng:** thiếu/không hợp lệ settlement rule, settlement profile không cho phép receiver, còn lỗi actual posting, WIP/variance chưa xử lý đúng mô hình hoặc trạng thái/chốt kỳ chưa phù hợp. Cần phối hợp PP–FI/CO và kiểm tra loại cost object (order so với product cost collector).

## 10. Quy tắc thay đổi cấu hình an toàn

Một thay đổi order type có thể ảnh hưởng nhiều nghiệp vụ đồng thời. Trước transport:

1. **Chốt yêu cầu nghiệp vụ** bằng hành vi có thể quan sát: “chặn release khi RM-A thiếu 20 EA” rõ ràng hơn “siết kiểm soát”.
2. **Vẽ quan hệ phụ thuộc** order type → plant–type → scheduling/checking/confirmation/profile → master data → FI/CO.
3. **Phân biệt phạm vi chuyển đổi:** order mới, order đã CRTD, order đã REL, order có goods movements và order đã TECO không phải lúc nào cũng chịu tác động giống nhau.
4. **Kiểm chứng cả trường hợp thuận và nghịch:** đủ/thiếu vật tư, có/không production version, normal/rework, confirmation có/không backflush, GR thủ công/tự động.
5. **Theo dõi tác động đối soát:** BOM quantity và reservation, planned/actual costs, lệnh đã post, quá trình đóng kỳ, chứng từ kế toán.
6. **Ghi nhận owner và vận hành sau triển khai:** PP sở hữu logic sản xuất; MM/Warehouse sở hữu luồng nguyên vật liệu; FI/CO sở hữu định giá và settlement; QM điều phối kiểm soát chất lượng.

Không dùng một order type mới để “né” lỗi dữ liệu chủ nếu những lệnh tương tự vẫn dùng chung BOM/routing sai; thay đổi đó có thể khiến sai lệch tài chính khó truy vết hơn.

## 11. Bài tập tự kiểm tra

### Phần A — Xác định đúng nguồn điều khiển

Điền nhóm cấu hình/dữ liệu chính cho mỗi tình huống:

1. Lệnh ZP01 ở plant 1010 chọn đúng BOM nhưng ở plant 1020 không chọn được routing.
2. Lệnh được release tự động ngay sau khi tạo, chỉ xảy ra với một nhóm material.
3. Thiếu component trong quality inspection stock nhưng release vẫn thành công.
4. Confirmation 100 EA được lưu, goods receipt chỉ 96 EA.
5. Một order type dùng costing theo lệnh, một type khác dùng product cost collector.
6. Order đã TECO nhưng còn dư chi phí và chưa thể CLSD.

### Phần B — Tính toán và lập luận

Với dữ liệu ở mục 7:

1. Planned component quantities của RM-A và RM-B cho 100 EA FG-100 là bao nhiêu?
2. Kết quả mô phỏng chênh lệch chi phí actual so planned là bao nhiêu VND? Chỉ ra từng yếu tố.
3. Nếu có confirmation **96 good + 4 scrap**, hệ thống có thể tự kết luận đã ghi nhận GR **96 EA** không? Cần bằng chứng gì?
4. Khi chuyển planned order thành production order mà BOM master mới thêm một component, làm sao xác định hệ thống có dùng BOM mới?
5. Nếu người dùng muốn “không cho release khi RM-A thiếu”, nên ưu tiên kiểm tra nhóm cấu hình nào và bằng ca kiểm thử nào?

<details>
<summary><strong>Đáp án để tự đối chiếu</strong></summary>

**Phần A**

1. Đối chiếu **plant–order type**, production version, routing selection, dữ liệu routing/work center/production supervisor ở plant 1020.
2. Kiểm tra **production scheduling profile** gán trực tiếp material hoặc theo production supervisor.
3. Kiểm tra **checking control**, checking group/rule/scope và chính sách release; không mặc định phải block.
4. Kiểm tra goods movements, automatic GR/manual GR, quality stock và log lỗi; confirmation không thay chứng từ GR.
5. Kiểm tra **costing/settlement** và chọn mô hình cost object: production order so với product cost collector.
6. Kiểm tra WIP/variance/settlement rule, số dư, posting, period control và các điều kiện đóng lệnh theo mô hình FI/CO.

**Phần B**

1. **RM-A 200 EA**, **RM-B 50 KG**.
2. RM-A **+150.000 VND**, RM-B **−50.000 VND**, hoạt động **+150.000 VND**; tổng **+250.000 VND** theo đơn giá và giả định tính tay. Đây chưa phải chi tiết variance SAP.
3. **Không.** Phải có material document GR thành công và đối chiếu đúng material/plant/order, số lượng, stock type, batch nếu có.
4. Kiểm tra production version, BOM explosion/re-read khi conversion và component thực có trong order; ngày hiệu lực và lot-size range.
5. **Define Checking Control** tại **order release** cho đúng plant–order type; kết hợp checking group/rule/scope. Tạo ca RM-A thiếu có thể tái lập rồi kiểm chứng lệnh bị block.

</details>

## 12. Checklist kiểm chứng cuối bài cho SAP Functional

Một cấu hình order type được coi là có thể nghiệm thu khi người kiểm thử trả lời có bằng chứng cho mọi câu sau:

- **Định tuyến:** Vì sao production order lấy đúng **AUART** và đúng plant?
- **Dữ liệu sản xuất:** Production version, BOM, routing/operations và component quantities có đúng hiệu lực, số lượng và đơn vị?
- **Điều độ:** Ngày scheduled và nhu cầu năng lực có logic theo routing/work center và tham số tương ứng?
- **Release:** Kiểm tra vật tư có diễn ra đúng thời điểm; các điều kiện block/allow release có đúng quyết định nghiệp vụ?
- **Thực thi:** GI, confirmation và GR có chứng từ độc lập, số lượng thực đúng và không post trùng?
- **Trạng thái:** Hành vi CRTD/REL/CNF/DLV/TECO/CLSD có giải thích được theo system/user status?
- **Chi phí:** Planned cost, actual postings, settlement rule, WIP/variance và receiver có khớp phương án FI/CO đã duyệt?
- **Thay đổi:** Có chứng minh được khác biệt giữa lệnh mới và lệnh cũ khi transport cấu hình?

**Kết luận nghiệp vụ:** Order type là cơ sở điều khiển cách một production order được tạo và vận hành; muốn kiểm chứng đúng phải nhìn **tập tham số liên quan cùng dữ liệu chủ, chứng từ và kế toán**. Sự giống nhau về vật tư/số lượng không bảo đảm hai lệnh có quy trình, trạng thái hoặc kết quả chi phí giống nhau.

## 13. Tài liệu SAP chính thức để tra cứu thêm

- [SAP Learning — Detailing a Production Order](https://learning.sap.com/courses/explaining-scenarios-in-production-accounting/detailing-a-production-order_e9c2431d-15a6-41d7-aa05-e8c4cf07db5f): cấu trúc production order, order type, production version, planned/actual costing, settlement và statuses.
- [SAP Learning — Using a Production Order and Product Cost Collector](https://learning.sap.com/courses/cost-object-controlling-in-sap-s-4hana/using-a-production-order-and-product-cost-collector): phân biệt chi phí theo lệnh và product cost collector; tham chiếu OPJH/OPL8, PP1/PP2.
- [SAP Learning — Analyzing Master Data Selection](https://learning.sap.com/courses/manage-production-orders-in-sap-s-4hana-manufacturing/analyzing-master-data-selection): lựa chọn production version/BOM/routing và chuyển planned order.
- [SAP Learning — Analyzing a Production Scheduling Profile](https://learning.sap.com/courses/manage-production-orders-in-sap-s-4hana-manufacturing/analyzing-a-production-scheduling-profile): tự release, printing, scheduling, automatic GR, ưu tiên profile ở material.
- [SAP Learning — Configuring Production Order Scheduling](https://learning.sap.com/courses/configuring-sap-s-4hana-cloud-public-edition-manufacturing-execution/configuring-production-order-scheduling_fa0ec75d-a403-486e-a8ec-1496e20e24b4): scheduling parameters theo plant/order type/production supervisor.
- [SAP Learning — Configuring Material Availability Checks for Production Orders](https://learning.sap.com/courses/configuring-sap-s-4hana-cloud-public-edition-manufacturing-execution/configuring-material-availability-checks-for-production-orders_f4e899c7-b3f6-4748-928c-3579439b52dc): checking control, checking group/rule, scope of check và chính sách block release.
- [SAP Learning — Stating the Functionality of System and User Statuses](https://learning.sap.com/courses/manage-production-orders-in-sap-s-4hana-manufacturing/stating-the-functionality-of-system-and-user-statuses): CRTD/REL, quyền thao tác và chặn nghiệp vụ qua user status.
- [SAP Learning — Processing Production Orders](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/production-order-processing_b61dc067-bab8-461e-aa8a-2331d7d04bf4): creation, release, GI, confirmation, GR.
- [SAP Help — Define Order-Type-Dependent Parameters for Production Orders](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e296651f454c4284ade361292c633d69/441ba47d6c984831abc4f1d93cdceecb.html): hoạt động cấu hình dưới Shop Floor Control và các trường phụ thuộc plant/order type.
- [SAP Help — Determination of Order Type and Order Category (PP/DS)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f899ce30af9044299d573ea30b533f1c/ab39c95360267614e10000000a174cb4.html): thứ tự xác định order type khi chuyển planned order từ PP/DS.

**Lưu ý phiên bản:** Tên trường, app, business configuration activity, hành vi postings và phạm vi cho phép tùy SAP S/4HANA release/edition và thiết kế thực tế. Đối chiếu SAP Help đúng phiên bản đang chạy trước khi áp dụng một thông số production vào môi trường nghiệp vụ.
