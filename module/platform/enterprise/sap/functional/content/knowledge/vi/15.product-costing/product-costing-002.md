# Costing variant, valuation variant và các yếu tố điều khiển phép tính

Cùng một thành phẩm, cùng nhà máy và cùng BOM vẫn có thể cho ra hai giá thành khác nhau. Một phép tính lấy planned price, phép khác lấy standard price; một phép tính dùng giờ máy kế hoạch, phép khác chuyển nguyên chi phí từ cost estimate cũ. Nếu chỉ so tổng cuối, người kiểm tra khó biết chênh lệch là chủ đích hay lỗi cấu hình.

Trong SAP Product Cost Planning, **costing variant là bộ điều phối tham số**, còn **valuation variant xác định cách định giá các đầu vào và liên kết tính overhead theo cấu hình**. Muốn giải thích một kết quả, cần truy cả nguồn lượng, nguồn giá, thời điểm, lot size, dữ liệu được tái sử dụng và cách phân loại chi phí.

Bài tập trung vào material cost estimate với quantity structure trong CO-PC-PCP. Ví dụ số liệu trong bài là tình huống giả lập tự chứa PCV-02, không phải dữ liệu hệ thống thực tế. Các mã cấu hình minh họa cần được map vào môi trường thử; bài không tuyên bố đã cấu hình, chạy costing hoặc release giá trên một tenant thật.

## 1. Phạm vi và mục tiêu

### 1.1. Những câu hỏi cần trả lời

Sau bài này, người học có thể:

- Phân biệt costing variant, costing type, valuation variant, costing version và valuation view.
- Giải thích chiến lược tìm giá theo thứ tự, ngày định giá và phạm vi plant.
- Kiểm BOM/routing hoặc production version thực sự được chọn.
- Phân biệt quantity structure date, valuation date và kỳ hiệu lực cost estimate.
- Đọc ảnh hưởng của costing lot size, fixed/setup quantity, price unit và đơn vị tính.
- Nhận biết transfer control hoặc reference costing làm dữ liệu không được tính mới như dự kiến.
- Truy overhead từ costing sheet về base, rate và điều kiện.
- Thiết kế kiểm thử thay đổi một yếu tố, đối chiếu itemization và cost component split.
- Phân biệt tính/lưu cost estimate với marking/release hay cập nhật giá.
- Ghi rõ giới hạn theo edition, release và Universal Parallel Accounting nếu áp dụng.

Không coi một tên variant có chữ “standard” là bằng chứng kết quả được phép cập nhật standard price. Cần kiểm các cấu phần và điều kiện cập nhật thực tế.

### 1.2. Các biến thể sản phẩm cần phân biệt

| Phạm vi | Cách áp dụng bài |
|---|---|
| SAP ERP/ECC hoặc S/4HANA theo mô hình Product Cost Planning truyền thống | Dùng khái niệm costing type, valuation, version, quantity structure, transfer và update theo cấu hình thực tế |
| S/4HANA Cloud Public Edition | Dùng configuration activity và nội dung được cung cấp trong scope/release, không mặc định có toàn bộ quyền Customizing như on-premise |
| S/4HANA có Universal Parallel Accounting — UPA | Ghi thêm ledger, valuation view, plan category/cost rates và biến thể được hỗ trợ |
| Unit costing, sales order costing hoặc preliminary order costing | Một số khái niệm dùng chung nhưng đối tượng, defaults và update khác; không áp nguyên bài vật liệu |
| SAP Product Lifecycle Costing | Là giải pháp khác; không dùng hướng dẫn giá/lot size của PLC để kết luận hành vi CO-PC-PCP |

Tên app, transaction và cấu hình có thể thay đổi theo release. Trước thực hành, điền product, edition, release, valuation approach, ledger nếu có và app/tool thực tế. Không lấy mã variant mẫu của một tài liệu để áp vào mọi hệ thống.

## 2. Costing variant là bộ điều phối

### 2.1. Các nhóm tham số

Một costing variant có thể tham chiếu hoặc chứa các nhóm điều khiển sau, tùy phương pháp và sản phẩm:

| Nhóm | Câu hỏi nghiệp vụ | Tác động cần kiểm |
|---|---|---|
| Costing type | Tính để làm gì, cập nhật gì? | Loại cost estimate, valuation view và khả năng price update |
| Valuation variant | Lấy giá ở đâu? | Giá material, activity, external processing/subcontracting và overhead |
| Date control | Dùng những ngày nào? | Ngày cấu trúc, ngày giá và kỳ hiệu lực |
| Quantity structure control | Lấy BOM/routing nào? | Alternative, usage, selection và quantity structure hợp lệ |
| Transfer control | Có dùng kết quả costing đã có không? | Tái sử dụng cost estimate cùng plant/khác plant theo quy tắc |
| Reference variant khi được hỗ trợ | Dựa cấu trúc cost estimate nào? | Dùng cấu trúc tham chiếu thay vì explode lại theo cách thông thường |
| Additive costs và tùy chọn khác | Có cộng khoản bổ sung không? | Giá trị, overhead base và rollup theo cấu hình |
| Lot-size/default/control settings | Quy mô tính và quyền thay tham số | Lượng, setup/fixed costs, khả năng override |

SAP giới thiệu vai trò tổng thể của costing variant và các loại cost estimate trong [Explaining the Costing Variant](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/explaining-the-costing-variant). Không phải mọi tham số được dùng giống nhau trong mọi phương pháp costing.

### 2.2. Sơ đồ truy nguyên

~~~text
Costing variant
  ├─ Costing type → mục đích, valuation view, khả năng update
  ├─ Valuation variant → nguồn giá và costing sheet
  ├─ Date control → ngày đề xuất, quyền sửa ngày
  ├─ Quantity structure control → cấu trúc lượng được chọn
  ├─ Transfer control → kết quả cũ được tái sử dụng
  └─ Reference/additive/lot-size settings theo phạm vi

Dữ liệu chủ + tham số lúc chạy + giá/rate + quy tắc nêu trên
  → itemization
  → cost component split
  → kết quả cost estimate

Phân tích/duyệt và bước cập nhật riêng nếu được phép
  → planned price hoặc standard price theo quy trình
~~~

Một thay đổi valuation variant có thể không làm mọi cấp BOM được tính lại nếu transfer control vẫn lấy kết quả cũ. Một thay đổi ngày có thể làm cả lượng và giá đổi nếu người chạy đổi đồng thời các trường ngày. Phải xem tham số hiệu lực của lần chạy, không chỉ ảnh cấu hình variant.

### 2.3. Những đối tượng tên gần giống nhưng khác nhau

| Thuật ngữ | Ý nghĩa | Không nên đồng nhất với |
|---|---|---|
| Costing variant | Bộ tham số tạo phép tính | Mã phiên bản kết quả |
| Valuation variant | Quy tắc chọn/định giá đầu vào và overhead liên quan | Phương pháp price control S/V của material |
| Costing type | Mục đích và điều khiển update/valuation theo sản phẩm | Valuation strategy của RM cụ thể |
| Costing version | Một chiều phân biệt cost estimate theo thiết kế và khóa lưu | Plan/actual version của activity price |
| Activity price version/plan category | Nguồn số liệu rate được định giá | Costing version của material |
| Valuation view | Góc nhìn legal/group/profit-center tùy giải pháp | Tên valuation variant |
| Ledger | Sổ theo mô hình kế toán hỗ trợ | Currency hoặc plant |
| Cost component structure | Phân loại/tách chi phí | BOM hoặc costing sheet |
| Costing sheet | Base, rate, điều kiện và overhead | Toàn bộ costing variant |
| Material price control | S hoặc V và cách định giá tồn kho theo cấu hình | Thứ tự chiến lược định giá trong mọi cost estimate |

Đặc biệt, material có price control S không có nghĩa mọi valuation variant bắt buộc luôn lấy standard price cho component đó. Kết quả phụ thuộc strategy, procurement/rollup/transfer và dữ liệu hợp lệ.

## 3. Costing type: mục đích và giới hạn cập nhật

### 3.1. Quyết định đầu ra trước khi chọn nguồn giá

Trước cấu hình, chốt câu hỏi:

- Đây là standard cost estimate phục vụ giá chuẩn?
- Là phép tính phân tích thay đổi kỹ thuật?
- Là current/modified/inventory cost estimate theo thiết kế?
- Chỉ lưu để so sánh hay được cập nhật một price field?
- Có ledger/valuation view cụ thể không?

Sau đó mới chọn costing type và valuation logic phù hợp. Không dùng một variant có quyền cập nhật giá tồn kho chỉ vì nó “đang có sẵn” cho bài what-if.

Costing type không phải nút duyệt kết quả. Nó xác định mục đích và khả năng update theo cấu hình; người dùng vẫn phải đáp ứng điều kiện, quyền và quy trình cập nhật tương ứng.

### 3.2. Tính toán, lưu, marking và release khác nhau

| Bước | Ý nghĩa cần phân biệt |
|---|---|
| Calculate | Tạo quantity/value/cost theo tham số |
| Save | Lưu cost estimate và thông tin liên quan |
| Analyze | Kiểm itemization, cost components, log và chênh lệch |
| Mark nếu áp dụng | Đưa kết quả standard cost estimate vào bước giá tương lai theo quy trình |
| Release nếu áp dụng | Cập nhật giá hiện hành theo cơ chế được phép |
| Update planned/other prices | Có quy trình/điều kiện riêng; không coi mọi price update giống standard release |

SAP nhấn mạnh việc phân tích trước cập nhật trong [Updating Prices](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/c596d7531a4d414de10000000a174cb4.html). Marking trong luồng chuẩn gắn với cập nhật standard price, không phải bước bắt buộc cho mọi loại giá.

Khi cost estimate được lưu thành công, không tự nói đã đổi giá material hay đã phát sinh bút toán kế toán. Nếu release hoặc price update tạo tác động valuation/accounting trong môi trường cụ thể, kiểm chứng từ và giá sau bước đó riêng.

