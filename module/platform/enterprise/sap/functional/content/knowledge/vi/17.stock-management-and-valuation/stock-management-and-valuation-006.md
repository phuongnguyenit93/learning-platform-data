# Theo dõi unrestricted-use, quality inspection và blocked stock

## 1. Tổng quantity chưa nói hàng có thể dùng thế nào

Một material có 100 EA trong plant có thể gồm 40 EA unrestricted-use, 45 EA quality inspection và 15 EA blocked. Câu “kho có 100 EA” đúng về một tổng lượng nhất định nhưng chưa trả lời được có thể xuất 60 EA cho sản xuất hay giao hàng hay không.

Theo dõi stock types là việc xác định **quantity đang ở loại tồn nào, thuộc phạm vi nào, vì sao nằm ở đó và cần bằng chứng gì để chuyển sang bước tiếp theo**. Nó nối Inventory Management với chất lượng, thực thi kho, planning và valuation.

SAP mô tả cần theo dõi không chỉ lượng ở plant/storage location mà cả stock type. Quality inspection stock là stock có định giá nhưng chưa là unrestricted-use; blocked stock là own stock không dành cho sử dụng tự do. Nguồn: [SAP Help – Stocks in the Material Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/fc62bd534f22b44ce10000000a174cb4.html).

### 1.1. Mục tiêu học tập

Sau bài, người học cần có thể:

- Đọc riêng unrestricted-use, quality inspection (QI) và blocked stock.
- Cố định material, plant, SLoc, batch, ownership và thời điểm.
- Phân biệt stock category với availability, reservation, batch status và warehouse status.
- Nối QI với inspection lot, usage decision và stock posting.
- Đối chiếu biến động từng bucket, không đếm transfer như receipt mới.
- Phân biệt blocked stock thường với các loại GR blocked/returns khác.
- Ghi kết luận và bước tiếp theo có căn cứ.

### 1.2. Phạm vi và cách dùng ví dụ

Bài tập trung standard own valuated stock trong SAP MM-IM. Special stock, split valuation, batch status và warehouse integration được xem là các chiều cần bổ sung khi áp dụng.

Tên app, cột và trạng thái phụ thuộc edition/release/configuration. Các nguồn SAP được dẫn minh họa khả năng của phiên bản tương ứng; không suy mọi hệ đều có cùng màn hình hoặc tự động hóa.

Các material, batch, plant, lượng, tiền, inspection lot và snapshots trong bài là giả định học tập. Không có hệ SAP thật được đọc hoặc cập nhật. Expected từ mô hình phải được tách khỏi observed từ chứng từ thực tế.

## 2. Ba loại tồn chính

### 2.1. Unrestricted-use stock

Unrestricted-use biểu đạt stock được quản lý ở loại tồn sử dụng tự do trong Inventory Management. Nó không có cùng nghĩa với “toàn bộ quantity này chắc chắn dùng được cho bất kỳ nhu cầu nào ngay bây giờ”.

Còn cần đọc:

- Đúng plant/SLoc và batch mà nhu cầu cần không?
- Có quantity đã reserved hoặc scheduled for delivery không?
- Scope availability check áp dụng thế nào?
- Batch status, shelf life hoặc yêu cầu chọn batch có phù hợp không?
- Warehouse task/putaway/picking đã hoàn tất theo luồng chưa?
- Có special stock dành riêng cho sales order/project không?

Một report “unrestricted 80 EA” không tự chứng minh có thể issue 80 EA từ SLoc B nếu toàn bộ quantity ở SLoc A.

### 2.2. Quality inspection stock

QI là bucket theo dõi stock đang được quản lý ở trạng thái kiểm tra chất lượng trong Inventory Management. Trong own valuated stock, QI có thể đã được ghi nhận vào inventory value dù chưa chuyển sang unrestricted.

Cần phân biệt:

~~~text
Quantity nằm ở QI
→ Trạng thái tồn kho

Inspection lot và kết quả kiểm tra
→ Trạng thái quy trình QM

Usage decision
→ Quyết định về chất lượng theo lot

Stock posting
→ Tác động chuyển/tiêu thụ quantity theo quyết định và controls
~~~

Các đối tượng liên quan nhưng không đồng nhất. Không suy một trạng thái từ một cột duy nhất.

### 2.3. Blocked stock

Blocked stock dùng để quản lý own stock không dành cho sử dụng tự do. Lý do có thể là hàng lỗi, chờ phân loại, chờ quyết định trả supplier, rework hoặc disposition khác theo quy trình.

Blocked không tự đồng nghĩa:

- Chưa được định giá.
- Chắc chắn phải scrap.
- Chắc chắn phải trả supplier.
- Supplier bị khóa.
- Invoice bị payment block.
- PO chưa được phê duyệt.

Phải ghi lý do và owner xử lý. Một stock bucket cho biết quantity bị hạn chế, nhưng chưa thay quyết định nghiệp vụ về số hàng đó.

### 2.4. Valuation và khả năng sử dụng là hai chiều

Receipt vào unrestricted, QI hoặc blocked có thể tăng quantity/value đối với stock material có value update; bucket đích không tự làm mất valuation. Nguồn: [SAP Learning – Posting a Goods Receipt with Reference](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-a-goods-receipt-with-reference).

Mô hình nền:

| Bucket | Có quantity để theo dõi? | Có thể đã có inventory value? | Có thể coi như dùng tự do ngay? |
|---|---|---|---|
| Unrestricted own stock | Có | Có | Cần kiểm thêm demand/location/warehouse controls |
| QI own stock | Có | Có | Chưa suy như unrestricted |
| Blocked own stock | Có | Có | Chưa suy như unrestricted |

Nếu là material không value update, consignment hoặc nhánh non-valuated khác, cần đổi expected value theo scope ấy.

Không giảm inventory value về 0 chỉ vì stock được chuyển từ unrestricted sang blocked. Nếu cần write-down hoặc disposition, đó là quyết định/luồng có bằng chứng riêng.

## 3. Phân biệt stock category với các khái niệm gần giống

### 3.1. Reservation không tự chuyển stock thành blocked