### 3.3. Kiểm quyền và phạm vi chức năng

Bài thực hành dùng variant phân tích không update giá. Không thực hiện marking/release chỉ để “xem có chạy không”.

Trong triển khai thực, có thể tách người cấu hình, người chạy, người kiểm và người được quyền cập nhật giá theo thiết kế tổ chức. Đây là quyết định kiểm soát cần được phê duyệt, không phải mặc định mọi SAP tenant đã có bốn vai trò đó.

Nếu người chạy không có quyền mở Customizing, họ vẫn cần bản thông số được cung cấp và quyền đọc kết quả đủ cho đối chiếu. Không giải quyết một lỗi tính giá bằng việc cấp quyền quản trị rộng.

## 4. Valuation variant: định giá theo chiến lược

### 4.1. Nó định giá những gì?

Tùy kịch bản, valuation variant điều khiển cách định giá:

- Material component.
- Internal activity.
- Business process nếu sử dụng.
- External activity/external processing.
- Subcontracting.
- Overhead qua costing sheet và các yếu tố liên quan.

Không có một strategy sequence duy nhất áp cho mọi loại item. Material price search khác activity rate search; purchasing source của external processing cũng có điều kiện riêng.

Trong [Configuring the Costing Variant](https://learning.sap.com/courses/product-cost-planning-in-sap-s-4hana/configuring-the-costing-variant), SAP mô tả các nhóm định giá và nguyên tắc tìm nguồn theo chiến lược. Khi vận dụng phải kiểm ngoại lệ theo loại vật liệu/procurement, không chỉ đọc danh sách giá trên material master.

### 4.2. Thứ tự tìm giá không phải phép lấy min/max

Ví dụ chiến lược minh họa:

~~~text
1. Planned price hợp lệ theo tiêu chí đã chọn.
2. Standard price.
3. Moving average price.
~~~

Nếu bước 1 có giá đủ điều kiện, hệ thống dùng giá đó theo strategy; không vì bước 3 thấp hơn mà chọn bước 3. Valuation variant không mặc định tối ưu giá rẻ nhất.

Tên “planned price” ở đây phải được triển khai thành field/strategy cụ thể được sản phẩm hỗ trợ. Planned price 1/2/3, future price, giá theo ngày hoặc purchasing strategy không được gộp thành cùng một nguồn.

Không khẳng định giá bằng 0 luôn được coi là không có giá. Cần kiểm điều kiện chiến lược và xử lý message của sản phẩm; một giá 0 có thể cần điều tra riêng thay vì tự nhảy nguồn tiếp theo.

### 4.3. Fallback phải là chính sách được phép

Giá từ nguồn dự phòng có thể làm phép tính chạy nhưng không đúng mục tiêu. Ví dụ tháng kế hoạch chưa có planned price, valuation variant rơi xuống standard price cũ. Tổng tính được không đồng nghĩa đã dùng giá kế hoạch mới.

Bộ nghiệm thu cần ghi:

| Trường | Nội dung |
|---|---|
| Nguồn ưu tiên | Field/price strategy được duyệt |
| Điều kiện hợp lệ | Date, plant, currency, đơn vị và điều kiện nguồn |
| Nguồn dự phòng | Có được phép dùng không, trong tình huống nào? |
| Message | Cần lỗi, cảnh báo hay chỉ trace theo thiết kế |
| Actual source | Giá và chiến lược thật được dùng |
| Kết luận | Đúng chính sách hay chỉ tính ra được số? |

Không đổi message severity để che thiếu dữ liệu giá mà chưa được nghiệp vụ chấp nhận fallback. Nếu policy bắt buộc planned price, cần phát hiện trường hợp rơi xuống nguồn khác dù cost estimate vẫn tính được.

### 4.4. Plant-specific valuation

Một valuation variant có thể có logic chung và logic theo plant. Trong S/4HANA Cloud Public Edition, SAP nêu cấu hình theo plant được ưu tiên so với entry không phụ thuộc plant. Tham khảo [Configuration of Valuation Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/63652bacb5b2443688fee1ed26f1d38f.html?locale=en-US).

Vì vậy khi P100 cho giá khác P200, cần kiểm entry plant trước khi kết luận master data sai. Ghi rõ plant/valuation area được dùng và mapping tổ chức của hệ thống.

Không mặc định plant luôn đồng nhất với company code hoặc controlling area. Phạm vi valuation thực tế cần được xác nhận theo triển khai.

### 4.5. Price unit, currency và unit of measure

Một price value chỉ có nghĩa khi đi với:

~~~text
Giá trị
Currency
Price unit
Đơn vị giá
Ngày/period
Plant/valuation context
Nguồn/strategy
~~~

Nếu 5.000.000 VND là giá cho 100 KG thì đơn giá là 50.000 VND/KG. Một lượng 200 KG có chi phí 10.000.000, không phải 1.000.000.000.

Khi BOM dùng G nhưng giá dùng KG, phải có conversion hợp lệ; khi activity routing dùng phút nhưng rate dùng giờ, phải quy đổi. Không chữa lỗi đơn vị bằng cách chia tay tổng cuối rồi bỏ qua master data.

Giá ở currency khác cần đúng exchange-rate logic và ngày áp dụng của kịch bản. Không đặt một tỷ giá ví dụ rồi coi đó là mặc định SAP. Case PCV-02 dùng một currency VND để tập trung các yếu tố điều khiển.

## 5. Internal activity: quantity và rate đến từ hai chuỗi

### 5.1. Tách lượng hoạt động khỏi đơn giá hoạt động

Chi phí activity có thể được hiểu ở mức đối chiếu:

~~~text
Activity cost = activity quantity sau công thức/đơn vị
                × activity rate trên price unit tương ứng.
~~~

Lượng đến từ operation/routing, standard values, work center formula và yếu tố liên quan. Rate đến từ cost center/activity type, nguồn kế hoạch/thực tế, version hoặc plan category/ledger theo giải pháp.

Valuation variant chọn logic rate; nó không thay thế routing formula. Tăng giá máy và tăng giờ máy đều làm chi phí tăng nhưng cần sửa ở hai nơi khác nhau.

SAP trình bày hai chuỗi này trong [Valuation of Production Activities](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/0a95d7531a4d414de10000000a174cb4.html).

### 5.2. Phiên bản và thời kỳ của rate

Ghi ít nhất:

- Cost center và activity type.
- Đơn vị activity và price unit.
- Năm/kỳ hoặc ngày tương ứng.
- Plan/actual version trong mô hình truyền thống nếu áp dụng.
- Plan category và ledger nếu dùng mô hình hỗ trợ đó.
- Fixed/variable rate hoặc component liên quan nếu được cung cấp.
- Strategy nào thực sự chọn rate.

Costing version của material không tự là activity planning version. Nếu hai trường cùng hiển thị “01” cũng không được kết luận chúng nối nhau.

Không gọi cost estimate là “actual cost” chỉ vì valuation variant lấy một actual activity rate. Toàn bộ phép tính vẫn có thể đang dùng lượng kế hoạch, giá vật tư kế hoạch và overhead kế hoạch; đó là phép tính có một nguồn rate thực tế, không tự là kết quả actual costing/Material Ledger.

### 5.3. Thiếu rate không được sửa bằng giờ bằng 0

Nếu routing có 25 giờ máy cho lot nhưng chưa có rate, việc đặt operation time bằng 0 để cost estimate hết lỗi sẽ làm mất chi phí thật. Cần xác định thiếu kế hoạch rate, sai version/date, sai center/activity hoặc sai đơn vị.

Ngược lại, rate đúng mà quantity bằng 0 có thể do công thức/standard value/control key/costing relevance. Kiểm nguồn lượng trước khi tăng rate để bù tổng.

Một expected cost phải kèm expected quantity và expected rate. Chỉ ghi tổng “máy 4.000.000” không đủ chẩn đoán hai lỗi bù trừ nhau.

## 6. Date control: ba loại ngày cần đối chiếu riêng

### 6.1. Ngày cấu trúc, ngày giá và kỳ hiệu lực

| Ngày | Điều khiển chính | Ví dụ lỗi |
|---|---|---|
| Quantity structure date | Chọn cấu trúc hợp lệ: BOM, routing và dữ liệu liên quan | Dùng BOM mới trước ngày có hiệu lực |
| Valuation date | Tìm dữ liệu giá/rate hợp lệ theo chiến lược | Lấy giá tháng trước thay cho kỳ kế hoạch |
| Costing date from/to | Kỳ hiệu lực của cost estimate | Tính đúng nhưng gắn sai kỳ sử dụng |

Date control đề xuất các ngày và quy định khả năng người chạy thay đổi theo cấu hình. Ba ngày có thể trùng nhưng không phải một trường duy nhất. SAP mô tả sự khác nhau tại [Costing Dates](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/0395d7531a4d414de10000000a174cb4-284.html).

Ngày tạo cost estimate là thông tin audit, không thay thế valuation date. Một cost estimate tạo tháng 12 vẫn có thể phục vụ kỳ tháng 1 nếu được thiết kế và có dữ liệu hợp lệ.

### 6.2. Mẫu ghi ngày cho một lần chạy

~~~text
Ngày tạo/thực thi:
Costing date from:
Costing date to:
Quantity structure date:
Valuation date:
Date control ID:
Ngày đề xuất ban đầu:
Ngày người dùng đã override:
Căn cứ của override:
~~~

Khi so hai lần, kiểm các giá trị thực sự đã dùng. Một variant giống nhau nhưng người chạy thay valuation date có thể cho giá khác. Một screenshot cấu hình không chứng minh ngày đầu vào chưa bị sửa.

Không dùng tên run “JAN” làm bằng chứng cost estimate thuộc tháng 1. Đọc header của kết quả đã lưu.

### 6.3. Thay một ngày có thể kéo theo nhiều hiệu ứng

Giả sử ngày 01/02 có cả BOM mới và giá mới:

- Chỉ đổi quantity structure date: có thể đổi lượng/BOM/routing.
- Chỉ đổi valuation date: có thể đổi giá/rate.
- Đổi cả hai: tổng chênh gồm tác động lượng, giá và phần tương tác.
- Chỉ đổi validity date không có nghĩa nguồn giá/cấu trúc đã đổi theo cách mong đợi.

Để xác định nguyên nhân, giữ các trường ngày còn lại và chạy các scenario độc lập. Nếu date control không cho thay riêng, tạo môi trường/variant test được hỗ trợ hoặc ghi rõ không tách được hiệu ứng; không giả vờ đã kiểm từng yếu tố.

### 6.4. Kỳ tài chính và calendar

Tháng lịch, posting period, fiscal year và validity không luôn trùng trong mọi company. Case PCV-02 dùng kỳ tháng lịch để tính tay; khi triển khai cần ghi fiscal-year variant và kỳ tương ứng.

Các rate/cost estimate có thể lấy theo period hoặc date tùy strategy. Không diễn giải mọi giá thành một record “ngày nào cũng giống nhau” nếu nguồn giá phụ thuộc kỳ.

## 7. Quantity structure control và các nguồn ghi đè

### 7.1. Costing variant không tự chứa BOM và routing

Quantity structure control quy định cách tìm cấu trúc; BOM/routing/recipe và production version nằm trong dữ liệu Logistics. Kết quả còn phụ thuộc:

- Material/plant và procurement/special procurement.
- Production version nếu được dùng.
- BOM usage, alternative, status và validity.
- Task list type/group/counter, usage, status và validity.
- Lot-size range.
- Costing relevance của item/operation.
- Các giá trị người chạy hoặc master data chỉ định.
- Transfer/reference rules nếu tái sử dụng.

Không sửa valuation variant để chữa thiếu một component do BOM item không relevant to costing. Valuation diễn ra trên những item đã được đưa vào phép tính theo quy tắc.

### 7.2. Kiểm cấu trúc thực tế thay vì cấu hình dự kiến

Đọc từ kết quả/header/itemization:

| Đối tượng | Bằng chứng cần có |
|---|---|
| Header material | Material và plant đúng |
| Production version | Giá trị đã chọn nếu áp dụng |
| BOM | Usage, alternative, validity và component quantity |
| Routing/recipe | Group/counter, operation, standard values/work center |
| Lot-size eligibility | Cấu trúc hợp lệ cho lot thực sự |
| Procurement | In-house/external/stock transfer hoặc xử lý đặc biệt |
| Costing relevance | Item/operation bị chọn hoặc loại có căn cứ |
| Tái sử dụng | Có lấy cost estimate/reference thay vì explode mới không? |

Đừng kết luận “variant Q1 chọn BOM-A” khi kết quả đang dùng production version hoặc một chỉ định trực tiếp khác.

SAP nêu trong mô hình ERP truyền thống rằng dữ liệu ở màn hình đầu có thể ưu tiên so với master data và quantity structure control; master data cũng có thể ưu tiên so với Customizing. Xem [Quantity Structure Control Through the Initial Screen](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/f794d7531a4d414de10000000a174cb4.html?q=CPP4) và [Quantity Structure Control Through the Material Master Record](https://help.sap.com/docs/SAP_ERP_SPV/92419cca24534eaebb91b731261d911a/f494d7531a4d414de10000000a174cb4.html?version=6.18.24). Áp dụng thứ tự và ràng buộc đúng app/release đang dùng.

### 7.3. Không áp một thứ tự chọn production version cho mọi edition

Một tài liệu Cloud có thể có quy tắc hoặc hạn chế nhập production version/BOM khác giao diện ERP cũ. Khi kiểm, ghi:

~~~text
App/tool và release:
Production version có được nhập trực tiếp không?
Có thể chỉ định BOM/routing riêng không?
Material master đang có chỉ định nào?
Quantity structure control đang được dùng?
Kết quả thực tế chọn cấu trúc nào?
~~~

Nếu một production version bị khóa hoặc không hợp lệ theo date/lot range, cần kiểm log và lựa chọn thực tế. Không chỉ thấy mã trong master rồi khẳng định nó đã được dùng.

### 7.4. Scrap, yield và fixed quantity

Lượng định mức thuần không nhất thiết bằng lượng được định giá nếu có scrap, yield, rounding, alternative UoM hoặc fixed quantity. Cần đọc quantity thực tế trong itemization và giải thích nguồn công thức.

PCV-02 giả định không scrap, yield loss hoặc rounding quantity; điều này chỉ để cô lập tác động variant. Không suy hệ thống thực luôn không có các yếu tố đó.

Phân biệt:

- **Fixed/setup quantity theo lot:** không tăng tỷ lệ thuận với sản lượng trong giả định đã cho.
- **Fixed/variable cost split của rate:** phân tách chi phí trong đơn giá hoạt động.
- **BOM fixed quantity indicator:** điều khiển lượng component theo cơ chế của BOM.

Ba khái niệm đều có thể dùng chữ “fixed” nhưng không thay thế nhau. Một setup 2 giờ/lot có thể được định giá bằng rate có cả fixed và variable portions; không tự coi toàn bộ nó là fixed cost accounting.

## 8. Costing lot size, base quantity và giá trên một đơn vị

### 8.1. Các mẫu số cần xác định

| Mẫu số | Vai trò |
|---|---|
| BOM base quantity | Cơ sở định mức component |
| Routing base quantity | Cơ sở standard values/formula |
| Costing lot size | Quy mô cost estimate |
| Price unit của material | Số lượng mà price value áp dụng |
| Price unit của activity | Lượng hoạt động mà rate áp dụng |
| Costing/result unit | Đơn vị mà kết quả hiển thị hoặc cập nhật |

Một số “100” ở ba nơi có thể mang ba nghĩa khác nhau. Không hủy chúng bằng phép tính tay mà chưa hiểu unit và công thức.

Ví dụ một BOM base 10 EA chứa 20 KG vật tư: cho lot 100 EA, lượng tỷ lệ là 200 KG nếu không scrap/fixed quantity. Price 5.000.000 VND/100 KG thì material cost là 10.000.000 VND.

### 8.2. Lot size ảnh hưởng cả số tiền và lựa chọn cấu trúc

Tăng lot size có thể:

- Tăng component/operation quantity theo tỷ lệ.
- Làm setup cost trên một đơn vị giảm.
- Chọn production version/BOM/routing khác do lot-size range.
- Thay quantity-dependent prices nếu nguồn giá/strategy có xét điều kiện đó.
- Tác động các khoản fixed, rounding hoặc lot-dependent quantities.

Vì vậy một thử nghiệm “chỉ đổi lot size” cần giữ cấu trúc và giá phù hợp nếu muốn chỉ phân tích setup dilution. Nếu cấu trúc đổi theo range, chênh lệch phải được ghi là hiệu ứng chọn cấu trúc, không chỉ hiệu ứng mẫu số.

### 8.3. Kết quả lot và kết quả unit phải khớp

~~~text
Unit cost = total cost của costing lot / costing lot size,
sau khi quy đổi về cùng output unit và đúng quy tắc rounding.
~~~

Công thức đối chiếu đơn giản này áp dụng cho case một output PCV-02. Không tự dùng nó cho joint production có nhiều co-product, allocation structure hoặc equivalence numbers chưa được giải thích.

Nếu SAP hiển thị giá trên 100 hoặc 1.000 đơn vị, đổi về cùng price unit trước khi so. Không báo chênh 100 lần chỉ vì một bên là VND/EA và bên kia VND/100 EA.

### 8.4. Price unit không phải đòn bẩy thay giá thành

Đổi price unit kèm giá trị tương ứng có thể chỉ đổi cách biểu diễn. Ví dụ 50.000 VND/1 KG và 5.000.000 VND/100 KG có cùng đơn giá. Nếu chỉ đổi mẫu số mà giữ nguyên price value, ý nghĩa đơn giá đã thay đổi.

Khi người dùng đề xuất sửa price unit để làm cost thấp hơn, cần làm rõ đó là sửa lỗi biểu diễn hay đổi chính sách giá. Không dùng thay đổi đơn vị để bù một cấu trúc lượng sai.

## 9. Transfer control và reference costing

### 9.1. Vì sao giá mới chưa xuất hiện ở cấp cha?

Một thành phẩm có thể chứa bán thành phẩm đã có cost estimate. Theo transfer control, hệ thống có thể lấy kết quả đã có thay vì recost toàn bộ cấp dưới. Khi đó thay giá RM ở dưới không nhất thiết làm giá thành cấp cha đổi ngay.

Câu hỏi cần trả lời:

1. Item này được explode/recost mới hay dùng cost estimate đã có?
2. Cost estimate nguồn là loại nào, ngày/version/status nào?
3. Dữ liệu lấy cùng plant hay plant khác?
4. Component split được chuyển thế nào?
5. Dữ liệu nguồn đã phản ánh thay đổi giá/cấu trúc cần kiểm chưa?

SAP mô tả single-plant, cross-plant transfer và các loại existing cost estimate trong [Use of Existing Costing Data](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/fa94d7531a4d414de10000000a174cb4-183.html).

### 9.2. Transfer không đồng nghĩa định giá toàn bộ bằng material price

Cần phân biệt hai đường:

- Mua ngoài hoặc không tính tiếp cấu trúc theo phương pháp đang dùng: component được định giá bằng nguồn giá phù hợp.
- Tái sử dụng cost estimate: một kết quả đã tính cùng cost component information có thể được đưa vào theo transfer rule.

Một item có cùng tổng tiền chưa chứng minh hai đường này tương đương. Cost component split, ngày dữ liệu và độ nhạy với thay đổi đầu vào có thể khác.

Không cố định “mọi bán thành phẩm phải recost” hoặc “mọi cost estimate released luôn phải được transfer”. Đó là chính sách và cấu hình của từng kịch bản.

### 9.3. Reference variant giữ cấu trúc nào?

Reference costing có thể sử dụng quantity structure của cost estimate tham chiếu thay cho việc explode lại như phép tính mới. Cách chọn và cách revalue/recost theo item phụ thuộc cấu hình/phương pháp.

Trong mô hình Cloud Public Edition được tài liệu hiện hành mô tả, reference variant có giới hạn liên quan group valuation với legal costing reference. Không áp chức năng reference tổng quát của ERP cũ cho mọi scope Cloud. Xem [Costing Variants](https://help.sap.com/docs/SAP_S4HANA_CLOUD/e6175604fc874bfe84aa14d2f9ae1fbd/0a97d7531a4d414de10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2608.500).

Khi mục tiêu là so giá với cùng cấu trúc, reference có thể hữu ích nếu được hỗ trợ đúng. Khi mục tiêu kiểm BOM mới, dùng reference cũ có thể làm BOM mới không được đưa vào. Phải chọn cách chạy phù hợp câu hỏi.

### 9.4. Costing version không tự ngăn mọi việc ghi đè

Tạo version/run khác giúp phân biệt scenario theo thiết kế, nhưng cần kiểm khóa lưu và quyền update thực tế. Không giả định một costing version mới tự tạo một ledger mới hoặc bảo đảm không ảnh hưởng mọi price field.

Trước khi chạy lại, ghi estimate ID/run và các khóa phân biệt cần thiết. Sau lưu, đọc header để chắc đang xem kết quả mới đúng scenario, không phải estimate cũ được chọn do bộ lọc.

## 10. Overhead, additive costs và cost component split

### 10.1. Costing sheet tính overhead theo base và điều kiện

Một rate 10% chưa đủ định nghĩa overhead. Phải biết:

- Calculation base gồm cost element/nhóm chi phí nào.
- Rate là phần trăm hay quantity-based.
- Validity và điều kiện áp dụng.
- Overhead key/group nếu cấu hình sử dụng.
- Credit/overhead cost element và cách ghi vào kết quả.
- Dòng base có bao gồm overhead trước đó/additive costs không.
- Fixed/variable split hoặc view nào đang được phân tích.

SAP mô tả liên kết costing sheet–valuation variant và các nhóm overhead trong [Applied Overhead](https://help.sap.com/docs/SAP_ERP/92419cca24534eaebb91b731261d911a/12b24453e415e447e10000000a441470.html?locale=en-US&state=PRODUCTION&version=6.17.latest).

Không coi overhead là một tỷ lệ áp lên tổng giá thành trừ khi sheet thật sự định nghĩa như vậy. Hai dòng 10% và 20% không tự thành 30% tổng.

### 10.2. Không cộng lặp overhead đã nằm trong rate

Nếu activity rate đã chứa một khoản chi phí và costing sheet lại tính thêm cùng khoản theo chính sách sai, tổng có thể bị double count. Cần đối chiếu nội dung kinh tế của rate và overhead, không chỉ xem hệ thống tính đúng phép nhân.

Không mặc định mọi overhead trên internal activity là trùng; nhiều thiết kế hợp lệ có overhead bổ sung khác nội dung. Người kiểm tra cần có chính sách và cơ sở phân loại được phê duyệt.

### 10.3. Cost component structure phân loại kết quả

Cost component structure giúp tách material, production, overhead hoặc nhóm khác. Nó không phải nơi chọn planned price thay standard price.

Nếu tổng đúng nhưng chi phí vật liệu nằm nhầm component production, cần kiểm assignment/cost element và component structure. Không sửa valuation price chỉ để component tổng đổi.

Cần xác định đang xem COGM, full cost, inventory-relevant view hoặc cost component view nào. Không tự đưa mọi administration/sales overhead vào giá vốn tồn kho; chính sách kế toán và cấu hình capitalization phải được xác nhận riêng.

Một split thay đổi trong khi total giữ nguyên vẫn có thể ảnh hưởng reporting và các bước tiếp theo. Nghiệm thu phải so cả total lẫn component trong phạm vi.

### 10.4. Additive costs không phải chỗ bù mọi chênh lệch

Additive costing có thể bổ sung khoản không được tính tự động. Khi áp dụng, cần đúng variant/version, validity và cờ inclusion theo sản phẩm; overhead base và rollup cũng phải được kiểm.

SAP nêu rằng thay đổi additive costs không tự động roll up ngay vào estimate đã có; cần phép tính/run thích hợp để đưa vào kết quả. Tham khảo [Additive Costs](https://help.sap.com/docs/SAP_S4HANA_CLOUD/7f47a6d9441c46ac86c96fd27f6015f0/f105ae2323f24754a4396f8003391bdc.html).

Nếu thiếu machine cost do routing sai, không thêm một dòng manual bằng đúng số thiếu rồi coi cấu hình đã đạt. Sửa nguyên nhân quantity/rate trước; additive chỉ dùng cho khoản có bản chất và phê duyệt rõ.

Khi một freight amount đã nằm trong purchasing condition và cũng được nhập additive, phải kiểm nguy cơ cộng hai lần. “Tổng bằng ngân sách” không chứng minh mỗi dòng có căn cứ.

## 11. Edition, ledger và Universal Parallel Accounting

### 11.1. Không dùng mã delivered như quy tắc nghiệp vụ chung

Một tài liệu có thể nêu variant PPC1 hoặc các ledger-specific variant. Tên mã không thay cho việc kiểm cấu hình được cài và scope đang bật. Không khẳng định mọi hệ thống có cùng delivered values, quyền sửa hoặc tính năng.

Trong Public Edition, các configuration activity có thể giới hạn trường được tạo/đổi. Khi cần logic khác, chọn phương án được hỗ trợ trong configuration environment và transport lifecycle; không hướng dẫn sửa bảng để vượt hạn chế.

Bài dùng nhãn logic BASE và ALT cho scenario. Các nhãn này không phải mã SAP-delivered hoặc mã đã tạo ở tenant.

### 11.2. Khi có UPA, thêm ledger vào hợp đồng so sánh

UPA hỗ trợ các kịch bản giá thành và định giá theo ledger, với costing type/valuation variant và nguồn cost rates phù hợp. Hai kết quả khác ledger có thể khác vì accounting principle, material price hoặc activity rate, không nhất thiết do lỗi.

SAP mô tả phạm vi trong [Universal Parallel Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE_UPA/e55549ee96814207af9232a7688dd64a/9dcffed7a95741f9abe0db8bfd8a7f81.html?locale=en-US&state=PRODUCTION&version=2025.1_UPA).

Bộ thông số cần có:

~~~text
Ledger:
Accounting principle/valuation view theo cấu hình:
Currency/currency type của kết quả:
Costing type:
Valuation variant và plant entry:
Activity rate source/plan category:
Material price context:
Cost component view:
~~~

Không gọi hai số khác currency type là khác giá thành thuần khi chưa quy về cùng cơ sở so.

### 11.3. Không trộn UPA với mô hình truyền thống

Ở hệ thống không triển khai UPA, không tự thêm ledger-specific cost rates hoặc kết luận chỉ cần nhập plan category. Ở hệ thống có UPA, không bỏ ledger rồi dùng mặc định để giải thích tất cả kết quả.

Costing type có ledger/view và valuation variant có nguồn ledger-related phải nhất quán theo cấu hình hỗ trợ. Nếu bị lỗi, đọc message và kiểm design thay vì đổi ngẫu nhiên một ID cho phép tính chạy.

Ví dụ số PCV-02 dùng một góc nhìn và một currency; không mô phỏng nhiều ledger. Có thể mở rộng sau khi đã có dữ liệu và expected results riêng, không tự nhân đôi case thành hai ledger với giá giống nhau rồi coi đã kiểm parallel accounting.

## 12. Tình huống giả lập PCV-02: thiết lập baseline có thể tính tay

### 12.1. Mục tiêu và phạm vi case

PCV-02 là dữ liệu học tập độc lập do bài thiết kế. Nó không thuộc một bộ dữ liệu thực hành bên ngoài và không mô tả cấu hình đang tồn tại. Khi thực hành, dùng material/plant/account giả được môi trường cho phép.

Mục tiêu: chứng minh tác động riêng của valuation strategy, ngày giá, ngày cấu trúc, lot size, activity rate và overhead. Baseline là phép tính phân tích, **không update material price, không marking/release**.

| Tham số | Giá trị giả lập |
|---|---|
| Company dùng để tổ chức bài | CP01 |
| Plant | P100 |
| Thành phẩm | FG-X01 |
| Output unit | EA |
| Currency | VND |
| Baseline costing lot | 100 EA |
| Baseline quantity structure date | 01/01/2027 |
| Baseline valuation date | 01/01/2027 |
| Baseline validity | 01/01–31/01/2027 |
| View/ledger | Một góc nhìn được map theo môi trường; không mô phỏng parallel ledger |
| Procurement của FG | Sản xuất nội bộ trong mô hình case |
| RM-A/RM-B | Mua ngoài, được định giá bằng nguồn giá của case |
| Scrap/yield loss | Không có |
| Transfer/reference | Không dùng kết quả cũ cho baseline |
| Additive cost | Không có trong baseline |
| Rounding | Giữ chính xác các phép tính đã cho, so cùng VND/EA |

CP01, P100 và các nhãn BASE/ALT là mã mô tả của bài, chưa phải company code/variant đã tạo thật. Cần map ngữ cảnh tổ chức và ID cấu hình hợp lệ trước chạy.

### 12.2. Quantity structure

BOM baseline tính theo 1 EA output:

| Component | Lượng/EA | UoM | Lượng cho 100 EA |
|---|---:|---|---:|
| RM-A | 2 | KG | 200 KG |
| RM-B | 1 | EA | 100 EA |

Routing/formula của mô hình baseline tạo lượng:

| Hoạt động | Quy tắc | Lượng cho lot 100 |
|---|---|---:|
| MACHINE | 0,25 H/EA | 25 H |
| LABOR | 0,50 H/EA | 50 H |
| SETUP | 2 H cho một costing lot | 2 H |

SETUP dùng cùng rate loại MACHINE trong case. “2 H cho một costing lot” là giả định công thức của case; phải dựng/kiểm công thức thực tế tương ứng, không chỉ nhập chữ fixed vào một field bất kỳ.

Không có công đoạn bên ngoài, subcontracting, co-product, by-product hoặc bán thành phẩm ở baseline. Các kịch bản đó cần fixture riêng nếu được bổ sung.

### 12.3. Dữ liệu giá

Giá dùng trong baseline:

| Đầu vào | Planned price chuẩn hóa | Standard price | Moving average price |
|---|---:|---:|---:|
| RM-A | 50.000 VND/KG | 48.000 VND/KG | 47.000 VND/KG |
| RM-B | 20.000 VND/EA | 19.000 VND/EA | 18.000 VND/EA |

Nguồn planned RM-A có thể được biểu diễn là 5.000.000 VND/100 KG; đó vẫn là 50.000 VND/KG. Trong lab, chọn đúng strategy/field được sản phẩm hỗ trợ, không tạo đồng thời hai nguồn ưu tiên khác nhau rồi không biết nguồn nào được dùng.

| Activity | Rate baseline | Đơn vị |
|---|---:|---|
| MACHINE, dùng cả cho SETUP | 160.000 | VND/H |
| LABOR | 60.000 | VND/H |

Đặt đúng cost center/activity type và nguồn planning tương ứng trong môi trường. Case không tự gán mã center, version hoặc plan category kỹ thuật; chúng phải được map. Rate table đúng phải có đủ năm/kỳ cần dùng.

### 12.4. Chính sách valuation và overhead

Nhãn logic **BASE** yêu cầu:

~~~text
Costing purpose: phân tích, không update giá.
Material strategy: planned price hợp lệ trước;
                   fallback chỉ theo chính sách đã duyệt.
Baseline: cả RM-A và RM-B đều tìm được planned price.
Activity strategy: nguồn plan rate đã map.
Quantity structure: BOM/routing baseline hợp lệ.
Transfer/reference: không dùng estimate cũ cho baseline.
Overhead:
  Material OH = 10% direct material cost RM-A + RM-B.
  Production OH = 20% internal activity cost MACHINE + LABOR + SETUP.
Không tính overhead trên overhead.
Không additive cost.
~~~

“BASE” không phải một ID tạo được trực tiếp trên mọi hệ thống. Người thực hành chọn/copy/tạo phương án được hỗ trợ theo môi trường, ghi rõ ID thật và mọi object đang dùng chung.

Cost component split kỳ vọng của bài gồm bốn nhóm: direct material, internal production, material overhead, production overhead. Đây là cấu trúc so sánh nghiệp vụ; ID component/cost element cụ thể phải được map.

## 13. Tính baseline và đọc kết quả

### 13.1. Tính theo lot 100

| Dòng | Phép tính | VND/lot |
|---|---|---:|
| RM-A | 200 KG × 50.000 | 10.000.000 |
| RM-B | 100 EA × 20.000 | 2.000.000 |
| MACHINE | 25 H × 160.000 | 4.000.000 |
| LABOR | 50 H × 60.000 | 3.000.000 |
| SETUP | 2 H × 160.000 | 320.000 |
| Direct material base | 10.000.000 + 2.000.000 | 12.000.000 |
| Internal activity base | 4.000.000 + 3.000.000 + 320.000 | 7.320.000 |
| Material OH | 10% × 12.000.000 | 1.200.000 |
| Production OH | 20% × 7.320.000 | 1.464.000 |
| **Tổng** | 12.000.000 + 7.320.000 + 1.200.000 + 1.464.000 | **21.984.000** |

Các dòng base trong bảng là subtotal để giải thích, không được cộng thêm chúng cùng các dòng chi tiết lần nữa. Total chỉ cộng bốn nhóm cuối theo công thức.

### 13.2. Split trên một đơn vị

| Nhóm | VND/EA |
|---|---:|
| Direct material | 120.000 |
| Internal production | 73.200 |
| Material OH | 12.000 |
| Production OH | 14.640 |
| **Tổng unit cost** | **219.840** |

Hai kiểm chéo:

~~~text
219.840 × 100 EA = 21.984.000 VND.
120.000 + 73.200 + 12.000 + 14.640 = 219.840 VND/EA.
~~~

Nếu kết quả SAP khác, chưa sửa một giá để ép tổng về 219.840. Kiểm thứ tự: lot/unit → cấu trúc/lượng → nguồn giá/rate → transfer/additive → overhead base/rate → split/rounding.

### 13.3. Bằng chứng baseline cần giữ

- Header đúng material, plant, variant ID thực tế, costing version và các ngày.
- Costing lot 100 EA, output unit và currency.
- BOM/routing/production version thực sự được chọn.
- Itemization lượng RM-A 200 KG, RM-B 100 EA, machine 25 H, labor 50 H, setup 2 H.
- Giá/rate thật được dùng và căn cứ strategy.
- Overhead base/rate cùng các dòng tính tương ứng.
- Split bốn nhóm và tổng.
- Log/messages, trạng thái và estimate/run ID.
- Giá material trước/sau nếu cần chứng minh bài không update giá.

Ảnh total 219.840 không đủ nếu RM-A và RM-B bị sai bù nhau. Một kết quả đạt phải khớp cả các driver chính.

## 14. Thí nghiệm có kiểm soát

Mỗi thí nghiệm bắt đầu từ baseline độc lập, trừ khi ghi rõ là trường hợp kết hợp. Không cộng các thay đổi của một scenario vào scenario tiếp theo theo kiểu “tiện tay sửa tiếp”.

### 14.1. Chỉ đổi nguồn/giá RM-A

Giữ lượng baseline, lot 100, các rate và overhead. Cho valuation lấy RM-A 55.000 VND/KG; RM-B vẫn 20.000.

| Nhóm | VND/EA |
|---|---:|
| Direct material | 2 × 55.000 + 20.000 = 130.000 |
| Internal production | 73.200 |
| Material OH | 13.000 |
| Production OH | 14.640 |
| **Tổng** | **230.840** |

Chênh 11.000/EA gồm 10.000 vật tư và 1.000 overhead vật tư. Không báo chênh 10.000 rồi coi phần 1.000 là lỗi; base overhead đã tăng đúng quy tắc.

Nếu dựng scenario bằng valuation date 01/02, đảm bảo các nguồn giá/rate khác vẫn giữ nguyên như giả định. Nếu nhiều nguồn cùng đổi theo date, không còn là thử nghiệm chỉ RM-A.

### 14.2. Chỉ đổi lượng BOM RM-A

BOM thay thế có RM-A 2,2 KG/EA từ 01/02; RM-B và routing giữ nguyên. Dùng quantity structure date mới nhưng valuation vẫn lấy giá RM-A 50.000.

| Nhóm | VND/EA |
|---|---:|
| Direct material | 2,2 × 50.000 + 20.000 = 130.000 |
| Internal production | 73.200 |
| Material OH | 13.000 |
| Production OH | 14.640 |
| **Tổng** | **230.840** |

Tổng bằng thí nghiệm giá ở mục 14.1 nhưng nguyên nhân khác:

~~~text
Thí nghiệm giá: 2,0 KG × 55.000.
Thí nghiệm lượng: 2,2 KG × 50.000.
Cả hai cùng chi phí RM-A 110.000/EA.
~~~

Vì vậy tổng bằng nhau không chứng minh đã chọn cùng BOM, giá hoặc valuation variant. Itemization và nguồn giá là bằng chứng quyết định.

### 14.3. Đổi cả lượng và giá

Dùng RM-A 2,2 KG/EA và giá 55.000, các yếu tố khác baseline.

~~~text
Direct material = 2,2 × 55.000 + 20.000 = 141.000.
Material OH = 14.100.
Internal production = 73.200.
Production OH = 14.640.
Total = 242.940 VND/EA.
~~~

Chênh so baseline là 23.100, lớn hơn 11.000 + 11.000 = 22.000. Phần tương tác:

~~~text
Δquantity × Δprice = 0,2 × 5.000 = 1.000 VND/EA.
Material OH của tương tác = 10% × 1.000 = 100.
Tương tác tổng = 1.100.
~~~

Không quy toàn bộ 23.100 cho valuation variant nếu lượng cũng đổi. Nếu muốn phân rã theo một thứ tự khác, ghi phương pháp allocation chênh lệch; không có phép cộng hai tác động độc lập nào tự loại phần tương tác.

### 14.4. Đổi lot size từ 100 lên 200 EA

Giữ cùng BOM/routing/giá, setup vẫn 2 H/lot theo công thức case:

| Dòng | Lot 200 |
|---|---:|
| RM-A | 400 KG × 50.000 = 20.000.000 |
| RM-B | 200 EA × 20.000 = 4.000.000 |
| MACHINE | 50 H × 160.000 = 8.000.000 |
| LABOR | 100 H × 60.000 = 6.000.000 |
| SETUP | 2 H × 160.000 = 320.000 |
| Material OH | 10% × 24.000.000 = 2.400.000 |
| Production OH | 20% × 14.320.000 = 2.864.000 |
| **Total lot** | **43.584.000** |
| **Unit cost** | **217.920** |

Unit cost giảm 1.920: setup/EA giảm 1.600 và overhead của setup giảm 320. Total lot tăng vì sản xuất nhiều hơn; không nhầm total tăng với unit cost tăng.

Expected này chỉ đúng nếu lot 200 vẫn dùng cùng cấu trúc, giá và quy tắc setup. Nếu lot range làm hệ thống chọn routing khác, ghi thêm tác động thực tế thay vì ép về số của case.

### 14.5. Đổi material strategy sang standard price trước

Trong scenario độc lập, valuation chọn standard RM-A 48.000/KG và RM-B 19.000/EA; giữ baseline còn lại.

~~~text
Direct material = 2 × 48.000 + 19.000 = 115.000/EA.
Material OH = 11.500/EA.
Internal production = 73.200/EA.
Production OH = 14.640/EA.
Total = 214.340/EA.
~~~

Không gọi 214.340 “đúng hơn” vì thấp hơn baseline. Nó đúng nếu mục tiêu scenario là standard-price-first và source trace khớp. Nếu mục tiêu vẫn planned-first, kết quả này là dấu hiệu sai strategy hoặc thiếu giá ưu tiên.

Tên cost estimate “standard” không yêu cầu phép thử phải dùng strategy standard-price-first cho mọi component; chính sách định giá phải được xác định riêng.

### 14.6. Tăng rate MACHINE lên 180.000/H

Rate MACHINE cũng dùng cho SETUP trong case; LABOR giữ 60.000. Lượng không đổi.

~~~text
MACHINE: 25 H × 180.000 = 4.500.000/lot.
SETUP:    2 H × 180.000 =   360.000/lot.
LABOR:   50 H × 60.000  = 3.000.000/lot.
Internal production = 7.860.000/lot = 78.600/EA.
Production OH = 15.720/EA.
Material + Material OH giữ 132.000/EA.
Total = 226.320/EA.
~~~

Chênh 6.480/EA gồm internal activity tăng 5.400 và overhead tăng 1.080. Nếu chỉ machine operation đổi rate mà setup dùng activity type khác trong hệ thống thật, expected phải thay theo mapping đó; không bỏ qua giả định dùng cùng rate của case.

### 14.7. Plant-specific strategy

Tạo scenario kiểm scope với logic plant P100 chọn RM-A 52.000/KG, RM-B 20.000, còn các yếu tố baseline.

~~~text
Direct material = 124.000/EA.
Material OH = 12.400/EA.
Internal production + Production OH = 87.840/EA.
Total = 224.240/EA.
~~~

Bằng chứng cần cho thấy đúng plant entry có hiệu lực, không phải người dùng sửa trực tiếp một item price trong estimate. Đối chiếu một plant kiểm soát chỉ thực hiện khi có fixture tương ứng; không tự tạo dữ kiện P200 ngoài scope rồi coi đã nghiệm thu multi-plant.

### 14.8. Fallback có chủ đích

Trên bản sao test, làm planned RM-A không còn đủ điều kiện theo strategy cụ thể; giữ RM-B planned 20.000. Policy cho phép fallback RM-A sang standard 48.000.

~~~text
Direct material = 2 × 48.000 + 20.000 = 116.000.
Material OH = 11.600.
Internal production = 73.200.
Production OH = 14.640.
Total = 215.440/EA.
~~~

Ca này kiểm khả năng fallback, không phải sửa baseline. Cần chứng minh vì sao planned không được chọn và standard là nguồn đã dùng. Nếu policy thật bắt buộc planned, cùng kết quả số có thể tính được nhưng vẫn FAIL chính sách.

Không xóa dữ liệu giá đang dùng ở môi trường chung. Dùng fixture/copy và phương pháp được quản lý.

### 14.9. Additive cost và overhead base

Scenario độc lập thêm 500.000 VND cho đúng lot 100, giả định đó là khoản hợp lệ, không có ở purchasing condition, không thuộc base overhead:

~~~text
Total lot = 21.984.000 + 500.000 = 22.484.000.
Unit cost = 224.840.
~~~

Nếu chính sách thay đổi để khoản này thuộc material overhead base 10%, thêm overhead 50.000/lot, unit cost thành 225.340. Hai expected khác nhau vì base khác nhau, không phải cùng cấu hình cho hai kết quả.

Phải kiểm additive amount gắn lot/unit đúng cách trong công cụ thật, validity, inclusion và cost component. Không tự coi một amount nhập là “per lot” nếu hệ thống hiểu per costing unit khác.

## 15. Quy trình cấu hình và kiểm chứng có thể bàn giao

### 15.1. Lập phiếu thiết kế trước khi sửa

~~~text
Business purpose:
Product/edition/release:
Application/method:
Organization/plant:
Ledger/valuation view/currency nếu áp dụng:
Costing type and allowed update:
Valuation variant and plant-specific entries:
Material strategies and permitted fallback:
Activity strategy/version or plan category:
External/subcontracting strategy nếu có:
Costing sheet/base/rate/key:
Date control and override rules:
Quantity structure control and actual selection:
Transfer/reference:
Lot size/default/override:
Additive costs:
Cost component view:
Expected differences and test cases:
~~~

Không chỉ yêu cầu “tạo variant giống bản cũ nhưng giá mới”. Cần định nghĩa giá nào, ngày nào, lượng nào giữ và đầu ra update nào được phép.

### 15.2. Kiểm object dùng chung

Một valuation variant hoặc costing sheet có thể được nhiều costing variant sử dụng. Sửa trực tiếp object dùng chung có thể ảnh hưởng các kịch bản khác.

Trước thay đổi, xác định nơi dùng và cách tạo/copy object theo chính sách môi trường. Không tự sửa SAP-delivered content hoặc một object đang phục vụ kỳ đóng giá khi chưa có căn cứ phạm vi.

Trong Public Edition, tạo/đổi bằng configuration activity được hỗ trợ; trong on-premise dùng luồng Customizing/transport đúng hệ thống. Bài không cung cấp lệnh sửa bảng và không coi xóa/recreate cấu hình đang dùng là thao tác thử thông thường.

### 15.3. Thứ tự triển khai lab

1. Xác nhận fixture, UoM, calendar, period, rate và giá.
2. Chốt purpose không update của lab.
3. Map/tạo các object cấu hình cần thiết theo phương án hỗ trợ.
4. Kiểm valuation plant và các object dùng chung.
5. Chạy baseline cho một material/plant.
6. Lưu header, log, itemization, split và expected comparison.
7. Chạy từng ALT từ baseline với một thay đổi có chủ đích.
8. So cả quantity, price, source, overhead và total.
9. Kiểm hồi quy các scenario bị ảnh hưởng bởi object dùng chung.
10. Bàn giao kết quả và ngoại lệ; chỉ thực hiện update giá trong nhiệm vụ/quy trình riêng nếu được giao.

Không cần chạy mass costing trước khi baseline một material được giải thích. Khi mở rộng costing run, kiểm selection/explosion/valuation/analysis theo scope; tổng số vật liệu processed không thay bằng chứng từng lỗi quan trọng.

### 15.4. Bảng expected cho PCV-02

| Scenario độc lập | Thay đổi so baseline | Expected VND/EA |
|---|---|---:|
| BASE | Không | 219.840 |
| PRICE | RM-A 55.000, lượng 2 KG | 230.840 |
| QTY | RM-A 2,2 KG, giá 50.000 | 230.840 |
| BOTH | RM-A 2,2 KG và 55.000 | 242.940 |
| LOT200 | Lot 200, setup 2 H/lot | 217.920 |
| STD-FIRST | RM-A 48.000, RM-B 19.000 | 214.340 |
| RATE | MACHINE/SETUP 180.000/H | 226.320 |
| PLANT | RM-A 52.000 qua plant entry | 224.240 |
| FALLBACK | Chỉ RM-A về standard 48.000 | 215.440 |
| ADD | Additive 500.000/lot, ngoài OH base | 224.840 |
| ADD-OH | Cùng khoản additive, thuộc base 10% | 225.340 |

Các nhãn này là scenario, không phải costing variant ID đã được tạo. Expected chỉ hợp lệ với toàn bộ giả định được nêu. Không dùng bảng này để chấp nhận một kết quả hệ thống mà source/quantity không khớp.

## 16. Chẩn đoán kết quả không đúng kỳ vọng

### 16.1. Đi từ header đến driver

| Hiện tượng | Kiểm trước | Không sửa vội |
|---|---|---|
| Tổng cao/thấp gấp 100 | Output unit, price unit, lot size và UoM conversion | Nhân/chia manual item price để bù |
| RM-A dùng 48.000 thay 50.000 | Strategy, ngày giá, plant entry, planned source có hợp lệ không | Chỉ đổi tên variant |
| Giá RM đã đổi nhưng parent không đổi | Transfer/reference, estimate nguồn, item có recost không | Kết luận valuation variant không hoạt động |
| Lượng RM-A là 2,2 thay 2 | BOM/production version/date/override/scrap | Hạ giá vật tư để total khớp |
| Internal cost bằng 0 | Quantity/formula/control/relevance, rate/version/period | Bỏ operation hoặc nhập additive bù |
| Machine cost lệch nhưng hours đúng | Rate source, price unit, center/activity, date | Sửa routing hours |
| Machine hours lệch nhưng rate đúng | Standard values, formula, base quantity, lot | Sửa activity rate |
| Lot 200 không giảm unit setup | Setup formula, lot scaling, routing khác hoặc source transfer | Giảm overhead rate để ép unit cost |
| Material OH sai | Base có đúng RM-A/RM-B, rate/condition/date | Cộng một phần trăm vào total cuối |
| Production OH tính cả material | Sai base/row/formula | Đổi unit price của vật tư |
| Tổng đúng nhưng split sai | Cost element/component assignment/view | Gọi toàn bộ estimate đạt |
| Additive không xuất hiện | Variant/version, validity/inclusion, recost/rollup | Nhập lại khoản đó lần nữa |
| Total có freight hai lần | Purchasing condition, additive và base | Chỉ xóa một dòng khỏi report |
| Cùng variant khác plant khác giá | Plant-specific valuation và master/valuation context | Kết luận tất cả plant phải dùng giá chung |
| Current cost estimate bị gọi actual cost | Quantity/price/rate dùng nguồn nào | Gán ý nghĩa actual chỉ từ một rate |
| Không update được giá | Costing type, status, kỳ, quyền và quy trình | Đổi valuation strategy để vượt điều kiện |
| Khác ledger khác giá | Accounting principle, price/rate/view/currency | So như cùng một cơ sở định giá |

Một symptom có thể có nhiều nguyên nhân. Ghi bằng chứng từng lớp và sửa đúng nơi sở hữu dữ liệu/cấu hình.

### 16.2. Phân loại lỗi để bàn giao đúng nhóm

| Nhóm | Ví dụ | Bằng chứng chủ yếu |
|---|---|---|
| Mục đích/update | Chạy nhầm variant có khả năng update | Costing type, variant, quyền và bước thực thi |
| Quantity structure | BOM/routing hoặc lot range sai | Header, master data và quantity itemization |
| Price master/planning | Chưa có planned price/rate đúng kỳ | Source record, validity, period/version |
| Valuation logic | Strategy/fallback/plant entry sai | Valuation configuration và actual source |
| Transfer/reference | Dùng estimate cũ ngoài chủ đích | Estimate nguồn, date/version/status và trace |
| Overhead | Base/rate/condition/key sai | Costing sheet và dòng tính |
| Additive | Thiếu/trùng/không rollup | Additive source và estimate mới |
| Classification | Cost component sai | Cost element/component mapping và view |
| Organization/currency | Sai plant/ledger/valuation context | Header, organizational mapping và currency |
| Authorization/process | Không đọc/configure/update được | Action, actor, quyền và message thực tế |

Thiếu giá không tự là lỗi valuation configuration; strategy có thể đúng nhưng master data chưa sẵn sàng. Ngược lại, có giá trong master không chứng minh strategy đã trỏ tới đúng field/date.

### 16.3. Không dùng việc hết lỗi làm tiêu chí duy nhất

Có thể thay strategy để phép tính hết lỗi bằng cách lấy moving average cũ, hoặc bỏ costing relevance của operation thiếu rate. Kết quả lưu được nhưng mục tiêu kế hoạch đã bị thay đổi.

Một bản sửa đạt cần:

~~~text
Tính được khi dữ liệu đúng.
Nguồn lượng/giá đúng theo chính sách.
Dữ liệu thiếu/sai được phát hiện như thiết kế.
Không làm mất cost hoặc mở fallback ngoài phạm vi.
Total và cost component split được giải thích.
Không update giá ngoài quy trình.
~~~

Nếu chỉ có total khớp nhờ hai lỗi bù nhau, giữ FAIL. Ví dụ RM-A quantity cao nhưng price thấp có thể cho đúng 10.000.000/lot một cách ngẫu nhiên; phải sửa cả quantity và source.

### 16.4. Trường hợp external processing và subcontracting

PCV-02 không có hai loại này, nhưng khi mở rộng cần thêm kiểm riêng:

- Item/operation thuộc đúng loại nghiệp vụ.
- Nguồn giá/condition và các selection criteria được chiến lược hỗ trợ.
- Đơn vị, price unit, quantity và validity.
- Chi phí component cung cấp cho subcontractor được xử lý đúng, không cộng trùng với service/purchase price.
- Giá được lấy từ nguồn mua hàng nào và vì sao.
- Costing relevance và procurement/special procurement phù hợp.

Không áp phép nhân “toàn bộ BOM × giá vật tư” để giải thích mọi dòng subcontracting. Không tự chọn vendor hoặc purchasing record “rẻ nhất” nếu strategy không có quy tắc đó.

Cần fixture đầy đủ và expected riêng trước khi kết luận valuation variant đã kiểm tất cả nhóm item. Bài baseline chỉ chứng minh nhóm vật tư mua ngoài và internal activities đã nêu.

## 17. Ma trận kiểm thử tham số

### 17.1. Ca dương và ca âm có ý nghĩa

| Mã ca | Mục tiêu | Thiết kế/kỳ vọng |
|---|---|---|
| CV-01 | Purpose | Variant lab không update giá; header đúng type/method |
| CV-02 | Baseline | 100 EA, total 21.984.000, unit 219.840 và split đúng |
| CV-03 | Material source | Planned50.000/20.000 được chọn theo policy |
| CV-04 | Price unit | RM-A 5.000.000/100 KG tương đương 50.000/KG, không lệch 100 lần |
| CV-05 | UoM | Quantity và price unit quy đổi đúng; thiếu conversion không bị bù bằng giá |
| CV-06 | Activity | 25 H máy, 50 H công, 2 H setup; rate đúng nguồn |
| CV-07 | Date/price | PRICE chỉ đổi RM-A thành 55.000, unit 230.840 |
| CV-08 | Date/quantity | QTY chỉ đổi RM-A 2,2 KG, giá 50.000, unit 230.840 |
| CV-09 | Combined | BOTH unit 242.940, giải thích tương tác 1.100 |
| CV-10 | Lot | LOT200 unit 217.920, cùng cấu trúc/giá/setup rule |
| CV-11 | Strategy order | STD-FIRST unit 214.340 dù planned vẫn tồn tại |
| CV-12 | Rate | RATE unit 226.320; rate máy đổi cả setup theo case |
| CV-13 | Plant | PLANT unit 224.240 và trace đúng entry |
| CV-14 | Permitted fallback | FALLBACK unit 215.440; source RM-A là standard 48.000 |
| CV-15 | Required source missing | Policy bắt buộc planned: phát hiện vi phạm, không nhận fallback là đạt |
| CV-16 | Missing activity rate | Phát hiện thiếu source/period/version; không tự coi cost 0 là đúng |
| CV-17 | Quantity selection | Có/không override cấu trúc được ghi; actual selection giải thích được |
| CV-18 | Transfer | Có fixture estimate cũ: phân biệt reuse với recost và source estimate |
| CV-19 | Reference | Chỉ chạy nếu hỗ trợ; cấu trúc tham chiếu đúng mục tiêu so sánh |
| CV-20 | Overhead | Base RM 12.000.000 và activity 7.320.000, rate 10%/20% |
| CV-21 | Additive | ADD 224.840; không freight trùng hoặc OH ngoài chủ đích |
| CV-22 | Additive in base | ADD-OH 225.340, khác ADD đúng 50.000/lot |
| CV-23 | Cost split | Bốn nhóm khớp, không chỉ total |
| CV-24 | Same scenario rerun | Cùng input/version/source cho cùng kết quả trong giới hạn rounding đã chốt |
| CV-25 | Shared objects | Thay valuation/sheet không làm scenario cần giữ đổi ngoài dự kiến |
| CV-26 | Ledger/view | Khi có UPA: đúng ledger, nguồn rate/price và basis so sánh |
| CV-27 | Save versus update | Lưu estimate không bị báo nhầm là đã release giá |
| CV-28 | Evidence | Có header, log, itemization, split, source và actual result |

Các expected number trong bảng chỉ áp dụng PCV-02. CV-18/CV-19/CV-26 cần fixture bổ sung và chức năng được triển khai; nếu không có, ghi ngoài phạm vi hoặc chưa thực hiện có căn cứ, không đánh PASS.

“Required source missing” có thể được phát hiện bởi error, warning và kiểm soát bổ sung tùy thiết kế. Kết luận của ca là không chấp nhận nguồn thay thế trái policy; không bịa một message SAP cụ thể bắt buộc xuất hiện.

### 17.2. Tái lập kết quả phải giữ phiên bản nguồn

Chạy lại cùng variant không chắc cùng kết quả nếu giá, rate, BOM hoặc customizing đã đổi. Khi kiểm reproducibility, giữ hoặc ghi rõ:

- Phiên bản cấu hình có hiệu lực.
- Các ngày và nguồn master/price/rate.
- Estimate cũ được transfer/reference nếu có.
- Input override và lot size.
- Cost component view/currency.
- Tool và rounding/display rule.

Nếu dữ liệu nguồn thay đổi trong thời gian giữa hai lần chạy, chênh lệch cần được truy theo phiên bản. Không ghi lỗi “SAP tính không nhất quán” chỉ từ hai tổng khác nhau.

### 17.3. Mẫu kết quả một ca

~~~text
TEST_ID:
SCENARIO_LABEL:
ENVIRONMENT_PRODUCT_EDITION_RELEASE:
MATERIAL_PLANT:
COMPANY_CONTROLLING_CONTEXT:
LEDGER_VIEW_CURRENCY:
COSTING_VARIANT_TYPE_VERSION:
VALUATION_VARIANT_PLANT_ENTRY:
COSTING_DATES_QUANTITY_DATE_VALUATION_DATE:
COSTING_LOT_AND_UOM:
QUANTITY_STRUCTURE_ACTUALLY_SELECTED:
TRANSFER_REFERENCE_SOURCE:
PRICE_RATE_STRATEGY_AND_ACTUAL_SOURCE:
COSTING_SHEET_BASE_RATE:
ADDITIVE_INPUT_AND_INCLUSION:
EXPECTED_QUANTITY_PRICE_SPLIT_TOTAL:
ACTUAL: CHUA_THUC_HIEN
LOG_AND_ESTIMATE_ID:
ITEMIZATION_EVIDENCE:
COST_COMPONENT_EVIDENCE:
PRICE_UPDATE_STATE_BEFORE_AFTER:
RESULT: CHUA_THUC_HIEN
DEFECT_CHANGE_REFERENCE:
~~~

Nếu chỉ học theo tài liệu chưa có tenant, giữ actual ở trạng thái chưa thực hiện. Expected không được sao vào actual rồi coi là bằng chứng hệ thống.

## 18. Bài thực hành độc lập

### 18.1. Đề bài

Dùng PCV-02 với dữ kiện:

- FG-X01 tại P100, VND, một output EA; lot 100 EA.
- BOM: RM-A 2 KG/EA, RM-B 1 EA/EA; không scrap/yield loss.
- MACHINE 0,25 H/EA, LABOR 0,5 H/EA, SETUP 2 H/lot.
- MACHINE và SETUP 160.000 VND/H; LABOR 60.000 VND/H.
- Planned RM-A 50.000/KG, RM-B 20.000/EA.
- Standard RM-A 48.000/KG, RM-B 19.000/EA.
- Material OH 10% của direct material; Production OH 20% của toàn internal activity; không overhead trên overhead.
- Baseline không transfer/reference/additive và không update giá.
- BOM mới có RM-A 2,2 KG/EA; giá RM-A mới 55.000/KG.
- Scenario tăng MACHINE/SETUP lên 180.000/H giữ LABOR.
- Scenario additive 500.000/lot, lần đầu ngoài OH base, lần sau thuộc material OH base.
- Các scenario là độc lập từ baseline.

Nhiệm vụ:

1. Giải thích vai trò costing variant, valuation variant, costing type và costing version trong một phiếu cấu hình.
2. Lập expected itemization, subtotal, overhead và split baseline theo lot và trên EA.
3. Thiết kế strategy planned-first với fallback có kiểm soát; nêu actual source cần thu.
4. Tính PRICE, QTY và BOTH; giải thích vì sao hai scenario đầu cùng tổng nhưng không tương đương.
5. Tính LOT200, nêu giả định cần giữ để expected hợp lệ.
6. Tính STD-FIRST và FALLBACK chỉ RM-A; phân biệt hai chiến lược.
7. Tính RATE và chỉ ra setup có đổi rate không.
8. Tính ADD/ADD-OH và điều kiện tránh cộng trùng.
9. Đề xuất cách kiểm nếu một parent không đổi giá dù RM dưới đã đổi, nhưng có transfer control.
10. Chọn bằng chứng để phát hiện tổng đúng nhưng BOM/rate/split sai bù trừ.
11. Nêu điều kiện phải xác nhận trước áp dụng reference variant hoặc ledger-specific costing trênCloud/UPA.
12. Lập một defect “planned price không được chọn” với cause đã xác minh hoặc chưa xác định, expected/actual và ca hồi quy.
13. Giải thích vì sao lưu cost estimate không đồng nghĩa release standard price.

Nếu không có môi trường, nộp thiết kế và phép tính. Nếu có môi trường, bổ sung header/log/itemization/split đúng lần chạy; không thực hiện price update trong lab này.

### 18.2. Phần tự đối chiếu

**1. Vai trò các đối tượng.** Costing variant điều phối purpose, valuation, dates, quantity selection và reuse theo phương pháp. Valuation variant tìm giá/rate và liên kết overhead. Costing type quy định mục đích và khả năng update/view theo sản phẩm. Costing version phân biệt estimate theo thiết kế, không tự là activity planning version hay ledger.

**2. Baseline.** Lot 100 có vật tư 12.000.000, activity 7.320.000, material OH 1.200.000, production OH 1.464.000; total 21.984.000. Trên EA lần lượt 120.000/73.200/12.000/14.640, total 219.840. Machine 25 H, labor 50 H, setup 2 H phải khớp riêng.

**3. Strategy.** Planned hợp lệ được ưu tiên; không lấy giá thấp nhất. Fallback chỉ được dùng theo policy, phải ghi actual source và lý do nguồn trước không đủ điều kiện. Missing planned có thể làm estimate vẫn tính được nhưng vi phạm mục tiêu. Không giả định giá 0 tự là missing.

**4. PRICE/QTY/BOTH.** PRICE và QTY cùng 230.840/EA, nhưng PRICE dùng 2 KG × 55.000 còn QTY dùng 2,2 KG × 50.000. BOTH 242.940/EA. Phần tương tác 1.100 gồm lượng tăng×giá tăng 1.000 và OH 100. Tổng bằng nhau chưa chứng minh variant/cấu trúc/giá giống nhau.

**5. LOT200.** Total 43.584.000, unit 217.920. Cùng BOM/routing, giá/rate, fixed setup 2 H/lot, không đổi lot-range selection hoặc quantity price. Unit giảm 1.920 do setup 1.600 và OH setup 320. Nếu routing đổi theo lot range thì phải phân tích thêm, không ép expected.

**6. STD-FIRST/FALLBACK.** STD-FIRST dùng cả RM-A 48.000 và RM-B 19.000: unit 214.340. FALLBACK chỉ RM-A về 48.000, RM-B vẫn planned 20.000: unit 215.440. Hai kết quả khác nhau 1.100 gồm RM-B 1.000 và material OH 100. Chúng kiểm hai chính sách khác nhau.

**7. RATE.** MACHINE/SETUP đều dùng 180.000 theo case: internal 78.600/EA, production OH 15.720, total 226.320. Nếu trong tenant setup map activity khác, cần expected riêng theo dữ liệu thật. Không chỉ thay machine operation mà quên rate dùng cho setup trong giả định.

**8. Additive.** ADD 224.840/EA; ADD-OH 225.340/EA. Khoản 500.000 phải gắn đúng lot 100, hợp lệ, chưa nằm trong purchasing price/condition. Inclusion/base/split cần được kiểm. Thay additive phải được đưa vào phép tính mới/rollup phù hợp, không chỉ nhìn estimate cũ.

**9. Parent không đổi.** Kiểm có dùng existing estimate/subassembly split, source estimate date/version/status và transfer rule không. Nếu đang reuse giá cũ, cần recost hoặc chọn source đúng theo policy; không tự đổi material master để bù. Reference có thể giữ cấu trúc cũ nên phải hiểu mục tiêu thử.

**10. Bằng chứng.** Header xác định run, plant, dates, lot và variant; quantity structure chứng minh BOM/routing; itemization chứng minh quantity/rate/source; split chứng minh classification; overhead detail chứng minh base/rate. Total đúng không loại trừ quantity cao–price thấp hoặc hai cost components bị đảo.

**11. Cloud/UPA.** Kiểm scope/release và configuration activity được hỗ trợ; reference có giới hạn tùy edition. Khi có ledger-specific costing, chốt ledger/view/currency và nguồn material/activity rate tương ứng. Không áp mã delivered hoặc cách tạo Customizing của on-premise cho mọi Public Edition.

**12. Defect.** Ví dụ chỉ giả định: expected planned 50.000, actual standard 48.000. Có thể do planned hết hiệu lực, field strategy khác, plant entry override, ngày giá sai hoặc transfer. Nếu chưa có trace, root cause phải ghi chưa xác định. Sau sửa kiểm planned được chọn, fallback còn hoạt động đúng điều kiện và không ảnh hưởng scenario cần giữ.

**13. Save khác release.** Save lưu estimate; update giá phụ thuộc type, status, quyền, thời kỳ và quy trình riêng. Không báo “standard price đã đổi” nếu chỉ có estimate saved. Trong lab chỉ đối chiếu, không mark/release.

## 19. Tiêu chí nghiệm thu và mẫu bàn giao

### 19.1. Điều kiện kết luận cấu hình đạt

- Mục đích và khả năng price update được xác định, không suy từ tên variant.
- Các object dùng chung và ảnh hưởng thay đổi được biết.
- Header ghi đúng material/plant/version/dates/lot/ledger-view nếu áp dụng.
- Quantity structure thật sự được chọn khớp mục tiêu, override được ghi rõ.
- Material price/rate source khớp strategy, date và plant logic.
- UoM/price unit/currency được so trên cùng cơ sở.
- Transfer/reference được xác định; dữ liệu cũ không bị coi là phép tính mới.
- Overhead base/rate và additive inclusion được chứng minh.
- Total và cost component split khớp expected có căn cứ.
- Ca thiếu source và fallback được kiểm theo policy.
- Scenario độc lập có kết quả và bằng chứng riêng; không cộng dồn thay đổi vô tình.
- Các ca chưa chạy/ngoài phạm vi có lý do rõ.
- Không có price update ngoài nhiệm vụ được giao.

### 19.2. Mẫu bàn giao cấu hình

~~~text
CONFIG_CHANGE_REFERENCE:
BUSINESS_PURPOSE:
PRODUCT_EDITION_RELEASE_SCOPE:
ORGANIZATION_PLANTS:
LEDGER_VALUATION_VIEW_CURRENCIES:
COSTING_VARIANT_REAL_ID:
COSTING_TYPE_ALLOWED_UPDATE:
VALUATION_VARIANT_PLANT_LOGIC:
MATERIAL_STRATEGIES_AND_FALLBACK_POLICY:
ACTIVITY_RATE_SOURCE_VERSION_PLAN_CATEGORY:
DATE_CONTROL_AND_ALLOWED_OVERRIDES:
QUANTITY_CONTROL_AND_SELECTION_PRECEDENCE:
TRANSFER_REFERENCE_POLICY:
LOT_SIZE_AND_FIXED_QUANTITY_ASSUMPTIONS:
COSTING_SHEET_BASE_RATES_CONDITIONS:
ADDITIVE_AND_COST_COMPONENT_HANDLING:
SHARED_OBJECT_IMPACT:
EXPECTED_SCENARIOS:
EXECUTED_CASES_AND_EVIDENCE:
OPEN_DEFECTS_OR_BLOCKERS:
TRANSPORT_DEPLOYMENT_REFERENCE_IF_APPLICABLE:
PRICE_UPDATE_NOT_EXECUTED_OR_SEPARATE_REFERENCE:
BUSINESS_AND_TECHNICAL_REVIEW:
~~~

Bộ bàn giao cần cho người nhận tái lập logic và giải thích chênh lệch đến quantity, price và overhead. Một total cuối hoặc một ảnh valuation variant không đủ để kết luận toàn bộ phép tính đã được kiểm chứng.