SAP phân biệt reserved stock với stock category: quantity reserved có thể vẫn thuộc unrestricted-use trong Inventory Management, dù không được coi là sẵn dùng cho mục đích khác từ góc nhìn planning. Nguồn: [SAP Help – Other Stocks](https://help.sap.com/docs/PRODUCT_ID/96bf9ad642cf4b26a29595e3d573fb8c/ff62bd534f22b44ce10000000a174cb4.html).

Ví dụ:

~~~text
Unrestricted = 100 EA
Reservation = 70 EA

Không viết:
Unrestricted còn 30 EA, blocked tăng 70 EA
~~~

Stock category vẫn có thể hiển thị 100 EA unrestricted; availability/demand cần được tính theo checking/planning scope.

Cũng không cộng reservation 70 vào stock 100 thành 170 EA. Reservation là nhu cầu/đặt dành, không phải receipt.

### 3.2. Availability là kết quả kiểm tra theo mục đích

Inventory stock-type check và available-stock/planning check không phải một phép tính duy nhất. SAP mô tả checking rule có thể xác định các stocks, receipts và issues được xét; stock check còn theo cấp plant, storage location và special stock tương ứng. Nguồn: [SAP Help – Availability Check](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/8c64bd534f22b44ce10000000a174cb4.html?version=6.17.latest).

Do đó cần nêu câu hỏi:

~~~text
Có thể issue từ bucket này hiện tại không?
Có đủ để đáp ứng nhu cầu vào ngày X không?
Có thể xác nhận sales order không?
Có thể lấy batch này tại SLoc này không?
~~~

Các câu hỏi có thể dùng scope và controls khác nhau.

Không khẳng định QI/blocked “không bao giờ được tính trong mọi MRP/ATP”. Phải đọc cấu hình và semantics của phép kiểm tra cụ thể. Dù planning có xét một nguồn cung dự kiến, điều đó không tự cho phép xuất thực tế từ stock type bị hạn chế.

### 3.3. Restricted-use batch stock khác blocked stock

Restricted-use stock gắn với batch status management theo phạm vi áp dụng. SAP liệt kê nó riêng với blocked stock. Nguồn: [SAP Help – Stocks in the Material Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/fc62bd534f22b44ce10000000a174cb4.html).

Không dịch restricted và blocked thành cùng một nhãn rồi cộng/trừ tùy ý. Khi batch bị hạn chế, cần kiểm batch status, stock bucket và lượng liên quan ở từng SLoc.

Batch status cũng không đồng nghĩa inspection lot status. Một batch có thể liên quan nhiều receipt/lots và quantity ở nhiều bucket.

### 3.4. Stock type khác vị trí vật lý

SLoc hoặc bin tên “QC”, “HOLD”, “BLOCK” không tự tạo stock type QI/blocked. Ngược lại, QI stock có thể được quản lý tại cùng SLoc với unrestricted nhưng ở bucket khác.

Ví dụ:

~~~text
SLoc HOLD:
Unrestricted = 10 EA

SLoc MAIN:
Blocked = 10 EA
~~~

Đọc tên địa điểm không đủ để xác định category. Cần xem stock-type field và quy trình.

Với WM/EWM, còn có warehouse stock type và các bước putaway/picking. Không lấy mã stock type của warehouse áp trực tiếp như cùng mã MM-IM nếu chưa có mapping.

### 3.5. Những “block” ngoài tồn kho

| Khái niệm | Đối tượng chủ yếu |
|---|---|
| Blocked stock | Quantity ở bucket tồn kho |
| Supplier purchasing block | Dữ liệu supplier và kiểm soát mua |
| Invoice payment block | Invoice/accounting và thanh toán |
| PO approval status | Lifecycle phê duyệt chứng từ mua |
| Material status | Controls của material theo cấp/hoạt động |
| Batch restriction | Trạng thái batch theo setup |
| Warehouse block | Thực thi kho/bin/HU/stock theo thiết kế |

Một material có stock blocked không tự chứng minh supplier bị block. Mở khóa supplier cũng không tự chuyển quantity blocked sang unrestricted.

## 4. Bộ khóa theo dõi và thời điểm

### 4.1. Không gộp chỉ theo material number

Bộ khóa cơ bản:

~~~text
System/client hoặc tenant:
Edition/release:
Material:
Plant:
Storage location:
Batch:
Stock type:
Special stock / owner / sales order / project key nếu có:
Valuation type nếu có:
UoM và conversion:
Reporting date:
As-of của dữ liệu:
Bộ lọc/layout:
~~~

Nếu một batch có stock ở hai SLoc, tổng batch giúp nhìn quy mô nhưng không thay source stock của một issue cụ thể.

Nếu cùng material có own stock và supplier consignment, giữ hai ownership buckets. Cùng nằm trong kho không đồng nghĩa cùng valuation.

### 4.2. Chụp đủ ba bucket cùng lúc

| Material/batch | Plant/SLoc | Unrestricted | QI | Blocked | UoM | As-of |
|---|---|---:|---:|---:|---|---|
| Theo scope | Theo scope | Quantity | Quantity | Quantity | Unit | Thời điểm |

Nếu scope có restricted-use, stock in transfer/transit hoặc special stock, thêm cột/dòng riêng. Không ép tất cả quantity vào ba cột trên để tổng khớp.

Chỉ dùng:

~~~text
Total trong scope = U + QI + B
~~~

khi đã xác nhận scope chỉ gồm ba bucket ấy. Nếu còn stock khác, công thức phải bổ sung đúng phần.

### 4.3. Reporting date khác thời điểm truy xuất

Một báo cáo nhìn về ngày cũ vẫn có thể được chạy sau khi có backdated postings. Ghi cả:

~~~text
Ngày nghiệp vụ cần xem:
Thời điểm dữ liệu được lấy:
Posting-date range dùng đối chiếu:
Các posting nhập muộn liên quan:
~~~

Hai báo cáo cùng material nhưng khác reporting date/as-of có thể khác nhau hợp lệ.

Không lấy current stock trừ một nhóm movements thiếu scope để coi là historical stock chính thức.

### 4.4. Cột ẩn và quyền xem value

Trước khi nói “không có QI/blocked”, kiểm layout có ẩn cột/dòng không. Kiểm plant/SLoc, zero-stock filter, batch và special stock selections.

Một value column bằng 0 cũng chưa chứng minh stock không valuated. Trong app Stock – Multiple Materials, SAP nêu authorization có thể làm các cột stock value hiển thị 0; cách tính current-price và historical-price values cũng khác nhau. Nguồn: [SAP Help – Stock – Multiple Materials](https://help.sap.com/docs/sap_s4hana_cloud/aff0b3f5f46c42a2b2c0fabfc233bab2/f27e02758591469fa489705a1d212df4.html?locale=ru-ru).

Khi kết luận value, ghi tên measure/currency/calculation method và quyền xem phù hợp. Không so hai cột có cách tính khác nhau rồi kết luận inventory mất giá.


## 5. Đọc stock overview và đi vào lịch sử

### 5.1. Chọn đúng công cụ

| Nhu cầu | Điểm bắt đầu có thể dùng |
|---|---|
| Một material, phân tích plant/SLoc và category | Stock – Single Material |
| Nhiều material cần lọc/so sánh | Stock – Multiple Materials |
| Movement gây ra biến động | Material Documents Overview/material document display |
| QI do inspection lot quản lý | Manage/Record Usage Decision và inspection lot display |
| Nhu cầu/availability | Stock-requirements/availability app phù hợp |
| Warehouse execution | WM/EWM stock/task/document flow theo thiết kế |

ERP/Private Edition có thể dùng các transaction/màn hình tương ứng như stock overview, nhưng không áp đường dẫn GUI như yêu cầu bắt buộc cho Public Edition.

### 5.2. Quy trình xem một material

Với Stock – Single Material (F1076), chọn material và reporting date, mở plant/SLoc, hiển thị các stock-type columns cần thiết rồi đi vào history/movements khi điều tra biến động. SAP mô tả app có table/diagram, stock history và drill-down tới material document items. Nguồn: [SAP Help – Stock – Single Material](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/b8e0c165c62e445190fd8997dc5a49b0.html?ai=true).

Các bước phân tích:

1. Chọn đúng material, plant/SLoc và batch scope.
2. Đặt reporting date rõ ràng.
3. Hiển thị unrestricted, QI, blocked và các buckets ngoài phạm vi nếu có.
4. Ghi quantity/UoM cùng thời điểm.
5. Chọn bucket đang bất thường và mở movements/reference.
6. Đối chiếu lại sau khi xử lý hoặc có dữ liệu mới.

Đừng bắt đầu bằng thao tác Transfer chỉ vì app có nút điều hướng tới app cập nhật stock.

### 5.3. Giới hạn lịch sử của app

Trong tài liệu F1076 được dẫn, reservation-related open receipt/issue quantities không được theo dõi lịch sử theo cách stock quantities được theo dõi; đổi reporting date không làm các quantity reservation ấy đổi tương ứng. App cũng không tính được historical non-valuated GR blocked stock theo giới hạn nêu trong tài liệu. Nguồn: [SAP Help – Stock – Single Material](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/b8e0c165c62e445190fd8997dc5a49b0.html?ai=true).

Vì vậy không ghép historical stock và current reservation fields rồi gọi là một historical availability snapshot hoàn chỉnh.

Khi cần số liệu cuối kỳ có kiểm toán, xác định đúng report, phương pháp tính và các postings nhập muộn. Biểu đồ current stock giúp điều tra nhưng không tự thay mọi yêu cầu reconciliation FI.

### 5.4. Theo dõi bằng một bảng buckets

Mẫu:

| As-of | U | QI | B | Bucket khác | Sự kiện/reference |
|---|---:|---:|---:|---:|---|
| T0 | Quantity | Quantity | Quantity | Quantity | Baseline |
| T1 | Quantity | Quantity | Quantity | Quantity | Receipt/transfer/issue |
| T2 | Quantity | Quantity | Quantity | Quantity | Quyết định/stock posting |

Không ghi một dòng “đã release” mà thiếu quantity nguồn/đích. Release có thể chỉ áp một phần.

Giữ material document number/year/item và inspection lot reference trong cột evidence hoặc một bảng liên kết. Nếu chỉ lưu tổng, người sau không biết quantity đã đổi do quyết định nào.

## 6. QI stock và quy trình chất lượng

### 6.1. QI không bảo đảm có inspection lot

SAP nêu tạo inspection lot và posting vào inspection stock là hai hoạt động độc lập. Có thể có QI stock không tạo lot, và có thể có inspection lot nhưng goods được post thẳng vào unrestricted theo settings. Nguồn: [SAP Help – Stock Posting Options](https://help.sap.com/docs/SAP_ERP/250374f0514e4e0f9057066374265eba/9b13c453f57eb44ce10000000a174cb4.html).

Khi QI không có lot nhìn thấy, kiểm:

- QM và stock-relevant inspection type có active không?
- Receipt/movement có reference nào?
- Có filter/status/authorization che lot không?
- Material đang dùng IM-managed QI hay QM-managed inspection stock?
- Lot đã được tạo ở hệ/đối tượng khác theo integration không?

Không tự tạo thêm lot hoặc chuyển 321 chỉ để report hết QI mà chưa biết cơ chế quản lý.

### 6.2. Lot stock-relevant khác mọi inspection lot

Không phải mọi lot đều quản lý inventory stock. SAP Learning phân biệt stock-relevant origins và lưu ý manually created inspection lots không phải stock-relevant theo cơ chế được mô tả. Nguồn: [SAP Learning – Describing the Required Master Data](https://learning.sap.com/courses/performing-quality-management-at-goods-receipt-and-during-goods-movement/describing-the-required-master-data_fce20ccd-d128-4be8-a2b0-7a73852581c0).

Muốn đối chiếu 60 EA QI, cần xác nhận lot nào thực sự quản lý quantity ấy, không chỉ tìm một lot cùng material.

Một batch có thể gồm quantity nhận từ nhiều lần giao/lots. Lot quantity 60 không chứng minh total stock của batch chỉ có 60.

### 6.3. Theo dõi bốn lớp

| Lớp | Bằng chứng cần đọc |
|---|---|
| Inspection | Lot, origin, quantity, characteristics/results và trạng thái |
| Decision | Usage decision code, người/thời điểm và ý nghĩa nghiệp vụ |
| Stock posting | Quantity đã post, quantity còn phải post, target/scrap/return |
| Inventory | Bucket hiện tại theo material/plant/SLoc/batch và movements |

Một result “inspection completed” không tự trả lời stock posting đã complete chưa. Một UD recorded không tự trả lời inventory đã chuyển bao nhiêu.

### 6.4. Đã có UD nhưng QI vẫn còn

Automatic stock posting phụ thuộc cấu hình/UD code. SAP Learning nêu trường hợp usage decision được ghi nhưng stock chưa tự chuyển; Quality Engineer cần thực hiện stock posting phù hợp. Nguồn: [SAP Learning – Configuring Usage Decisions](https://learning.sap.com/courses/implementing-sap-s-4hana-quality-management/configuring-usage-decisions_a1fd7643-816b-407a-92c1-a8ff3e4a2b13).

Hướng điều tra:

~~~text
UD đã ghi thật chưa?
Code có automatic/background posting không?
Quantity đã phân bổ hết chưa?
Có lỗi posting/follow-on không?
Đang chờ thao tác stock posting hay job?
Có batch/SLoc khác giữ phần quantity còn lại không?
~~~

Không ghi “QM đã duyệt nên SAP chắc chắn lỗi” chỉ vì QI chưa về 0. Trước hết so expected behavior của code/setup với actual postings.

### 6.5. Unrestricted cũng chưa chứng minh UD đã hoàn tất

SAP mô tả khả năng early stock posting từ lot trước usage decision trong luồng được phép. Nguồn: [SAP Learning – Performing Usage Decisions](https://learning.sap.com/courses/implementing-sap-s-4hana-quality-management/perfoming-usage-decisions_e926fbdd-a525-472d-8dfe-f34ebdc0849f).

Vì vậy:

~~~text
Không còn QI
≠ Chắc chắn đã có UD hoàn tất

Có UD
≠ Chắc chắn đã stock-post hết
~~~

Nếu cần chứng minh chất lượng đã được quyết định, đọc UD/lot records. Nếu cần chứng minh quantity sẵn trong unrestricted, đọc stock posting và inventory. Nếu chính sách yêu cầu cả hai, phải có cả hai nhóm bằng chứng.

Khả năng early posting không phải chỉ thị dùng nó để vượt kiểm tra chất lượng. Việc cho phép và điều kiện sử dụng phải theo quy trình của đơn vị.

### 6.6. Partial stock posting

Một lot có thể được phân bổ quantity sang nhiều đích, như unrestricted, blocked hoặc scrap theo luồng. SAP Learning có mô tả split quantity khi stock posting trong usage decision. Nguồn: [SAP Learning – Configuring Usage Decisions](https://learning.sap.com/courses/implementing-sap-s-4hana-quality-management/configuring-usage-decisions_a1fd7643-816b-407a-92c1-a8ff3e4a2b13).

Công thức theo dõi lot:

~~~text
Lot quantity thuộc phạm vi stock
= Quantity đã post tới các đích
+ Quantity tiêu thụ/scrap/return theo luồng
+ Quantity còn phải stock-post
+/- Các điều chỉnh/reversal được xác định
~~~

Các đích phải loại trừ nhau để không đếm trùng. Quantity đã post vào unrestricted sau đó được GI không được tính thêm như một disposition mới của lot chỉ vì thấy movement downstream.

Ví dụ 40 EA của lot:

~~~text
Unrestricted đã post: 30
Blocked đã post: 6
Còn phải post: 4
Tổng đối chiếu: 40
~~~

Nếu 10 EA trong số 30 unrestricted đã được tiêu thụ sau đó, current inventory từ lot có thể thấp hơn 40. Điều đó không tự là missing stock posting.

### 6.7. Worklist cần tìm đúng loại việc còn thiếu

Trong Record Usage Decision/ứng dụng tương ứng, phân biệt:

- Lots chưa có usage decision.
- Lots còn stock posting chưa hoàn tất.
- Lots bị status hoặc dữ liệu chặn.
- Lots có kết quả cần sửa/xử lý theo quyền.

SAP Learning mô tả worklist có thể tìm stock-relevant lots còn inspection stock/stock posting required, khác với worklist chưa có UD. Nguồn: [SAP Learning – Performing Usage Decisions](https://learning.sap.com/courses/implementing-sap-s-4hana-quality-management/perfoming-usage-decisions_e926fbdd-a525-472d-8dfe-f34ebdc0849f).

Nếu chỉ xem “chưa UD”, có thể bỏ sót lots đã có UD nhưng vẫn còn QI cần stock posting.

## 7. Blocked stock và quyết định xử lý

### 7.1. Theo dõi lý do, quantity và người xử lý

Một bảng blocked stock hữu ích cần:

~~~text
Material/batch/plant/SLoc:
Blocked quantity:
Nguồn phát sinh:
Ngày/thời điểm phát sinh:
Chứng từ/reference:
Lý do:
Tình trạng đánh giá:
Disposition được chọn hoặc còn chờ:
Owner:
Mốc xử lý:
Bằng chứng đóng việc:
~~~

Không mặc định blocked stock có một “ngày block” duy nhất ở cấp tổng material. Quantity có thể được cộng từ nhiều movement ở nhiều ngày.

### 7.2. Aging phải dựa trên các sự kiện

Nếu blocked hiện tại là 25 EA, có thể gồm 10 EA từ tháng trước và 15 EA hôm nay. Ghi “25 EA bị block 30 ngày” sẽ sai nếu chỉ lấy ngày cũ nhất áp cho toàn bộ.

Muốn có aging:

- Xác định blocked receipts/transfers và các lần giảm bucket.
- Chọn phương pháp phân bổ quantity theo age phù hợp quy trình/report.
- Giữ batch/reference và các disposition.
- Nêu rõ nếu chỉ có oldest-event indicator thay vì aging từng quantity.

Không tự coi một cách gán FIFO trong bảng phân tích là lịch sử vật lý chính xác nếu hệ không lưu trace ấy theo granularity đó.

### 7.3. Các bước tiếp theo có thể khác nhau

| Kết quả đánh giá | Hướng xử lý cần xem xét |
|---|---|
| Hàng đáp ứng điều kiện | Release sang unrestricted theo luồng được phép |
| Cần kiểm tra thêm | Chuyển/giữ ở nhánh kiểm tra phù hợp |
| Cần sửa/rework | Quy trình rework và trace cost/quantity |
| Trả supplier | Return reference và invoice/credit follow-on |
| Không còn sử dụng | Scrap/disposition với account assignment phù hợp |
| Dữ liệu posting sai | Correction/cancellation đúng chứng từ gốc |
| Chưa có quyết định | Giữ owner và bằng chứng cần bổ sung |

Mục tiêu không phải làm blocked về 0 bằng mọi cách. Mục tiêu là quantity ở đúng trạng thái theo quyết định được chứng minh.

### 7.4. Movement chỉ là bằng chứng thực hiện quyết định

Các mã chuẩn minh họa gồm 321 cho QI → unrestricted, 343 cho blocked → unrestricted và 349 cho blocked → QI. Chọn transaction/movement theo quy trình và controls thực tế. Nguồn: [SAP Help – Goods Movement Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/8b7b5fe73ef54063a2bfcfbe83cebd38.html).

Không chọn mã từ trí nhớ rồi xem đó là bằng chứng quyết định chất lượng. Với stock do QM quản lý, cần thao tác qua cơ chế thích hợp; với warehouse integration cần đọc cả follow-on.

Sau posting, mở chứng từ và chụp lại cả source/target. Nếu đổi category trong cùng valuation, total quantity/value có thể giữ nguyên; nếu scrap/return/ownership change thì phải kiểm thêm tác động khác.

## 8. Những bucket có tên giống nhưng khác ý nghĩa

### 8.1. Non-valuated GR blocked stock

Luồng 103 ghi nhận nhận hàng có điều kiện. SAP nêu quantity ở đây chưa tăng total valuated stock hoặc các stock types thông thường; không tạo accounting-relevant lines cho item 103 và được theo dõi qua PO history. Nguồn: [SAP Help – Posting a Goods Receipt into Goods Receipt Blocked Stock](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/d963bd534f22b44ce10000000a174cb4.html).

Không cộng nó vào blocked own valuated stock rồi nhân cùng price như thể hai bucket cùng nghĩa.

Khi release 105, đọc quantity còn GR blocked và quantity đã chuyển vào stock đích. 103 20 EA rồi 105 15 EA không phải receipt mới 35 EA.

### 8.2. Valuated GR blocked stock

107/109 thuộc nhánh valuated GR blocked, có thể dùng cho origin acceptance theo setup. Value đã có ở bước 107 trong luồng tương ứng; release 109 không phải định giá thêm cùng lượng hàng lần hai. Nguồn: [SAP Learning – Posting a Goods Receipt with Reference](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/posting-a-goods-receipt-with-reference).

Nó cũng không đồng nghĩa ordinary blocked stock hoặc QI. Giữ đúng category label và document reference trong báo cáo.

### 8.3. Returns và restricted-use

Inventory Stock Type trong mô hình dữ liệu SAP liệt kê riêng unrestricted, QI, returns, blocked, restricted-use và valuated GR blocked. Nguồn: [SAP Help – Inventory Stock Type](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/ee6ff9b281d8448f96b4fe6c89f2bdc8/b03aeebad0bb4594a1f0183dd1aeeeab.html).

Không áp mã stock identifier của CDS như mã input cho mọi UI/API; mỗi interface có contract riêng.

Khi một report trả “Returns”, không tự đổi tên thành “blocked” để gộp báo cáo. Cần hiểu owner, valuation và quy trình follow-on.

### 8.4. Special stock và ownership

Supplier consignment có thể có unrestricted/QI/blocked category nhưng vẫn thuộc supplier. Stock O ở subcontractor có thể nằm ngoài kho doanh nghiệp nhưng vẫn là own valuated stock theo luồng.

Vì vậy, category và owner là hai chiều độc lập cần giữ khi tổng hợp. Không lấy unrestricted consignment cộng vào unrestricted own stock rồi coi toàn bộ là own inventory value.

Nếu câu hỏi chỉ tập trung own stock trong plant, ghi rõ các special stocks bị loại khỏi scope thay vì làm chúng biến mất khỏi reconciliation mà không giải thích.


## 9. Ca theo dõi từng phần STK-OBS-06

### 9.1. Dữ kiện riêng của ca

Ca giả định, không liên quan các bài/ca khác:

| Thuộc tính | Giá trị |
|---|---|
| Company code / plant | C910 / P910 |
| Material / batch | MAT-ST-91 / BATCH-91A |
| Storage location | R910 |
| Ownership | Own stock |
| Price control | S |
| Standard price | 120.000 VND/EA, price unit 1 EA |
| UoM | EA; entry và base giống nhau |
| Valuation type / special stock | Không dùng trong ca |
| Receipt mới | 60 EA vào QI, valuated |
| Inspection lot mới | LOT-91, stock-relevant, quản lý 60 EA receipt mới |
| UD setup | Code giả định UD-X cho disposition từng phần; không tự động stock-post khi ghi UD |
| Warehouse integration | Không có bước ngoài IM trong mô hình |
| Thuế/phí/FX/price change/closing | Bỏ qua trong khoảng phân tích |

UD-X là mã học tập, không phải UD code chuẩn cần có trên mọi hệ thống.

Initial stock cùng material/batch/SLoc gồm:

~~~text
Unrestricted = 40 EA
QI = 0 EA
Blocked = 8 EA từ nguồn cũ
Total = 48 EA
Value theo mô hình = 48 × 120.000 = 5.760.000 VND
~~~

8 EA blocked cũ không thuộc receipt 60 EA/LOT-91. Điểm này giúp phân biệt batch total với quantity của một inspection lot.

### 9.2. Chuỗi snapshots mô phỏng

| Snapshot | Sự kiện từ bước trước |
|---|---|
| S0 | Baseline ban đầu |
| S1 | GR 60 EA vào QI, tạo LOT-91 theo setup |
| S2 | Quality Engineer ghi UD-X; chưa stock-post quantity |
| S3 | Stock-post 45 EA sang unrestricted, 10 EA sang blocked; còn 5 EA chưa stock-post |
| S4 | Stock-post nốt 5 EA: 3 EA unrestricted, 2 EA scrap |
| S5 | GI 20 EA từ unrestricted theo nhu cầu hợp lệ |
| S6 | Sau đánh giá/disposition hợp lệ, release 6 EA blocked sang unrestricted |

Alias chứng từ:

~~~text
D-GR: receipt 60 EA
UD-91: usage decision LOT-91
D-SP1: split stock posting tại S3
D-SP2: phần stock posting còn lại tại S4
D-GI: issue 20 EA tại S5
D-BR: release blocked 6 EA tại S6
~~~

Khi áp dụng thực tế, cần ghi số/năm/item của material documents và lot/decision keys. Alias không thay khóa SAP.

### 9.3. Bảng quantity và value expected

| Snapshot | U | QI | B | Total EA | Stock value VND |
|---|---:|---:|---:|---:|---:|
| S0 | 40 | 0 | 8 | 48 | 5.760.000 |
| S1 | 40 | 60 | 8 | 108 | 12.960.000 |
| S2 | 40 | 60 | 8 | 108 | 12.960.000 |
| S3 | 85 | 5 | 18 | 108 | 12.960.000 |
| S4 | 88 | 0 | 18 | 106 | 12.720.000 |
| S5 | 68 | 0 | 18 | 86 | 10.320.000 |
| S6 | 74 | 0 | 12 | 86 | 10.320.000 |

Đây là expected theo standard price cố định, không có posting ngoài dữ kiện. Observed FI/valuation chưa được cung cấp.

### 9.4. S1: đã nhận, chưa giải quyết stock quality

Sau receipt:

~~~text
QI tăng 60
Unrestricted giữ 40
Blocked cũ giữ 8
Total tăng 60
~~~

Cần đọc D-GR có đúng material/batch/R910, quantity 60 và target QI không; LOT-91 có stock-relevant quantity đúng 60 không.

Không nói toàn bộ 108 EA của batch đang chờ kiểm. Chỉ có 60 EA QI mới theo dữ kiện; còn 40 unrestricted và 8 blocked cũ có lịch sử riêng.

Value tăng theo receipt không đồng nghĩa 60 EA đã được phép sử dụng như unrestricted.

### 9.5. S2: có UD, quantity chưa chuyển

UD-91 đã được ghi nhưng setup của ca không tự stock-post. Vì vậy S2 vẫn giống S1 về inventory buckets.

Kết luận phù hợp:

~~~text
Đã có quyết định UD-X cho LOT-91.
Còn 60 EA phải được phân bổ/stock-post theo quyết định và luồng.
Unrestricted hiện tại vẫn 40 EA.
~~~

Không ghi “chưa kiểm tra chất lượng” chỉ vì QI vẫn 60. Cũng không ghi “đã release 60” chỉ vì UD đã có.

Bước tiếp theo là kiểm quantity-to-post, disposition và thực hiện/hoàn tất stock posting theo quyền/quy trình, không tạo UD mới để thay thao tác còn thiếu.

### 9.6. S3: partial posting và hai nhóm bị hạn chế

Posting:

~~~text
QI: 60 − 45 − 10 = 5
U: 40 + 45 = 85
B: 8 + 10 = 18
Total: 85 + 5 + 18 = 108
~~~

Ở snapshot này:

- 5 EA QI của LOT-91 còn chưa stock-post.
- 10 EA mới đã chuyển blocked theo disposition.
- 8 EA blocked cũ vẫn còn trong bucket.
- Không có receipt mới từ việc chuyển category.
- Không có consumption chỉ vì 10 EA chuyển sang blocked.

Bước tiếp theo cho 5 EA là hoàn tất stock posting/kiểm lỗi pending. Bước tiếp theo cho 18 EA blocked là theo dõi disposition, giữ nguồn cũ/mới khi có bằng chứng phù hợp.

Không gom 5 QI +18 blocked thành “23 EA chưa có UD”. QI residual và blocked disposition là những việc khác nhau.

### 9.7. S4: QI hết nhưng total giảm do scrap

Phần 5 EA còn lại được xử lý:

~~~text
QI giảm 5
U tăng 3
Scrap 2
~~~

Current buckets:

~~~text
U = 88
QI = 0
B = 18
Total = 106 EA
~~~

Đối chiếu riêng disposition ban đầu của LOT-91:

~~~text
Đã stock-post tới unrestricted = 45 + 3 = 48
Đã stock-post tới blocked = 10
Scrap từ lot = 2
Còn phải stock-post = 0
Tổng = 48 + 10 + 2 = 60 EA
~~~

Không báo thiếu 2 EA khi chỉ so 60 receipt với current inventory mà bỏ scrap. Cần D-SP2 và accounting/disposition evidence của 2 EA ấy.

Stock value expected giảm 2 ×120.000 =240.000 VND do scrap trong mô hình. Chuyển QI sang U/B trước đó không tự làm total value giảm.

### 9.8. S5: downstream consumption làm current stock thấp hơn disposition history

GI 20 EA từ unrestricted:

~~~text
U = 88 − 20 = 68
QI = 0
B = 18
Total = 86 EA
~~~

Không kết luận lot stock posting sai vì current quantity thấp hơn tổng receipt và initial stock. Đã có D-GI downstream.

Cũng không tự gán 20 EA GI là đã dùng riêng receipt mới hay stock cũ nếu dữ liệu trace không chứng minh allocation ấy. Batch bucket và lot history phải được đọc theo granularity thực tế.

### 9.9. S6: release blocked không tạo receipt mới

D-BR chuyển 6 EA từ blocked sang unrestricted sau quyết định hợp lệ:

~~~text
U: 68 → 74
B: 18 → 12
QI: 0
Total: 86, không đổi
Value: 10.320.000 VND, không đổi trong baseline
~~~

Không sửa quantity GR từ 60 thành 66. Không cộng 6 này vào disposition ban đầu của lot như một lô nhận mới.

Nếu cần biết 12 blocked còn lại thuộc nguồn nào, mở quyết định/reference và trace hiện có. Không suy chỉ từ một subtotal batch.

### 9.10. Đối chiếu cuối ca

Quantity toàn scope:

~~~text
Opening = 48
GR = +60
Scrap = −2
GI = −20
Category transfers ròng toàn scope = 0

Closing = 48 + 60 − 2 − 20 = 86 EA
~~~

Value expected:

~~~text
5.760.000 + 7.200.000 − 240.000 − 2.400.000
= 10.320.000 VND
~~~

Phân tích theo standard price:

~~~text
U: 74 ×120.000 = 8.880.000
B: 12 ×120.000 = 1.440.000
Tổng = 10.320.000
~~~

Phép phân bổ này phục vụ phân tích trong ca, không chứng minh SAP có G/L inventory riêng cho mỗi stock category.

### 9.11. Có thể đáp ứng yêu cầu 80 EA unrestricted không?

Tại S6, total là 86 nhưng unrestricted chỉ 74. Nếu yêu cầu phải lấy từ unrestricted của chính bucket này, không có negative stock/sourcing khác trong ca, thì chưa có đủ 80 EA theo stock-type quantity.

Không tự release 6 blocked để bù thiếu nếu chưa có quyết định hợp lệ. Cần người chịu trách nhiệm đánh giá disposition hoặc nguồn cung khác.

Nếu yêu cầu mới là 60 EA, số U74 vẫn chưa đủ để hứa chắc chắn: phải kiểm reservation, demand, batch/warehouse controls và scope availability của nhu cầu ấy.

### 9.12. Evidence cần thu khi thực hiện trên hệ thật

| Kết luận | Evidence |
|---|---|
| GR vào QI 60 | D-GR, stock bucket và LOT-91 |
| UD đã ghi | Decision code/user/time và lot record |
| UD chưa làm stock chuyển | Setup/code behavior cùng absence/pending posting đã kiểm |
| Partial posting 45/10/5 | D-SP1, quantities posted/to-post và current buckets |
| Scrap 2 | D-SP2, disposition và accounting impact |
| QI hết | Stock snapshot cùng lot stock-posting completion |
| GI 20 | D-GI, source/reference và accounting/cost assignment |
| Blocked release 6 | D-BR, decision và source-target |
| Closing 86/value expected | Reconciliation quantity và FI/valuation observed nếu cần |

Không điền “đã xác minh” nếu chỉ có bảng expected trong bài.

## 10. Chọn bước tiếp theo từ snapshot

### 10.1. Ma trận điều tra

| Quan sát | Cần mở thêm | Bước tiếp theo có căn cứ |
|---|---|---|
| QI tăng sau GR | GR/material master/inspection setup/lot | Xác nhận đúng bucket và luồng chất lượng |
| QI có nhưng chưa thấy lot | QM relevance, filters, reference | Phân biệt IM-managed QI và lot-managed stock |
| Lot chưa có UD | Results/status/prerequisites và owner | Hoàn tất kiểm tra/quyết định theo quy trình |
| Đã có UD, QI còn | Posted/to-post quantities, code/job/error | Hoàn tất stock posting hoặc xử lý nguyên nhân |
| QI hết, UD chưa có | Early posting/reference và lot state | Kiểm quy trình decision còn lại, không suy đã hoàn tất |
| Blocked lâu ngày | Movements, reason, owner, disposition | Đánh giá release/rework/return/scrap theo bằng chứng |
| U đủ ở plant nhưng source SLoc thiếu | SLoc/batch/demand/transfer | Tìm đúng nguồn và luồng chuyển phù hợp |
| Total giảm sau kiểm tra | Scrap/sample/return/GI/reversal | Reconcile quantity ra khỏi scope |
| Stock value 0 | Ownership, value update, measure, authorization | Chưa kết luận stock không valuated |
| UI và warehouse khác nhau | As-of, mapping, task/queue | Đối soát integration theo lifecycle |
| Stock type đúng nhưng không issue được | Availability/batch/user/period/reference | Điều tra controls khác, không đổi category tùy ý |

Ma trận là hướng đọc, không phải lệnh tự động post. Mỗi bước cần đúng đối tượng và thẩm quyền nghiệp vụ.

### 10.2. Theo dõi owner theo loại việc

| Việc còn lại | Nhóm thường cần phối hợp |
|---|---|
| Kết quả/usage decision | Quality |
| Quantity-to-post hoặc lỗi stock posting | Quality, Inventory và nhóm kỹ thuật nếu cần |
| Blocked disposition | Quality/Inventory/Purchasing theo nguyên nhân |
| Return supplier/credit follow-on | Purchasing, kho và AP/FI theo scope |
| Availability cho sản xuất | Planning/Production và Inventory |
| Putaway/picking status | Warehouse |
| Value/accounting mismatch | MM valuation và FI/CO |
| Báo cáo/filter/authorization | Functional/reporting/security owner |

Không giao mọi stock bị hạn chế cho cùng một nhóm chỉ vì đều không xuất được.

### 10.3. Phân biệt vấn đề nghiệp vụ với dữ liệu chậm

Nếu chất lượng cung cấp UD đã ghi nhưng app stock chưa đổi:

1. Xác nhận cùng material/batch/lot.
2. Kiểm quantity đã stock-post hay mới decision.
3. Kiểm material document đã tồn tại chưa.
4. Kiểm snapshot/filter/reporting date.
5. Nếu tích hợp, kiểm source/target update và lỗi.
6. Chỉ khi có bằng chứng mới kết luận thiếu thao tác hoặc lỗi hệ thống.

Không tạo stock posting thứ hai khi chứng từ đầu đã post nhưng app đang hiển thị cũ.

### 10.4. Bàn giao bằng một câu đủ nghĩa

Ví dụ tại S3:

~~~text
MAT-ST-91/BATCH-91A, P910/R910, snapshot S3 mô phỏng:
U85, QI5, B18 EA. LOT-91 đã có UD-X; D-SP1 đã post 45 sang U,
10 sang B; còn 5 phải stock-post. B18 gồm nguồn cũ và disposition
mới, cần theo dõi riêng theo trace hiện có. Chưa có FI observed.
Bước tiếp: Quality/Inventory hoàn tất quantity-to-post 5 EA và
xác nhận disposition blocked; không tạo GR mới.
~~~

Câu này giúp người nhận phân biệt việc còn thiếu ở lot với số blocked đang chờ xử lý.


## 11. Cách tính biến động và giữ dấu vết

### 11.1. Công thức theo bucket

Với cùng scope và UoM:

~~~text
U cuối
= U đầu
+ Receipt vào U
+ Chuyển từ QI/B/bucket khác vào U
− Issue từ U
− Chuyển từ U ra bucket khác
+/- Reversal/correction tác động U

QI cuối
= QI đầu
+ Receipt/chuyển vào QI
− Stock posting ra khỏi QI
+/- Reversal/correction tác động QI

B cuối
= B đầu
+ Receipt/chuyển vào B
− Release/return/scrap/transfer ra khỏi B
+/- Reversal/correction tác động B
~~~

Giữ từng loại quantity và reference, không chỉ một cột “net movement” nếu cần giải thích nguyên nhân.

### 11.2. Tổng không đổi chưa chứng minh category đúng

Nếu 10 EA đáng lẽ ở blocked nhưng được post vào unrestricted, total có thể vẫn đúng. Reconciliation total không phát hiện được lỗi classification này.

Vì vậy cần kiểm:

~~~text
Total balance
+ Bucket balances
+ Reference/process correctness
~~~

Cùng nguyên tắc, U tăng 10 và QI giảm 10 chưa chứng minh đã có quyết định chất lượng phù hợp. Phải nối chứng từ với lot/decision trong scope.

### 11.3. Reversal và downstream documents

Nếu stock posting bị reverse, không xóa dòng cũ khỏi lịch sử mà bỏ dấu vết. Ghép original và cancellation theo document/year/item và tính net.

Nếu quantity đã được issue, transfer sang SLoc khác hoặc dùng trong delivery, việc đảo category posting có thể bị ràng buộc bởi trạng thái hiện tại. Không đưa quantity trở lại QI trên bảng phân tích rồi coi hệ đã xử lý.

Tách:

- Trạng thái lịch sử lúc posting.
- Current stock còn trong bucket.
- Follow-on đã tiêu thụ/chuyển quantity.
- Correction được phép và thực tế đã thực hiện.

### 11.4. Mẫu theo dõi hằng ngày

~~~text
Material/batch/plant/SLoc:
Ownership/valuation scope:
UoM:
Reporting date và as-of:

U:
QI:
B:
Các bucket khác:

QI detail:
- Lot/reference:
- UD status:
- Stock posted:
- Quantity còn phải post:
- Error/pending/job nếu có:

Blocked detail:
- Nguồn và lý do:
- Disposition:
- Owner và mốc tiếp:
- Trace/aging method:

Movements từ snapshot trước:
Reconciliation:
Điểm chưa đủ bằng chứng:
Bước tiếp theo:
~~~

Không cần mỗi ngày tạo một báo cáo dài cho mọi material. Dùng mẫu cho các đối tượng cần điều tra, rồi tổng hợp danh sách công việc theo owner và mức ảnh hưởng thực tế.

### 11.5. Chỉ số theo dõi phải có định nghĩa

| Chỉ số | Điều cần định nghĩa |
|---|---|
| Total QI quantity | Material/UoM/scope, có gồm special stock không? |
| QI có UD nhưng chưa post hết | Lot stock-relevant, posted/to-post và snapshot |
| Blocked aging | Age của event/quantity nào, phương pháp phân bổ? |
| Quantity đủ dùng cho nhu cầu | Demand/date/checking scope và nguồn được phép |
| Giá trị stock bị hạn chế | Measure, current/historical price, currency, ownership |
| Số hồ sơ quá hạn | Owner, due date và trạng thái công việc |

Không cộng EA, KG và L của nhiều material thành một quantity KPI duy nhất mà không có định nghĩa quy đổi hợp lệ. Có thể đếm material/lot/case hoặc dùng value đã thống nhất scope khi phù hợp.

## 12. Bài tự thực hành

Các tình huống dưới đây độc lập với STK-OBS-06.

### 12.1. Đề A — QI còn sau usage decision

Material MAT-Q-EX tại plant P960, SLoc S960:

~~~text
Own valuated stock, không special stock/split valuation
Standard price cố định 90.000 VND/EA
Entry/base unit: EA
Không posting khác, không FX/price change/closing

Snapshot A0:
U = 30 EA
QI = 50 EA, thuộc lot stock-relevant LOT-EX
B = 5 EA từ nguồn khác
~~~

Các diễn biến:

| Bước | Dữ kiện mô phỏng |
|---|---|
| A1 | Ghi usage decision, code không tự stock-post |
| A2 | Stock-post 35 EA QI sang U và 10 EA QI sang B |
| A3 | Xử lý 5 EA còn lại: 4 sang U, 1 scrap |
| A4 | GI 12 EA từ U |
| A5 | Release 3 EA B sang U theo quyết định hợp lệ |

Yêu cầu:

1. Tính U/QI/B/total sau mỗi bước.
2. Tính stock value đầu/cuối theo mô hình.
3. Tại A1, QI50 có chứng minh chưa có UD không?
4. Tại A2, bước tiếp theo cho QI5 khác B15 thế nào?
5. Đối chiếu disposition 50 EA của LOT-EX.
6. Có thể dùng current batch total để suy riêng quantity của lot mà không đọc history không?
7. Tại A5, total quantity có tăng 3 không?

### 12.2. Đề B — Phân biệt khái niệm

Mỗi dòng độc lập:

| Tình huống | Câu cần đánh giá |
|---|---|
| B1 | U100 EA, reserved70 EA: “blocked stock là 70” |
| B2 | U80 EA, QI0, lot chưa có UD: “chất lượng đã chấp nhận toàn bộ” |
| B3 | B20 EA, value column0: “stock chắc chắn không valuated” |
| B4 | Lot tạo thủ công không stock-relevant, cùng material có QI20: “lot này chắc chắn quản lý QI20” |
| B5 | SLoc tên HOLD có U10: “quantity10 này là blocked stock” |
| B6 | Plant U100 nhưng source SLoc chỉ U5: “có thể issue20 từ source đó vì plant đủ” |
| B7 | 10320 EA rồi 10515 EA: “đã nhận35 EA mới” |

Với mỗi câu, nêu vì sao đúng/chưa đủ/sai và evidence cần mở.

### 12.3. Đề C — Hàng blocked lâu ngày

Báo cáo hiện có 40 EA blocked cùng material/batch. Bạn tìm được:

~~~text
Ngày 01: tăng B 10 EA
Ngày 20: tăng B 30 EA
Chưa có dữ kiện về các lần giảm/reversal trước snapshot
~~~

Yêu cầu:

1. Có được gọi toàn bộ B40 là “đã block từ ngày01” không?
2. Cần gì để lập aging có thể giải thích?
3. Nếu muốn release toàn bộ40 chỉ để hết overdue, còn thiếu quyết định nào?
4. Viết một kết luận giới hạn phù hợp dữ kiện.

### 12.4. Đề D — Historical stock và reservation

Một người dùng đổi reporting date về cuối tháng trước trong F1076 rồi lấy:

~~~text
Historical unrestricted quantity
− Open Issue Quantity hiển thị
= “Stock chưa reserved tại cuối tháng trước”
~~~

Yêu cầu:

1. Vì sao phép tính có thể trộn thời điểm?
2. Cần kiểm semantics của fields nào?
3. Có thể báo con số ấy là historical availability chính thức ngay không?

Tự giải trước khi xem phần đối chiếu.

## 13. Kết quả tự đối chiếu

### 13.1. Đề A

| Snapshot | U | QI | B | Total EA |
|---|---:|---:|---:|---:|
| A0 | 30 | 50 | 5 | 85 |
| A1 | 30 | 50 | 5 | 85 |
| A2 | 65 | 5 | 15 | 85 |
| A3 | 69 | 0 | 15 | 84 |
| A4 | 57 | 0 | 15 | 72 |
| A5 | 60 | 0 | 12 | 72 |

Value:

~~~text
Opening = 85 ×90.000 = 7.650.000 VND
Scrap = 1 ×90.000 = 90.000
GI = 12 ×90.000 = 1.080.000
Closing = 7.650.000 − 90.000 − 1.080.000
        = 6.480.000 VND
~~~

A1 vẫn QI50 vì code không tự stock-post; không thể nói chưa có UD. Tại A2, QI5 cần hoàn tất quantity-to-post hoặc xử lý pending; B15 cần disposition theo nguồn/lý do, không đơn giản làm lại UD cho tất cả15.

Disposition LOT-EX:

~~~text
U posted = 35 +4 =39
B posted =10
Scrap =1
Remaining to post =0
Tổng =50 EA
~~~

GI12 sau đó là downstream consumption, không làm công thức disposition ban đầu thành sai. Không tự gán12 ấy cho lot cụ thể nếu trace không chứng minh.

A5 chỉ chuyển3 từ B sang U; total72 không tăng. Current total gồm quantity từ nguồn khác và các movements sau lot, nên không thể lấy tổng hiện tại thay lịch sử LOT-EX.

### 13.2. Đề B

| Tình huống | Đối chiếu |
|---|---|
| B1 | Sai. Reservation không tự biến U thành B; cần xem stock category và availability scope riêng |
| B2 | Chưa đủ. Có thể có early stock posting hoặc setup không post QI; phải đọc lot/UD và document flow |
| B3 | Chưa đủ. Kiểm ownership/value update, authorization và measure/calculation method |
| B4 | Sai suy luận. Cùng material chưa chứng minh link stock; cần stock-relevant lot/reference phù hợp |
| B5 | Sai. Tên SLoc không thay stock-type field |
| B6 | Chưa đủ/sai theo source bucket đã nêu nếu không có sourcing/negative-stock controls khác; kiểm source và checking scope |
| B7 | Sai. Hai giai đoạn của cùng lượng; còn GR blocked5 và lượng đã release15 theo dữ kiện |

Không correction dựa trên các câu rút gọn trước khi mở evidence liên quan.

### 13.3. Đề C

Không áp ngày01 cho toàn bộ40. Có ít nhất hai thời điểm tăng bucket, và chưa biết các reductions/reversals có làm thay đổi composition không.

Cần toàn bộ movements liên quan, current quantity đúng scope, trace/reference và phương pháp aging được định nghĩa. Nếu chỉ dùng ngày cũ nhất, phải gọi đúng là oldest-event indicator, không trình bày như age của mọi đơn vị hàng.

Release40 cần disposition hợp lệ, không chỉ lý do dashboard overdue.

Kết luận phù hợp:

~~~text
Hiện B40 theo snapshot. Đã thấy tăng10 ngày01 và tăng30 ngày20;
chưa hoàn tất lịch sử reductions/reversals nên chưa xác định aging
từng quantity. Cần đối chiếu movements và disposition trước khi
đề xuất release/return/scrap.
~~~

### 13.4. Đề D

Historical stock và reservation fields có thể không cùng thời điểm. Tài liệu F1076 nêu reservation quantities không được tracked historically như stock history, nên đổi reporting date không đổi tương ứng Open Receipt/Open Issue quantities.

Cần kiểm reporting date, measure semantics, snapshot của reservation/demand và scope availability. Chưa đủ cơ sở báo phép trừ ấy là historical availability chính thức.

## 14. Thuật ngữ

| Thuật ngữ | Nghĩa trong phạm vi bài |
|---|---|
| Unrestricted-use stock | Stock category sử dụng tự do trong IM, vẫn cần kiểm các controls theo nhu cầu |
| Quality inspection stock | Bucket QI, cần đọc cùng luồng kiểm tra/stock posting |
| Blocked stock | Own stock bị hạn chế sử dụng, cần disposition |
| Restricted-use stock | Category gắn batch status management theo setup |
| Inspection lot | Đối tượng quản lý kiểm tra; cần xác nhận stock relevance |
| Usage decision | Quyết định chất lượng ở lot, không đồng nhất với stock posting |
| Stock posting | Cập nhật quantity sang các đích/tiêu thụ theo luồng |
| Quantity-to-post | Phần còn phải xử lý trong stock posting theo object/scope |
| Disposition | Quyết định xử lý quantity: release, giữ, return, rework, scrap… |
| Reservation | Nhu cầu/đặt dành cho withdrawal, không phải stock category blocked |
| Availability | Kết quả theo demand/date/checking scope, không chỉ một subtotal stock |
| GR blocked stock | Bucket nhận có điều kiện; phải phân biệt non-valuated và valuated |
| Ownership | Quyền sở hữu stock, độc lập với vị trí và category |
| Aging | Tuổi quantity/event theo phương pháp và granularity được định nghĩa |
| Expected/Observed | Kết quả dự kiến/kết quả đã đọc được từ evidence cụ thể |

Một bản theo dõi đủ rõ phải nói được quantity nào đang ở U, QI hay B; thuộc material/batch/location/owner nào; có quyết định và stock posting gì; còn việc nào chưa hoàn tất. Từ đó mới chọn được bước tiếp theo mà không chuyển stock hoặc tạo chứng từ trùng.
