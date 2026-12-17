# Theo dõi trạng thái giao hàng cùng bằng chứng hoàn tất

## 1. Mục tiêu và phạm vi bài học

Trong quy trình bán hàng, câu “đã giao xong” có thể chỉ việc kho đã xuất hàng, khách đã nhận đủ, POD đã xác nhận hoặc hóa đơn đã được hạch toán. Các kết luận này cần những bằng chứng khác nhau. Một trạng thái màu xanh trên delivery không đủ để trả lời tất cả.

Bài học thuộc phạm vi SAP_FUNCTIONAL: cấu hình và kiểm chứng nghiệp vụ SAP bằng cách đối chiếu dữ liệu chủ, chứng từ và bút toán giữa bán hàng, kho, vận chuyển và tài chính. Trọng tâm ở đây là đọc trạng thái, xác định bằng chứng và xử lý ngoại lệ; không phải hướng dẫn cấu hình toàn bộ Shipping, EWM hoặc TM.

Sau bài học, người học có thể:

- Phân biệt trạng thái của sales order, outbound delivery, công việc kho, vận chuyển, POD, billing và khoản phải thu.
- Kiểm tra hoàn tất ở đúng delivery item trước khi kết luận cho header hoặc cả đơn hàng.
- Chứng minh PGI bằng chứng từ thực tế và chứng minh khách nhận hàng bằng nguồn đã được đối chiếu.
- Tách thời điểm sự kiện, thời điểm hệ thống ghi nhận và thời điểm báo cáo.
- Lập danh sách ngoại lệ có chủ sở hữu, hạn xử lý và tiêu chí đóng.
- Báo cáo trung thực khi hàng đã xuất nhưng bằng chứng nhận hàng chưa về hoặc khi POD đã xác nhận nhưng sai lệch vẫn còn.

**Các mã chứng từ, số lượng, thời điểm và số tiền trong bài đều là dữ liệu giả định độc lập. Chưa có thao tác nào được thực hiện trên hệ thống SAP.** Không dùng các mã này để tìm chứng từ có thật. Khi thực hành, ghi lại số chứng từ hệ thống cấp.

Bài sử dụng thuật ngữ PGI cho Post Goods Issue và POD cho Proof of Delivery. Tên ứng dụng và khả năng hiển thị phụ thuộc phiên bản, edition, business role và phạm vi triển khai. Một số tài liệu được dẫn thuộc SAP ERP LE-SHP; các hành vi đó được nêu rõ phạm vi, không mặc định áp dụng nguyên trạng cho mọi hệ thống S/4HANA.

## 2. Đọc trạng thái theo đối tượng và câu hỏi nghiệp vụ

### 2.1. Bản đồ trạng thái và bằng chứng

Bảng sau là khung kiểm soát của bài học. “Bằng chứng” nghĩa là dữ liệu có thể truy ngược đến đúng đối tượng, số lượng và thời điểm; không chỉ là một nhãn trạng thái.

| Lớp cần kiểm tra | Câu hỏi được trả lời | Bằng chứng cần đối chiếu | Chưa được suy ra |
|---|---|---|---|
| Sales order item | Còn nghĩa vụ giao bao nhiêu? | Lượng đặt, lượng thực hiện, phần còn mở, phần hủy được duyệt | Một delivery hoàn tất nghĩa là cả order hoàn tất |
| Outbound delivery | Đã tạo chứng từ cho chuyến nào, item nào? | Delivery, tham chiếu order, ship-to, địa điểm, lượng và đơn vị | Chứng từ được tạo nghĩa là hàng đã rời kho |
| Picking | Kho đã xác nhận lấy hàng đến mức nào? | Picking quantity, trạng thái và chứng từ/công việc kho liên quan | Đã picking nghĩa là PGI hoặc khách nhận |
| Packing/loading | Việc đóng gói hoặc xếp hàng đã đạt yêu cầu chưa? | Dữ liệu đóng gói, HU hoặc xác nhận xếp hàng nếu quy trình yêu cầu | Đã đóng gói nghĩa là giao thành công |
| Goods issue | Bút toán xuất hàng đã được ghi nhận chưa? | Chứng từ vật tư liên kết, quantity, plant, storage location, ngày và lịch sử đảo | PGI tự chứng minh khách nhận đủ |
| Vận chuyển | Hàng đã tới mốc nào trên hành trình? | Đối tượng vận chuyển, sự kiện, địa điểm, nguồn và ánh xạ tới delivery | Một trạng thái carrier thay thế mọi bằng chứng SAP |
| Khách nhận hàng | Khách đã nhận gì, ở đâu, lúc nào? | Bằng chứng nhận hàng hợp lệ, lượng thực nhận và ngoại lệ | Đã nhận đủ nghĩa là POD hoặc billing đã xử lý xong |
| POD | Quy trình xác nhận POD đang ở bước nào? | POD relevance, số lượng/chênh lệch, lý do, trạng thái, cơ chế xác nhận | Confirmed luôn có chữ ký khách được kiểm chứng độc lập |
| Billing và FI | Đã lập hóa đơn và hạch toán đến đâu? | Billing item, tham chiếu, số tiền, trạng thái chuyển kế toán, chứng từ FI | Có billing nghĩa là đã thu tiền |
| Thanh toán | Khoản phải thu đã được thanh toán hoặc xử lý chưa? | Chứng từ thanh toán và clearing phù hợp | Logistics complete nghĩa là AR cleared |

Trong API outbound delivery item, SAP công bố riêng các thuộc tính picking, packing, goods movement, POD, relevance và incompletion. Trường ActualDeliveryQuantity được mô tả là Delivery Quantity; tên “Actual” trong trường này không tự biến nó thành số lượng khách thực nhận. Khi đọc API hoặc trích xuất báo cáo, phải đọc định nghĩa thuộc tính và đơn vị đi kèm. [SAP Help – Outbound Delivery Items](https://help.sap.com/docs/SAP_S4HANA_CLOUD/588780cab2774a7ab9fffca3a7f919fe/3719380e965045c1a7ec98002a33ae83.html?q=Advance+Shipping+Notification)

### 2.2. Chuỗi kiểm tra thực dụng

Một luồng cơ bản có thể được đọc như sau:

~~~text
Order item và nghĩa vụ giao
        ↓
Delivery item được tạo
        ↓
Picking / packing / điều kiện kho liên quan
        ↓
Đủ điều kiện PGI
        ↓
PGI và chứng từ vật tư
        ↓
Vận chuyển và nhận hàng thực tế
        ↓
Đối chiếu bằng chứng / xử lý POD nếu áp dụng
        ↓
Billing và hạch toán FI
        ↓
Theo dõi khoản phải thu
~~~

Sơ đồ giúp xác định câu hỏi tiếp theo, không khẳng định mọi triển khai chạy tuần tự hoàn toàn. Bằng chứng nhận hàng có thể đến qua giao diện; billing có thể bị chặn hoặc áp dụng quy tắc khác; một số công việc có thể diễn ra song song. Vì vậy, báo cáo nên giữ các trạng thái thành cột riêng thay vì nén tất cả thành một cột “Done”.

Ví dụ, một dòng báo cáo có thể ghi:

> DEL-X / item 10: picking đủ 12 EA; PGI thuần 12 EA đã đối chiếu; chưa có bằng chứng khách nhận tại thời điểm chốt; POD chờ xử lý; chưa kết luận hoàn tất giao cho khách.

Cách ghi này cho người điều phối biết chính xác phần đã xong và việc còn thiếu.

### 2.3. “Sẵn sàng” là điều kiện cho bước sau

Trạng thái Ready for GI hoặc Ready for Shipping không phải bằng chứng PGI đã được ghi sổ. Trong phạm vi EWM early update được SAP mô tả, thông tin outbound delivery có thể được cập nhật về Logistics Execution sau picking/packing và trước goods issue. Cần kiểm tra đúng trạng thái và đúng hệ thống đích. [SAP Help – Early Updates for Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html)

Tương tự, một công việc kho hoàn tất chỉ kết luận cho công việc đó. Người kiểm tra phải hỏi: công việc nào, thuộc item nào, còn công việc liên quan nào mở, và phản hồi sang hệ thống quản lý delivery đã hoàn tất chưa?

Không dùng PGI để mặc định kết luận về chuyển quyền sở hữu, ghi nhận doanh thu hoặc điều kiện thanh toán. Các kết luận này cần điều khoản thương mại, thiết kế kế toán và quy trình thực tế tương ứng.

## 3. Kiểm tra item, relevance và số lượng trước khi đọc header

### 3.1. Header giúp sàng lọc; item giúp xác định nguyên nhân

Header là điểm vào để nhận diện delivery cần chú ý. Khi kết luận nghiệp vụ, mở danh sách item và kiểm tra từng item thuộc phạm vi. Một delivery có thể chứa hàng vật tư, dòng văn bản hoặc dòng có đặc tính xử lý khác nhau. Không ép mọi dòng phải có cùng picking, goods movement, POD và billing relevance.

Ví dụ giả định:

| Item | Nội dung | Picking/GI theo thiết kế ca | POD theo thiết kế ca | Cách kiểm tra |
|---|---|---|---|---|
| 10 | Hàng vật tư 20 EA | Có liên quan | Có liên quan | Đối chiếu quantity, PGI, bằng chứng nhận và POD |
| 20 | Hàng vật tư 5 EA | Có liên quan | Có liên quan | Kiểm tra riêng; item 10 xong không thay thế item 20 |
| 30 | Dòng hướng dẫn giao | Không liên quan | Không liên quan | Kiểm tra nội dung nếu cần; không yêu cầu PGI 0 EA |

Nếu item 10 hoàn tất và item 20 còn thiếu bằng chứng, không được coi delivery đã nhận đủ vì tổng quan nhìn có vẻ hoàn tất. Ngược lại, item không liên quan đến một công đoạn không phải lỗi chỉ vì không mang trạng thái Completed.

Với hàng có batch split, xác định cấp tổng hợp và cấp chi tiết trước khi cộng. Nếu parent thể hiện 10 EA và hai subitem thể hiện 6 EA, 4 EA, tổng hàng là 10 EA theo cấu trúc đó, không phải 20 EA. Dùng quy tắc chọn dòng rõ ràng trong báo cáo; giữ liên kết parent–subitem để truy vết.

### 3.2. Tách các đại lượng cùng mang tên “đã giao”

Nên định nghĩa số lượng theo một ngữ cảnh nhất quán:

| Đại lượng của báo cáo | Ý nghĩa trong bài |
|---|---|
| Lượng đặt hiện hành | Nghĩa vụ đặt hàng sau thay đổi đã phê duyệt |
| Lượng delivery | Lượng nằm trên delivery đang xét, chưa tự chứng minh PGI hoặc receipt |
| Lượng PGI gốc | Lượng của những sự kiện xuất hàng đã ghi nhận |
| Lượng đảo PGI | Lượng xuất đã được đảo bằng chứng từ liên quan |
| Lượng PGI thuần | PGI gốc trừ phần đảo thuộc cùng phạm vi |
| Lượng khách nhận có bằng chứng | Lượng thực nhận đã được đối chiếu theo tiêu chí của báo cáo |
| Lượng thiếu/thừa tranh chấp | Sai lệch chưa được giải quyết giữa các nguồn có liên quan |
| Lượng hủy được duyệt | Phần nghĩa vụ bị hủy bằng quy trình được phê duyệt |
| Lượng còn mở của order | Phần nghĩa vụ còn phải xử lý theo dữ liệu và quy tắc của order |

Không lấy “lượng đặt trừ lượng khách nhận” rồi gọi kết quả là open quantity chuẩn của SAP. Đơn hàng có thể đã có delivery, lịch giao, hủy phần còn lại hoặc quy tắc hoàn tất riêng. Công thức báo cáo quản trị phải được đặt tên và đối chiếu với chứng từ nguồn.

Trong một ca đơn giản không đổi đơn vị, không giao thừa và không phát sinh trả hàng:

~~~text
PGI thuần = Tổng PGI gốc – Tổng lượng đảo PGI

Lượng đã nhận có bằng chứng tại cutoff
  = Tổng lượng của các receipt đã được đối chiếu,
    đủ điều kiện và khả dụng trước hoặc tại cutoff
~~~

Trả hàng của khách là một luồng nghiệp vụ riêng. Không mặc định trừ lượng returns vào PGI gốc như thể đó là đảo PGI. Nếu cần báo cáo dòng hàng ròng sau trả hàng, lập thêm chỉ tiêu có tên và quy tắc riêng.

### 3.3. Đơn vị và chiều giá trị

Trước khi so sánh, kiểm tra đơn vị delivery, đơn vị cơ sở, đơn vị picking và đơn vị trên POD. Với ví dụ giả định 1 BOX = 12 EA, bằng chứng 2 BOX có thể tương đương 24 EA nếu quy đổi đúng cho vật tư và giao dịch đó. Không lấy 2 trừ 24 để kết luận thiếu 22.

Không cộng EA của các vật tư khác nhau để đánh giá “đủ hàng” cho một order. Chỉ số tổng hợp có thể dùng số item hoặc giá trị theo quy tắc báo cáo, nhưng việc đối chiếu đủ/thiếu vẫn cần ở cấp item và đơn vị phù hợp.

Khi so sánh giá trị, tách lượng, đơn giá, thuế, giảm giá, tiền tệ và giá vốn. Bài học sử dụng số tiền đơn giản để kiểm tra tính nhất quán; đó không phải kết quả định khoản mặc định cho mọi quy trình bán hàng.

## 4. Thiết kế hồ sơ bằng chứng và thời gian

### 4.1. Khóa đối chiếu tối thiểu

Một bằng chứng tốt cần nối được đến đúng phần giao hàng. Hồ sơ nên chứa:

- Hệ thống và môi trường, số delivery, item, order/item tham chiếu.
- Ship-to, địa chỉ/địa điểm nhận và định danh lô giao nếu một delivery đi qua nhiều chặng.
- Vật tư, batch/serial/HU nếu có yêu cầu, quantity và đơn vị.
- Loại sự kiện: PGI, nhận hàng, xác nhận POD, đảo hoặc điều chỉnh.
- Số chứng từ hay mã bằng chứng, nguồn phát hành và người/bộ phận kiểm tra.
- Thời điểm sự kiện, thời điểm nguồn ghi nhận, thời điểm hệ thống tiếp nhận và thời điểm xác minh.
- Ngoại lệ, phiên bản thay thế và quan hệ với bằng chứng trước.

Đây là yêu cầu kiểm soát của ca học, không phải danh sách trường bắt buộc giống nhau trong mọi ứng dụng SAP. Tùy triển khai, các thông tin có thể nằm trong chứng từ, attachment, hệ thống vận chuyển hoặc kho lưu bằng chứng được doanh nghiệp chấp thuận.

Một ảnh chụp có chữ “Delivered” nhưng không có delivery/item, lượng và nguồn không đủ để gán cho một dòng order cụ thể. Bằng chứng có mã tham chiếu đúng vẫn cần kiểm tra nội dung; gõ đúng số delivery không bảo đảm đúng người nhận hoặc đúng địa điểm.

### 4.2. Năm thời điểm cần phân biệt

| Thời điểm | Câu hỏi | Ví dụ |
|---|---|---|
| Sự kiện thực tế | Hàng được nhận lúc nào? | Khách nhận 22/12 lúc 15:20 |
| Ghi nhận tại nguồn | Nguồn tạo xác nhận lúc nào? | Thiết bị carrier ghi nhận sau khi giao |
| Tiếp nhận vào hệ thống theo dõi | Dữ liệu đến hệ thống lúc nào? | Giao diện tiếp nhận 23/12 lúc 08:20 |
| Xác minh nghiệp vụ | Người/quy tắc kiểm soát chấp nhận lúc nào? | Điều phối xác minh lúc 08:30 |
| Chốt và trích xuất báo cáo | Báo cáo phản ánh hiểu biết đến lúc nào? | Cutoff 22/12 lúc 18:00; xuất báo cáo lúc 18:05 |

Ngày posting của chứng từ vật tư cũng phải được giữ riêng nếu khác thời gian sự kiện hoặc thời gian tạo chứng từ. Không thay event time bằng extraction time để làm sạch dữ liệu.

Tài liệu API SAP lưu ý các cặp trường ngày–giờ được trình bày ở UTC; ngoại lệ là thuộc tính chỉ có ngày và không có trường giờ đi kèm. Vì vậy, phải xem định nghĩa chính xác của từng trường trước khi quy đổi múi giờ hoặc suy ra thời điểm. [SAP Help – Outbound Delivery Items, lưu ý về date/time](https://help.sap.com/docs/SAP_S4HANA_CLOUD/588780cab2774a7ab9fffca3a7f919fe/3719380e965045c1a7ec98002a33ae83.html?q=Advance+Shipping+Notification)

Trong bài, mọi giờ giả định đều theo Asia/Saigon, UTC+7. Khi lập báo cáo đa quốc gia, lưu cả múi giờ và quy tắc chuyển đổi; không so sánh trực tiếp 09:00 của hai địa điểm khác múi giờ.

### 4.3. “Chưa có bằng chứng” là một kết luận hợp lệ

Tại thời điểm chốt, có ba trường hợp khác nhau:

1. Có bằng chứng hợp lệ cho thấy khách đã nhận.
2. Có bằng chứng hợp lệ cho thấy giao chưa thành công hoặc chỉ nhận một phần.
3. Chưa đủ bằng chứng để kết luận.

Trường hợp 3 không được tự đổi thành “chưa giao” hoặc “đã giao”. Báo cáo phải chỉ ra phần chưa biết, chủ sở hữu và mốc cần bổ sung.

Khi bằng chứng đến sau nhưng mô tả một sự kiện đã xảy ra trước cutoff, giữ hai cách nhìn: báo cáo “đã biết tại cutoff” và báo cáo “sự kiện thực tế được xác lập về sau”. Nếu cần điều chỉnh báo cáo lịch sử, tạo phiên bản bổ sung với thời điểm và lý do điều chỉnh. Không âm thầm viết lại báo cáo cũ như thể dữ liệu đã có ngay từ đầu.

## 5. Đi từ monitor đến chứng từ nguồn

### 5.1. Chọn điểm vào phù hợp

Không cần ghi nhớ mọi transaction để theo dõi giao hàng. Cần biết công cụ đang trả lời câu hỏi nào và chuyển tới chứng từ nguồn khi kết luận.

| Điểm vào | Dùng trong việc theo dõi | Giới hạn cần nhớ |
|---|---|---|
| Manage Outbound Deliveries, F0867A | Tìm delivery, xem chi tiết, kiểm tra tình trạng GI | Danh sách không thay thế hồ sơ receipt |
| Manage Outbound Deliveries – VL06O | Lập worklist theo công đoạn đang chờ | Worklist theo picking hoặc GI không bao quát mọi ngoại lệ sau giao |
| Pick Outbound Delivery, F0868 | Xem/ghi nhận picking trong phạm vi ứng dụng hỗ trợ | Chọn đúng công cụ cho hàng và mô hình kho |
| Display Outbound Delivery, ví dụ VL03N nếu có | Đọc header, item và các quan hệ chứng từ | Dữ liệu hiển thị chịu ảnh hưởng quyền và phiên bản |
| Công cụ POD được triển khai | Xem relevance, lượng/chênh lệch và xác nhận | Phân biệt xem, lưu và xác nhận |
| Công cụ billing/FI | Đối chiếu lượng tính tiền, hạch toán và clearing | Không gộp invoice created với tiền đã thu |
| Công cụ carrier/TM/EWM liên quan | Tìm sự kiện hoặc công việc còn vướng | Phải ánh xạ đúng đối tượng sang delivery/item |

F0867A hỗ trợ xem danh sách delivery, mở chi tiết và xử lý post/reverse goods issue theo tình trạng hiện tại. Ứng dụng cũng có thể hiển thị returns deliveries; khi lập danh sách outbound bán hàng phải kiểm soát loại chứng từ. [SAP Help – Manage Outbound Deliveries](https://help.sap.com/docs/PRODUCT_ID/aff0b3f5f46c42a2b2c0fabfc233bab2/7d9124f355bf4d2790e0776a68ea7bb6.html?locale=en-US&state=PRODUCTION&version=2602.500)

VL06O hỗ trợ worklist cho các công đoạn như phân phối sang kho, picking, xác nhận picking, loading và goods issue, đồng thời cho phép xem cả delivery mở và hoàn tất. Chọn worklist theo mục tiêu của ca trực. [SAP Help – Manage Outbound Deliveries – VL06O](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/5a084accc3ba450e89a6f7e3bc134b00.html)

F0868 tập trung vào picking và cho phép thực hiện GI khi đáp ứng điều kiện. Tài liệu của ứng dụng nêu giới hạn cho item có warehouse management hoặc batch; không suy rằng không thấy nút ở ứng dụng này nghĩa là toàn hệ thống không hỗ trợ quy trình đó. [SAP Help – Pick Outbound Delivery](https://help.sap.com/docs/PRODUCT_ID/aff0b3f5f46c42a2b2c0fabfc233bab2/a15a8a566641d95fe10000000a441470.html)

Bảng so sánh tính năng của SAP cho thấy các ứng dụng không có cùng phạm vi trường, attachment và document flow. Nếu thiếu thông tin, chuyển sang công cụ được cấp quyền và có khả năng phù hợp. [SAP Help – Feature Comparison for Outbound Deliveries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/2e378508a6ce43b9b712cd2d43167044.html)

### 5.2. Kiểm soát bộ lọc để không bỏ sót

Trước khi dùng một danh sách làm bằng chứng, ghi lại điều kiện chọn. Tối thiểu cần xem:

- Shipping point, plant, loại delivery và customer/ship-to.
- Trường ngày đang lọc: planned GI, actual GI, delivery date hoặc ngày sự kiện khác.
- Khoảng ngày, múi giờ và cutoff.
- Có loại trừ completed, reversed, blocked hoặc not relevant hay không.
- Có giới hạn do quyền truy cập, số dòng tối đa, phân trang hoặc đồng bộ dữ liệu hay không.
- Saved view đang dùng điều kiện ngày cố định hay điều kiện động.

Một danh sách “Ready for GI hôm nay” không có DEL-Y có thể chỉ vì DEL-Y đã PGI hoặc có ngày kế hoạch hôm qua. Không được kết luận DEL-Y chưa tồn tại. Hãy tìm trực tiếp theo số delivery trong phạm vi quyền của người kiểm tra và đối chiếu loại chứng từ.

Khi so sánh hai báo cáo, dùng cùng phạm vi và ghi thời điểm refresh. Nếu một báo cáo là ảnh chụp lúc 10:00 và báo cáo kia phản ánh dữ liệu lúc 10:30, chênh lệch có thể là giao dịch mới trong nửa giờ đó.

### 5.3. Truy vết PGI và lịch sử đảo

Trình tự kiểm tra một delivery item:

1. Xác nhận đúng order/item tham chiếu, vật tư, ship-to và đơn vị.
2. Đọc quantity trên delivery và trạng thái GI.
3. Mở chứng từ vật tư liên quan hoặc điểm tra cứu được hệ thống cung cấp.
4. Đối chiếu quantity, plant, storage location, ngày posting và quan hệ với delivery.
5. Tìm chứng từ đảo/điều chỉnh cùng quan hệ; tính lượng GI thuần trong phạm vi cần báo cáo.
6. Nếu kiểm tra tác động giá trị, mở chứng từ kế toán/giá trị thực sự được tạo trong quy trình đó.
7. Ghi nhận các khác biệt giữa trạng thái hiển thị và chứng từ nguồn, kèm thời điểm đọc.

Một test procedure của SAP cho quy trình cụ thể mô tả sau PGI có số chứng từ vật tư. Đây là ví dụ về kết quả cần truy vết, không phải chỉ dừng ở thông báo thành công. [SAP Help – Post Goods Issue for an Outbound Delivery](https://help.sap.com/docs/s4hana-cloud-best-practices/substance-volume-tracking-4ol-es/post-goods-issue-for-outbound-delivery)

Trong bài thực hành, nếu chỉ có ảnh nút Post GI được bấm mà chưa có kết quả đọc lại, đánh dấu “chưa đủ bằng chứng PGI”. Nếu thông báo hoặc giao diện bị timeout, chuyển sang kiểm tra trạng thái đích; không tự bấm lại trước khi biết lần đầu đã tạo chứng từ hay chưa.

### 5.4. Document flow và output trả lời các câu hỏi khác nhau

Document flow giúp nối chứng từ và tìm bước tiếp theo. Tuy nhiên, hình process flow trong một ứng dụng có thể là biểu diễn rút gọn theo vai trò. SAP phân biệt process flow của công cụ billing với document flow có phạm vi rộng hơn. Vì vậy, một nút không xuất hiện trên sơ đồ hiện tại chưa đủ chứng minh chứng từ không tồn tại. [SAP Help – Functional Details: Manage Billing Documents – Version 2](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/e097b4d95c9946d49f48bba5ddfd61b3.html)

Delivery note, picking list và packing list là output nghiệp vụ. SAP cho phép xem tình trạng output, kênh, người nhận, PDF và gửi lại output. Những trạng thái này cần được đọc theo mục tiêu phát hành tài liệu. [SAP Help – Output Management for Outbound Delivery Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/aff0b3f5f46c42a2b2c0fabfc233bab2/9b1fde8be4b6418ebb5eed8e3918ca02.html)

Một delivery note đã in hoặc email đã gửi không tự chứng minh khách đã nhận hàng. Một bản ký nhận được trả về có thể trở thành bằng chứng receipt nếu đạt tiêu chí đối chiếu. Gửi lại PDF chỉ xử lý việc chuyển tài liệu; không phải tạo thêm một lần giao vật lý và không phải lý do tạo delivery mới.

## 6. POD: trạng thái quy trình và chất lượng bằng chứng

### 6.1. Xác định POD có áp dụng không

Đầu tiên kiểm tra POD relevance cho đối tượng đang xét và thiết kế quy trình đã được phê duyệt. Không áp dụng điều kiện “phải có POD confirmed” cho mọi delivery khi chưa biết relevance. Ngược lại, nếu doanh nghiệp cần kiểm chứng khách đã nhận, một item không dùng POD trong SAP vẫn cần bằng chứng nhận hàng theo phạm vi báo cáo.

Tài liệu LE-SHP của SAP ERP mô tả POD cho việc xác nhận giao đến khách bên ngoài, có thông tin thời điểm, quantity thực nhận và lý do sai lệch. Tài liệu cũng nêu khả năng xác nhận tự động sau một time frame được thiết lập. [SAP Help – Proof of Delivery, phạm vi SAP ERP LE-SHP](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/3a1bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

Không lấy tài liệu “proof of delivery” của quy trình inbound từ nhà cung cấp để suy ra cách xử lý outbound đến khách. Trước khi áp dụng nguồn, kiểm tra sản phẩm, quy trình và hướng hàng.

### 6.2. Tách lưu chênh lệch khỏi xác nhận

Trong luồng manual POD của SAP ERP LE-SHP, SAP mô tả các trạng thái:

| Trạng thái trong luồng được dẫn | Ý nghĩa |
|---|---|
| A | Item có liên quan đến POD |
| B | Đã báo chênh lệch |
| C | POD đã được xác nhận |

Quantity POD được tính từ lượng delivery và chênh lệch theo dấu của reason trong cấu hình. Lưu dữ liệu khác với Confirm proof of delivery. Luồng này yêu cầu xác nhận trước billing theo POD quantity; hủy xác nhận chịu giới hạn khi đã có billing hoặc xử lý điều chỉnh sau đó. [SAP Help – Manually Confirming Proof of Delivery, phạm vi SAP ERP LE-SHP](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/ad1cbf53d25ab64ce10000000a174cb4.html)

Không dùng các chữ A/B/C làm bảng mã phổ quát cho mọi API, ứng dụng hoặc đối tượng vận chuyển. Khi đọc dữ liệu thực tế, xem mapping trạng thái của đúng trường và phiên bản.

Để xử lý một thiếu hụt trong thực hành, trước hết xác minh lượng khách nhận và lý do có bằng chứng; sau đó kiểm tra reason phù hợp, dấu tính lượng và quyền xác nhận. Không chọn lý do chỉ vì giúp hệ thống cho qua bước tiếp theo.

### 6.3. Confirmed chưa mô tả hết nguồn xác nhận

Hai dòng cùng mang trạng thái Confirmed có thể có nguồn khác nhau:

| Cơ chế giả định | Điều cần kiểm tra thêm |
|---|---|
| Người được phân quyền xác nhận từ biên bản khách ký | Biên bản có đúng delivery/item, lượng, thời điểm và ngoại lệ không? |
| Giao diện nhận dữ liệu khách/carrier | Nguồn có được chấp nhận, ánh xạ đúng và đã xử lý hết lỗi không? |
| Chạy xác nhận tự động theo thời hạn | Cơ chế này có đáp ứng tiêu chí bằng chứng của báo cáo không? |
| Xác nhận hàng loạt từ worklist | Các dòng được chọn có đúng phạm vi và đủ điều kiện không? |

Bảng là cách phân loại nguồn trong báo cáo kiểm soát; không khẳng định SAP mặc định lưu tất cả nguồn đó trong một trường duy nhất.

Nếu hệ thống dùng xác nhận tự động khi hết thời hạn mà chưa có bằng chứng khách nhận trực tiếp, kết luận được phép có thể là “POD đã xác nhận theo quy trình tự động”. Không đổi thành “đã đối chiếu chữ ký khách” khi chưa có dữ liệu tương ứng. Cần đọc cấu hình, nhật ký xử lý và chính sách chấp nhận của triển khai để biết phạm vi kết luận.

Trong luồng SAP ERP LE-SHP được dẫn, POD không tạo một entry riêng trong document flow. Không đặt tiêu chí bắt buộc “phải có node POD trong sơ đồ” cho luồng này. Kiểm tra trạng thái và dữ liệu POD tại công cụ phù hợp. [SAP Help – Proof of Delivery, phần Process Flow](https://help.sap.com/docs/SAP_ERP/072e1e902dfa4546970c7966a47c42da/3a1bbf53d25ab64ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

### 6.4. POD confirmed và sai lệch đã xử lý là hai mốc

Đây là điểm kiểm soát quan trọng khi có thiếu/thừa. Trong luồng LE-SHP được dẫn, sau xác nhận POD, SAP tạo worklist để xử lý thủ công các điều chỉnh quantity/value cần thiết; xác nhận POD không tự thực hiện các điều chỉnh đó. [SAP Help – Subsequent Processing of Proof of Delivery](https://help.sap.com/docs/SAP_ERP_SPV/072e1e902dfa4546970c7966a47c42da/b01cbf53d25ab64ce10000000a174cb4.html)

Do đó, hồ sơ nên giữ ít nhất hai kết luận:

- POD đã xác nhận theo điều kiện của quy trình.
- Các chênh lệch liên quan đã được giải quyết bằng chứng từ/quyết định cần thiết hay vẫn còn mở.

Một biên bản thiếu hàng có thể đủ để xác nhận lượng thực nhận, nhưng việc mất hàng, yêu cầu bồi thường, hàng trả lại và ảnh hưởng giá trị vẫn cần chủ sở hữu và chứng từ riêng. Không tự đưa hàng thiếu trở lại tồn kho chỉ vì khách không nhận; hàng đó có thể chưa về kho hoặc chưa xác định được vị trí.

Nếu sai lệch được phát hiện sau billing, không sửa báo cáo hoặc xác nhận lại tùy tiện để làm các số bằng nhau. Kiểm tra chuỗi chứng từ hiện tại và quy trình điều chỉnh được phép, rồi giao đúng chủ sở hữu bán hàng/kho/kế toán xử lý.

## 7. Tình huống A: xuất đủ nhưng bằng chứng nhận hàng về muộn

### 7.1. Dữ kiện và giả định

Đây là một ca giả định riêng. Các mã SO-A, DEL-A1, DEL-A2 và những mã hồ sơ khác là nhãn học tập.

| Dữ kiện | Giá trị |
|---|---|
| Khách/ship-to | CUST-A, một địa chỉ nhận đã thống nhất |
| Order | SO-A, item 10 |
| Vật tư | MAT-A |
| Lượng đặt | 60 EA |
| Chia đợt đã phê duyệt | DEL-A1: 35 EA; DEL-A2: 25 EA |
| Đơn giá bán | 180.000 VND/EA |
| Tồn đầu ca | 100 EA tại một plant/storage location |
| Giá vốn dùng để tính trong bài | Cố định 100.000 VND/EA |
| Thuế, giảm giá, phí, ngoại tệ | Không xét |
| Kho | Luồng cơ bản IM/Shipping; không xét EWM, batch, serial, HU |
| POD và billing | Cả hai đợt có POD relevance; ca yêu cầu đối chiếu bằng chứng khách nhận, rồi người có quyền xác nhận POD trước khi lập billing |
| Thanh toán | Chưa phát sinh thanh toán, clearing, credit memo hoặc trả hàng |

Giả định giá vốn cố định và bút toán bán hàng đơn giản chỉ dùng để kiểm tra số học. Khi thực hành thật phải đọc chứng từ và thiết kế hạch toán của hệ thống, không thay chúng bằng phép tính trong bài.

Hai mốc hẹn dưới đây là **thời điểm khách nhận** đã được phê duyệt, không phải giờ xe rời kho. Ca không có dung sai giao trễ.

| Mốc | DEL-A1, 35 EA | DEL-A2, 25 EA |
|---|---|---|
| Hẹn khách nhận | 21/12/2026 10:00 | 22/12/2026 15:00 |
| PGI, chứng từ nhãn | 21/12 08:00, MD-A1 | 22/12 08:00, MD-A2 |
| Khách thực nhận | 21/12 09:50, đủ 35 EA | 22/12 15:20, đủ 25 EA |
| Bằng chứng khả dụng trong hệ thống theo dõi | 21/12 10:05, RCPT-A1 | 23/12 08:20, RCPT-A2 |
| Xác minh bằng chứng hoàn tất | 21/12 10:15 | 23/12 08:30 |
| Người có quyền xác nhận POD | 21/12 10:20 | 23/12 08:40 |
| Billing được tạo | 21/12 10:30, INV-A1 | 23/12 09:00, INV-A2 |
| Hạch toán FI thành công | 21/12 10:35, FI-A1 | 23/12 09:05, FI-A2 |

Tất cả thời điểm theo Asia/Saigon, UTC+7. Không có đảo PGI, hủy delivery hoặc thay đổi lượng trong ca. Các bằng chứng RCPT-A1 và RCPT-A2, khi đến, được giả định có đủ định danh, đơn vị, địa điểm, thời điểm, người nhận và nguồn được phê duyệt; người kiểm tra đối chiếu và không phát hiện chênh lệch.

Mốc báo cáo thứ nhất là **22/12/2026 18:00**. Mốc thứ hai là **23/12/2026 09:10**. Bảng dữ kiện cho người học biết toàn bộ diễn biến, nhưng khi lập báo cáo thứ nhất phải chỉ sử dụng thông tin đã khả dụng và được xác minh trước cutoff đó.

### 7.2. Báo cáo đúng tại 22/12 lúc 18:00

| Nội dung | DEL-A1 | DEL-A2 |
|---|---|---|
| Delivery quantity | 35 EA | 25 EA |
| PGI thuần đã có bằng chứng | 35 EA | 25 EA |
| Chứng từ đảo | Không có | Không có |
| Khách nhận có bằng chứng đã xác minh tại cutoff | 35 EA | Chưa đủ bằng chứng để kết luận |
| POD theo giả định ca | Đã xác nhận | Chưa xác nhận |
| Billing/FI | 6.300.000 VND đã hạch toán | Chưa tạo billing |
| Việc còn mở | Theo dõi thanh toán theo hạn | Thu thập và xác minh bằng chứng; xử lý POD/billing theo điều kiện |

Tại cutoff này:

~~~text
PGI thuần = 35 + 25 = 60 EA
Tồn cuối theo ca = 100 – 60 = 40 EA

Lượng khách nhận đã được xác minh tại cutoff = 35 EA
Lượng đã PGI nhưng chưa có receipt được xác minh = 25 EA

Giá vốn của lượng PGI theo giả định = 60 × 100.000
                                   = 6.000.000 VND

Billing/FI đã hoàn tất = 35 × 180.000
                       = 6.300.000 VND
~~~

Không ghi “khách mới nhận 35 EA, còn 25 EA chưa giao” vì thực tế của 25 EA chưa được xác lập trong hệ thống theo dõi tại cutoff. Cũng không ghi “khách nhận đủ 60 EA” chỉ vì hai PGI đã hoàn tất.

Cách báo cáo phù hợp:

> SO-A đã có PGI thuần 60/60 EA. Tại 22/12/2026 18:00, có bằng chứng khách nhận đã xác minh cho 35 EA thuộc DEL-A1. DEL-A2, 25 EA, đang chờ bằng chứng nhận để kết luận. POD và billing của DEL-A2 chưa hoàn tất theo giả định quy trình. Điều phối chịu trách nhiệm theo dõi hồ sơ nhận.

“25 EA chờ bằng chứng” không đồng nghĩa “order còn mở 25 EA để tạo delivery”. Lượng đó đã nằm trong DEL-A2 và đã PGI. Nếu tự tạo delivery khác để làm báo cáo hết mở, người dùng có thể tạo một lần giao trùng.

### 7.3. Đọc lại khi bằng chứng đến ngày 23/12

Lúc 08:20, RCPT-A2 được tiếp nhận. Người kiểm tra chưa nên đổi trạng thái kiểm chứng chỉ từ việc có file mới. Cần đọc và đối chiếu ít nhất:

1. RCPT-A2 thuộc DEL-A2 và đúng item/vật tư 25 EA.
2. Địa điểm, ship-to và người nhận phù hợp tiêu chí ca.
3. Thời điểm nhận là 22/12 15:20, có múi giờ rõ ràng.
4. Không có ghi chú thiếu, hỏng hoặc từ chối nằm ngoài phần dữ liệu đã đọc.
5. Đây không phải bản trùng hoặc bản đã bị thay thế.

Đến 08:30, các bước này hoàn tất theo dữ kiện ca. Báo cáo có thể chuyển lượng nhận được xác minh lên 60 EA, đồng thời giữ ghi chú bằng chứng của DEL-A2 đến sau cutoff hôm trước.

Đến 08:40, người có quyền xác nhận POD cho DEL-A2. Từ 08:30 đến trước 08:40, kết luận đúng là “đã xác minh receipt, đang chờ xác nhận POD”. Không cần làm hai cột luôn thay đổi cùng một thời điểm.

Đến 09:10:

| Chỉ tiêu | Kết quả |
|---|---|
| PGI thuần | 60 EA |
| Tồn cuối theo ca | 40 EA |
| Receipt đã được xác minh | 60 EA |
| POD hai đợt | Đã xác nhận theo giả định ca |
| Billing INV-A1 | 35 × 180.000 = 6.300.000 VND |
| Billing INV-A2 | 25 × 180.000 = 4.500.000 VND |
| Tổng billing đã hạch toán FI | 10.800.000 VND |
| Thanh toán/clearing | Chưa có |

Hồ sơ logistics có thể đạt tiêu chí nhận hàng của ca, còn hồ sơ khoản phải thu vẫn mở. Không báo “hoàn tất toàn bộ order-to-cash” khi chưa có thanh toán và clearing tương ứng.

### 7.4. Tính đúng hai loại chậm

DEL-A1 đến lúc 09:50 so với hẹn 10:00: sớm 10 phút.

DEL-A2 đến lúc 15:20 so với hẹn 15:00: trễ thực tế 20 phút.

~~~text
Độ trễ giao DEL-A2 = 22/12 15:20 – 22/12 15:00
                   = 20 phút

Độ trễ bằng chứng khả dụng DEL-A2
  = 23/12 08:20 – 22/12 15:20
  = 17 giờ

Độ trễ đến khi xác minh xong
  = 23/12 08:30 – 22/12 15:20
  = 17 giờ 10 phút
~~~

Không nói “DEL-A2 giao trễ 17 giờ”. Con số 17 giờ phản ánh tốc độ bằng chứng đến hệ thống theo dõi; việc giao thực tế trễ 20 phút. Hai chỉ tiêu dẫn đến hành động khác nhau: điều phối vận chuyển xử lý giao trễ, còn chủ nguồn dữ liệu/giao diện xử lý chậm bằng chứng.

Nếu định nghĩa mỗi delivery là một đợt giao và OTIF yêu cầu nhận đủ, đúng hạn, không dung sai, kết quả sau khi có đủ bằng chứng là 1/2 đợt đạt, tức 50%. Đây là định nghĩa KPI của ca; không tự dùng 35/60 rồi gọi là cùng một chỉ số. Tại cutoff đầu, DEL-A2 đang thiếu bằng chứng, nên báo riêng một đợt chưa thể xác minh thay vì giấu sự thiếu dữ liệu trong một tỷ lệ đẹp.

### 7.5. Bảo toàn kết luận lịch sử

Báo cáo thứ nhất vẫn ghi rằng lúc 22/12 18:00 chỉ có 35 EA được xác minh. Bản bổ sung ngày 23/12 có thể nêu:

> Bằng chứng nhận của DEL-A2 đến lúc 08:20 ngày 23/12 và được xác minh lúc 08:30. Bằng chứng xác lập khách đã nhận đủ 25 EA lúc 15:20 ngày 22/12, trễ 20 phút so với hẹn. Không thay đổi thời điểm PGI hoặc ghi đè lịch sử thông tin khả dụng của báo cáo trước.

Cách giữ lịch sử này hỗ trợ kiểm tra chất lượng báo cáo và chất lượng tích hợp. Nó cũng giúp phân biệt việc “người lập báo cáo đã không biết” với việc “sự kiện thực tế chưa xảy ra”.

## 8. Tình huống B độc lập: POD xác nhận thiếu hàng

### 8.1. Dữ kiện

Ca B không cộng với ca A.

| Dữ kiện | Giá trị |
|---|---|
| Delivery | DEL-B, một item MAT-B |
| Lượng delivery và PGI | 40 EA |
| Tồn đầu ca | 80 EA |
| Tồn sau PGI trước điều chỉnh khác | 40 EA |
| Khách thực nhận có bằng chứng đã đối chiếu | 38 EA |
| Thiếu so với lượng PGI | 2 EA |
| Đơn giá tính tiền trong ca | 220.000 VND/EA |
| Thuế, giảm giá, ngoại tệ, thanh toán | Không xét |
| Chứng từ đảo/returns/điều chỉnh tại thời điểm kiểm tra | Chưa có |

Giả định rõ cho ca: item có POD relevance; reason thiếu được cấu hình để trừ lượng chênh lệch; quy trình chặn billing đến khi POD được xác nhận; billing sau đó sử dụng lượng POD 38 EA. Đây là thiết kế giả định cần kiểm chứng trên hệ thống thực tế, không phải quy tắc cho mọi sales process.

### 8.2. Từ bằng chứng đến xác nhận

Người điều phối đã đối chiếu biên bản với đúng delivery, item, đơn vị và địa điểm. Biên bản ghi 38 EA thực nhận, thiếu 2 EA, chưa xác định trách nhiệm cuối cùng. Lượng thiếu và reason được nhập và lưu, nhưng POD chưa được Confirm.

Ở thời điểm đó, có thể kết luận “chênh lệch đã được ghi nhận/kiểm tra”; chưa kết luận “POD confirmed”. Theo giả định ca, chưa tạo billing.

Sau khi người có quyền kiểm tra và xác nhận:

~~~text
Lượng POD = 40 – 2 = 38 EA

Giá trị trước chênh lệch = 40 × 220.000
                         = 8.800.000 VND

Giá trị billing theo giả định ca = 38 × 220.000
                                = 8.360.000 VND

Chênh lệch giá trị bán để theo dõi = 2 × 220.000
                                  = 440.000 VND
~~~

440.000 VND là chênh lệch giá bán theo bài tập. Chưa đủ dữ kiện để gọi đây là giá vốn tổn thất, số tiền carrier phải bồi thường hoặc khoản credit memo đã được hạch toán.

### 8.3. Những điều không được tự điều chỉnh theo receipt

POD 38 EA không tự biến chứng từ PGI 40 EA thành 38 EA. Theo dữ kiện:

- Lịch sử PGI vẫn là 40 EA.
- Tồn sau PGI vẫn là 40 EA trong phạm vi ca.
- Chưa có cơ sở ghi tăng tồn 2 EA.
- Chưa có chứng từ chứng minh đã đảo GI, đã nhận hàng trả hoặc đã điều chỉnh giá trị.
- Xác nhận POD không tự chứng minh carrier đã nhận trách nhiệm hoặc bồi thường.

Nếu hàng thiếu được tìm thấy và thực sự về kho, xử lý theo luồng có chứng từ được phê duyệt. Nếu xác định mất hàng, bộ phận có trách nhiệm xử lý nguyên nhân và tác động giá trị theo quy trình. Bài không chỉ định movement type hay bút toán điều chỉnh vì dữ kiện đó chưa có.

### 8.4. Hồ sơ ngoại lệ sau xác nhận

| Việc | Chủ sở hữu trong ca | Tiêu chí đóng |
|---|---|---|
| Xác lập khách nhận 38 EA | Điều phối giao hàng | Bằng chứng đúng định danh và đã được đối chiếu |
| Ghi chênh lệch/POD | Người có quyền POD | Lượng và reason đúng; xác nhận thành công và đọc lại |
| Billing 38 EA | Billing clerk | Đúng tham chiếu, lượng, giá trị; trạng thái và FI được kiểm tra |
| Tìm nguyên nhân thiếu 2 EA | Logistics và kho | Có kết luận, nguồn chứng minh và hành động đã duyệt |
| Bồi thường nếu có | Chủ hợp đồng vận chuyển | Có quyết định và chứng từ xử lý cần thiết |
| Điều chỉnh quantity/value nếu cần | Kho/kế toán theo phân quyền | Chứng từ hợp lệ, đối chiếu xong và công việc được đóng |

Không đóng cả ngoại lệ chỉ vì POD đã Confirmed hoặc billing 8.360.000 VND đã tạo. Tiêu chí hoàn tất của từng công việc phải độc lập và có bằng chứng tương ứng.

## 9. Các tình huống dễ dẫn đến kết luận hoàn tất sai

### 9.1. Delivery hoàn tất, order vẫn còn nghĩa vụ

Ca C độc lập: order đặt 50 EA; delivery đầu tiên 30 EA đã PGI và khách nhận đủ, không còn ngoại lệ của delivery đó. Phần còn lại 20 EA chưa bị hủy và còn nghĩa vụ thực hiện.

Kết luận đúng: delivery đầu đạt tiêu chí hoàn tất đã chọn; order mới thực hiện 30/50 EA theo receipt và còn 20 EA phải xử lý. Không dùng trạng thái hoàn tất của delivery đầu để đóng toàn bộ order.

Biến thể độc lập C2: order ban đầu 50 EA, khách nhận 30 EA, phần 20 EA còn lại đã được hủy đúng thẩm quyền. Khi kiểm tra xác nhận phần mở đã bằng 0, báo:

> Order đã xử lý hết phần mở: 30 EA thực nhận và 20 EA hủy được duyệt.

Không báo “đã giao đủ 50 EA”. Hoàn tất xử lý nghĩa vụ theo quyết định không giống hoàn tất quantity thực giao.

### 9.2. PGI đã ghi rồi bị đảo

Ca D độc lập: một delivery có PGI 20 EA vào ngày 24/12; toàn bộ 20 EA được đảo bằng chứng từ liên kết ngày 25/12. Chưa có PGI mới.

| Góc nhìn | Kết luận |
|---|---|
| Lịch sử sự kiện | Có một PGI 20 EA và một chứng từ đảo 20 EA |
| GI thuần sau đảo | 0 EA |
| Báo cáo chốt trước đảo | Có thể phản ánh PGI 20 EA theo dữ liệu lúc đó |
| Báo cáo hiện tại sau đảo | Phải thể hiện lượng đảo và GI thuần 0 EA |
| Khách đã nhận hay chưa | Cần bằng chứng riêng, không suy từ phép tính đảo |

Không xóa sự kiện PGI gốc khỏi lịch sử và không cộng cả gốc lẫn đảo thành “đã xuất 40 EA”. Giữ số chứng từ, quan hệ đảo và thời điểm của từng sự kiện. Nếu có các chứng từ tiếp theo, kiểm tra điều kiện xử lý của hệ thống trước khi thực hiện điều chỉnh.

### 9.3. Kho hoặc carrier đã cập nhật, ERP chưa phản ánh

Ca E độc lập: EWM báo đã xử lý GI của một đối tượng outbound, nhưng màn hình ERP chưa có kết quả như mong đợi; hoặc giao diện gửi yêu cầu bị timeout.

Trình tự xử lý nên là:

1. Xác định hệ thống nguồn, hệ thống đích và đúng delivery/item tham chiếu.
2. Ghi mã thông điệp/correlation và thời gian; kiểm tra trạng thái xử lý của thông điệp.
3. Đọc lại trạng thái và chứng từ đích theo phương thức được phép.
4. Kiểm tra xem lần xử lý trước đã tạo material document hoặc sự kiện hợp lệ chưa.
5. Nếu có lỗi thực sự, giao chủ tích hợp xử lý theo cơ chế retry và chống trùng của triển khai.
6. Sau sửa lỗi, đọc lại cả thông điệp lẫn kết quả nghiệp vụ.

Một ACK chỉ có thể chứng minh điều mà loại ACK đó được thiết kế xác nhận: tiếp nhận kỹ thuật, chấp nhận xử lý hoặc hoàn tất nghiệp vụ. Không mặc định tất cả ACK có cùng nghĩa.

Nếu chứng từ đích đã được tạo, “không nhìn thấy phản hồi” không phải lý do post lại hoặc tạo delivery mới. Ngược lại, nếu chỉ có thông điệp đã gửi mà chưa có kết quả đích, chưa được khẳng định ERP PGI hoàn tất.

Với carrier, sự kiện Delivered cũng cần định danh, nguồn, thời điểm, lượng và ngoại lệ phù hợp. Nếu chỉ cập nhật ở cấp chuyến chứa nhiều delivery, phải kiểm tra cách sự kiện đó phân bổ cho từng delivery/item; không lan truyền một mốc nhận hàng sang mọi dòng một cách tự động trong báo cáo thủ công.

### 9.4. Hết thời hạn tự xác nhận POD nhưng thiếu bằng chứng trực tiếp

Ca F độc lập: POD mang trạng thái Confirmed do một job xác nhận theo time frame; chưa có biên bản ký nhận hoặc dữ liệu khách/carrier đã được đối chiếu. Ca báo cáo yêu cầu bằng chứng nhận hàng trực tiếp.

Kết luận gồm hai phần:

- Trạng thái POD: đã xác nhận theo cơ chế tự động đã xác định.
- Tiêu chí bằng chứng nhận hàng của báo cáo: chưa đáp ứng; tiếp tục theo dõi ngoại lệ.

Không tự hủy POD chỉ để đồng bộ màu trạng thái với cột evidence. Cần kiểm tra tác động và quy trình được phép nếu có nhu cầu sửa nghiệp vụ. Vấn đề trước mắt có thể nằm ở tiêu chí báo cáo hoặc thiếu nguồn bằng chứng, không nhất thiết là lỗi posting.

### 9.5. Lượng đúng nhưng định danh hoặc nội dung sai

Một file ghi 25 EA không đủ cho DEL-A2 nếu ship-to khác hoặc người nhận không đáp ứng quy trình đã duyệt. Một biên bản đúng delivery nhưng ghi “nhận có điều kiện do hư hỏng” cũng không nên được xử lý như receipt sạch.

Khi có bằng chứng mâu thuẫn, giữ cả hai phiên bản và xác định bản được chấp nhận bằng quy trình. Ghi lý do loại một bản khỏi phép tính để người khác có thể tái hiện kết quả. Không sửa quantity nguồn cho khớp báo cáo mà không có dấu vết và thẩm quyền.

## 10. Tổ chức theo dõi ngoại lệ và chỉ số

### 10.1. Theo dõi theo hành động cần làm

Một danh sách hiệu quả nên chỉ rõ bước nào đang chờ và ai xử lý. Bảng sau là mẫu vận hành đề xuất cho bài thực hành.

| Nhóm ngoại lệ | Tín hiệu | Chủ sở hữu phù hợp | Kết quả cần nhận |
|---|---|---|---|
| Chờ picking/điều kiện kho | Có delivery nhưng công việc liên quan chưa đủ | Kho | Dữ liệu công việc và xử lý nguyên nhân |
| Chờ PGI | Đủ điều kiện nhưng chưa có GI đích | Shipping/kho theo phân quyền | PGI hợp lệ hoặc lý do chặn |
| PGI lệch giữa hệ thống | Nguồn và đích không đồng nhất | Kho và tích hợp | Ánh xạ, thông điệp và chứng từ đích đối chiếu |
| Đã PGI, chờ receipt evidence | Chưa có bằng chứng đủ điều kiện | Điều phối/carrier theo hợp đồng | Bằng chứng đúng định danh, lượng và thời điểm |
| Có bằng chứng, chờ xác minh | Hồ sơ đến nhưng chưa được kiểm tra | Bộ phận kiểm chứng | Quyết định chấp nhận/từ chối có lý do |
| Chờ xác nhận POD | Đã xác minh nhưng POD chưa hoàn tất | Người có quyền POD | Kết quả xác nhận và đọc lại |
| Chênh lệch chưa xử lý | Thiếu/thừa/hỏng hoặc dữ liệu mâu thuẫn | Logistics/kho/bán hàng/kế toán | Quyết định và chứng từ giải quyết |
| Chờ billing/FI | Đủ điều kiện nhưng chưa lập/hạch toán | Billing/kế toán | Chứng từ phù hợp và kết quả kiểm tra |
| Chờ thu tiền | FI ghi nhận phải thu chưa clearing | AR | Thanh toán hoặc xử lý khoản phải thu |

Chủ sở hữu cụ thể phải theo mô hình phân quyền của doanh nghiệp. Một người điều phối có thể theo dõi tổng thể nhưng không tự thay vai trò kho hoặc kế toán để đóng chứng từ.

Mỗi ngoại lệ cần một mô tả có thể hành động được. “Delivery đỏ, cần kiểm tra” quá chung. “DEL-A2 25 EA đã PGI, tại cutoff chưa có receipt evidence; cần carrier gửi bằng chứng đúng delivery/item trước 08:30 ngày 23/12” rõ hơn.

### 10.2. Tuổi ngoại lệ cần có điểm bắt đầu

Các loại tuổi chờ phải có tên:

~~~text
Tuổi chờ bằng chứng
  = Cutoff – Mốc bắt đầu chờ bằng chứng theo quy tắc đã công bố

Thời gian xử lý xác minh
  = Thời điểm xác minh xong – Thời điểm bằng chứng khả dụng

Thời gian chờ xác nhận POD
  = Thời điểm xác nhận POD – Thời điểm đủ điều kiện xác nhận
~~~

Mốc bắt đầu chờ bằng chứng có thể là PGI, hạn khách nhận hoặc mốc khác do doanh nghiệp quy định. Chọn và công bố một mốc; không dùng lẫn các mốc trong cùng chỉ tiêu. Nếu chưa biết actual receipt, không gọi tuổi tính từ PGI là “độ trễ bằng chứng sau receipt”.

Khi có lịch làm việc hoặc tạm dừng SLA, phải phân biệt giờ lịch với giờ làm việc. Trong ca A, 17 giờ là giờ lịch, không loại đêm hay thời gian nghỉ.

### 10.3. Chỉ số phải có phạm vi, mẫu số và nguồn

| Chỉ số đề xuất | Định nghĩa cần ghi | Điểm dễ hiểu sai |
|---|---|---|
| Tỷ lệ đợt có receipt được xác minh | Số đợt đủ bằng chứng / số đợt thuộc tập theo dõi | Đây là độ phủ bằng chứng, chưa phải tỷ lệ giao đúng hạn |
| Tỷ lệ đợt đúng hạn | Đợt có receipt không muộn hơn hẹn / tập đợt theo quy tắc | Cần xử lý rõ trường hợp chưa có bằng chứng |
| OTIF của ca | Nhận đủ và đúng hạn cho mỗi đợt đã định nghĩa | Không trộn mẫu số order, delivery và item |
| Độ trễ bằng chứng | Evidence available time trừ actual receipt time | Chỉ tính khi cả hai mốc được xác lập |
| Tỷ lệ POD confirmed | Số item/đợt confirmed / số item/đợt POD relevant | Không tự đồng nhất với receipt được kiểm chứng |
| Tỷ lệ chênh lệch còn mở | Số ngoại lệ chưa đạt tiêu chí đóng / tập ngoại lệ | Xác nhận POD không tự đóng mọi chênh lệch |

Một báo cáo tốt thể hiện cả dữ liệu chưa đủ. Ví dụ: “100 đợt đến hạn; 80 đợt có bằng chứng, trong đó 72 đúng hạn; 20 đợt chưa thể xác minh”. Nếu cần một tỷ lệ cuối cùng, quy tắc đối với 20 đợt phải được công bố. Không bỏ chúng khỏi mẫu số một cách kín đáo.

Không cộng số delivery vào số item để ra tổng đối tượng. Không trộn lượng MAT-A với MAT-B nếu đơn vị/ý nghĩa không tương đương. Khi so sánh kỳ, dùng cùng định nghĩa và ghi các thay đổi về nguồn hoặc thời hạn.

## 11. Quy trình kiểm chứng trong môi trường thực hành

### 11.1. Chuẩn bị

Chọn một phạm vi nhỏ và nêu câu hỏi cần trả lời, ví dụ: “Các outbound delivery bán hàng của shipping point X, đã PGI đến cutoff, đã có bằng chứng khách nhận đến đâu?”. Ghi hệ thống, phiên bản, người kiểm tra, cutoff và múi giờ.

Chuẩn bị danh sách mã thật trong môi trường thực hành. Không coi các nhãn SO-A/DEL-A1 trong bài là số SAP. Xác định công cụ đọc trạng thái, công cụ truy chứng từ vật tư, vị trí hồ sơ nhận hàng và công cụ POD được triển khai.

Nếu cần thao tác ghi, dùng môi trường và vai trò được giao; làm theo kịch bản được phê duyệt. Phần kiểm chứng dưới đây ưu tiên đọc và đối chiếu. Không sửa trạng thái chỉ để báo cáo đạt tiêu chí.

### 11.2. Các bước thực hiện

**Bước 1 — Chốt tập đối tượng.** Lưu điều kiện chọn, đếm delivery và item trong phạm vi, ghi nhận loại chứng từ. Kiểm tra các bộ lọc có thể loại mất delivery hoàn tất hoặc bị đảo.

**Bước 2 — Xác nhận quan hệ order–delivery.** Mở các item và kiểm tra order/item tham chiếu, ship-to, vật tư, quantity, đơn vị, parent/subitem nếu có. Ghi nghĩa vụ còn lại và phần hủy theo đúng chứng từ.

**Bước 3 — Đọc các trục trạng thái.** Ghi picking, packing, GI, warehouse, POD và billing theo relevance thực tế. Giữ mã gốc và diễn giải nếu đang xây một báo cáo; không tự gán mọi trạng thái lạ thành Completed hoặc Error.

**Bước 4 — Chứng minh GI.** Đối chiếu material document, lượng, địa điểm và ngày; kiểm tra đảo. Tính GI thuần và giữ lịch sử gốc.

**Bước 5 — Kiểm tra receipt evidence.** Đọc định danh, quantity/UoM, thời điểm, địa điểm, nguồn và ngoại lệ. Ghi rõ bằng chứng chưa đến, đã đến nhưng chưa xác minh, hoặc đã được chấp nhận.

**Bước 6 — Đối chiếu POD.** Kiểm tra relevance, dữ liệu lượng/chênh lệch và reason. Đọc cơ chế xác nhận, người/job/thông điệp liên quan nếu hệ thống lưu và cho phép truy cập. Không lấp thiếu evidence bằng một trạng thái Confirmed.

**Bước 7 — Đối chiếu billing/FI khi thuộc phạm vi.** Kiểm tra quantity và value trên billing, tham chiếu delivery/item, trạng thái hạch toán và chứng từ kế toán. Giữ thanh toán/clearing thành kết luận riêng.

**Bước 8 — Giao ngoại lệ.** Với mỗi sai lệch, ghi quan sát, điều kỳ vọng, nguồn, chủ sở hữu, hạn và tiêu chí đóng. Nếu chỉ khác thời điểm refresh, ghi nhận và đọc lại theo quy tắc thay vì tạo giao dịch.

**Bước 9 — Đọc lại sau hành động.** Khi đã được phép xử lý một ngoại lệ, kiểm tra kết quả ở hệ thống đích và tác động đến lượng/giá trị. Thông báo “đã gửi yêu cầu” chưa phải kết quả hoàn tất.

**Bước 10 — Phát hành kết luận đúng cutoff.** Nêu rõ cái đã được chứng minh, cái chưa biết và việc còn mở. Giữ phiên bản cũ khi có dữ liệu bổ sung.

SAP có các trạng thái billing như chưa posted và các tình huống gây lỗi chuyển kế toán. Vì vậy, trong bước 7 cần đọc trạng thái và chứng từ, không chỉ tìm số invoice. [SAP Help – Manage Billing Documents](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/d2185b549a8c8e4ce10000000a4450e5.html?locale=en-US&q=Schedule+Sales+Document+Output)

### 11.3. Ma trận bằng chứng chấp nhận

Đây là tiêu chí của bài thực hành; doanh nghiệp có thể cụ thể hóa thêm theo sản phẩm và hợp đồng.

| Kết luận muốn ghi | Bằng chứng tối thiểu để bảo vệ kết luận |
|---|---|
| Đã tạo delivery | Delivery/item tồn tại, tham chiếu và lượng đúng |
| Picking đã hoàn tất trong phạm vi | Item relevant đạt điều kiện và dữ liệu kho được đối chiếu |
| PGI đã ghi nhận | Material document liên quan, lượng/địa điểm/ngày đúng |
| PGI thuần hiện tại là X | Có cả gốc và đảo liên quan, công thức và phạm vi rõ |
| Khách nhận đủ | Receipt evidence đúng đối tượng, lượng/UoM và ngoại lệ đã được kiểm tra |
| Khách nhận đúng hạn | Receipt time đáng tin cậy so với promise đã phê duyệt, cùng múi giờ |
| POD đã xác nhận | Trạng thái/dữ liệu POD được đọc lại, cơ chế xác nhận đã xác định |
| Chênh lệch đã giải quyết | Có quyết định và chứng từ cần thiết; các công việc liên quan đạt tiêu chí đóng |
| Đã hạch toán doanh số/phải thu theo ca | Billing và FI phù hợp đã được đối chiếu, không chỉ PDF |
| Đã thanh toán | Chứng từ thanh toán và clearing phù hợp |

Một tiêu chí có thể “đạt”, “chưa đạt”, “không áp dụng” hoặc “chưa đủ dữ liệu”. Khi dùng “không áp dụng”, ghi căn cứ relevance hoặc phạm vi. Không dùng nhãn này để che dữ liệu thiếu.

## 12. Bài tập tự thực hiện

Các bài dưới đây độc lập với nhau và độc lập với ca A/B. Chỉ dùng dữ kiện của từng bài, không cộng dồn lượng hoặc số tiền giữa các bài. Hãy viết câu trả lời trước khi đọc phần tự đối chiếu.

### Bài 1 — Kết luận tối đa từ thông tin hiện có

Bốn delivery dưới đây là bốn trường hợp riêng:

| Delivery | Thông tin tại cutoff |
|---|---|
| DEL-G1 | 12 EA, picking đủ; Ready for GI; chưa tìm thấy material document PGI |
| DEL-G2 | 8 EA, material document PGI đúng; không có đảo; chưa có receipt evidence |
| DEL-G3 | 6 EA, POD Confirmed do job hết thời hạn; chưa có bằng chứng nhận trực tiếp |
| DEL-G4 | 9 EA, receipt đúng định danh và đã được xác minh; POD relevant nhưng chưa Confirm |

Yêu cầu:

1. Với mỗi delivery, viết một câu kết luận trong phạm vi thông tin đã có.
2. Nêu một bằng chứng hoặc hành động còn thiếu cho kết luận tiếp theo.
3. Với DEL-G3, báo cáo yêu cầu receipt evidence trực tiếp. Có được đóng cột này chỉ vì POD Confirmed không?

### Bài 2 — Delivery hoàn tất và phần còn lại của order

Order SO-H có 72 EA. Delivery DEL-H1 chứa 45 EA, đã PGI và khách nhận đủ có bằng chứng. Chưa có delivery khác; 27 EA còn lại vẫn là nghĩa vụ giao, không có thay đổi hay hủy.

Yêu cầu:

1. Báo cáo lượng nhận của khách và phần nghĩa vụ còn lại.
2. DEL-H1 hoàn tất có làm SO-H được coi đã giao đủ không?
3. Ở một biến thể riêng, sau đó 27 EA được hủy đúng thẩm quyền và phần mở của order được xác nhận bằng 0. Viết lại câu kết luận mà không làm sai lượng thực nhận.

### Bài 3 — Độ trễ giao và độ trễ bằng chứng

DEL-J hẹn khách nhận ngày 26/12/2026 lúc 11:00. Khách thực nhận đủ lúc 10:55 cùng ngày. Bằng chứng chỉ khả dụng trong hệ thống theo dõi lúc 07:10 ngày 27/12, được xác minh xong lúc 07:25.

Tất cả theo Asia/Saigon, UTC+7; không xét dung sai và giờ làm việc. Cutoff báo cáo đầu tiên là 26/12 lúc 18:00; trước cutoff không có nguồn receipt nào khác.

Yêu cầu:

1. Theo sự kiện đã được xác lập về sau, giao sớm hay trễ bao nhiêu?
2. Độ trễ bằng chứng khả dụng là bao lâu?
3. Độ trễ đến khi xác minh xong là bao lâu?
4. Báo cáo “đã biết tại cutoff” lúc 18:00 được kết luận gì?
5. Khi cập nhật hôm sau, cần giữ lại những thời điểm nào?

### Bài 4 — POD thiếu và giới hạn của phép tính

DEL-K có delivery quantity và PGI 56 EA. Tồn đầu ca 90 EA. Bằng chứng đã xác minh cho thấy khách nhận 53 EA. Chưa có đảo, trả hàng hoặc điều chỉnh khác.

Đơn giá 150.000 VND/EA; không thuế, giảm giá hoặc ngoại tệ. Giả định item POD relevant, reason thiếu trừ chênh lệch, billing dùng lượng POD sau xác nhận. Hiện người dùng mới lưu chênh lệch, chưa Confirm.

Yêu cầu:

1. Tính lượng thiếu và lượng POD dự kiến theo giả định.
2. Có được coi POD đã xác nhận và tạo billing ngay theo dữ kiện này không?
3. Sau khi người có quyền xác nhận và đáp ứng các điều kiện billing của ca, tính giá trị billing và chênh lệch giá bán.
4. Tồn kho hiện tại trong ca là bao nhiêu?
5. Nêu hai việc còn cần xử lý sau POD nếu thiếu hàng chưa được giải quyết.

### Bài 5 — PGI, đảo và trả hàng

Ca L có tồn đầu 70 EA và các giao dịch đã đối chiếu:

1. PGI 18 EA.
2. Đảo đầy đủ PGI đó: 18 EA.
3. PGI mới 15 EA.
4. Một luồng trả hàng độc lập đã ghi nhận tăng tồn 2 EA; không phải đảo của PGI mới.

Không có biến động khác, cùng vật tư và cùng phạm vi kho.

Yêu cầu:

1. Tổng lượng PGI gốc của các sự kiện là bao nhiêu?
2. Tổng lượng đảo PGI là bao nhiêu?
3. PGI thuần là bao nhiêu?
4. Tồn cuối là bao nhiêu?
5. Vì sao không ghi PGI thuần bằng 13 EA?
6. Báo cáo trước bước 2 và báo cáo sau bước 4 có bắt buộc phải cho cùng một GI thuần không?

### Bài 6 — Timeout và thông báo tích hợp

Một yêu cầu PGI bị timeout tại màn hình nguồn. Người dùng muốn bấm lại ngay và tạo delivery thay thế vì “không có thông báo thành công”. Log tích hợp chỉ cho thấy một ACK tiếp nhận; ý nghĩa ACK chưa được xác minh.

Yêu cầu:

1. Nêu thứ tự kiểm tra trước khi retry.
2. Nếu đã có material document đích đúng quantity, bước tiếp theo nên tập trung vào đâu?
3. Nếu chưa có kết quả đích và thông điệp đang lỗi, giao ai xử lý và bằng chứng nào cần đọc lại?
4. Có cơ sở tạo delivery mới chỉ từ các thông tin trên không?

## 13. Hướng dẫn tự đối chiếu

### Đáp án bài 1

| Delivery | Kết luận phù hợp | Việc cần làm tiếp |
|---|---|---|
| DEL-G1 | Picking đủ và sẵn sàng cho GI; chưa đủ bằng chứng PGI | Kiểm tra GI đích và material document trước khi kết luận hoặc thao tác |
| DEL-G2 | PGI thuần 8 EA đã được chứng minh; receipt chưa xác minh | Thu thập/đối chiếu bằng chứng khách nhận |
| DEL-G3 | POD đã xác nhận theo job thời hạn; chưa đáp ứng yêu cầu bằng chứng nhận trực tiếp | Kiểm tra cơ chế job và bổ sung receipt evidence theo tiêu chí báo cáo |
| DEL-G4 | Receipt 9 EA đã được xác minh; POD chưa xác nhận | Người có quyền kiểm tra và hoàn tất POD theo quy trình |

DEL-G3 không được đóng cột receipt evidence trực tiếp chỉ từ trạng thái Confirmed. Cũng chưa đủ dữ kiện để suy ra PGI, billing, thanh toán hoặc tác động giá trị của DEL-G3 từ một thông tin POD.

### Đáp án bài 2

SO-H có 45 EA thực nhận đã được chứng minh và 27 EA còn nghĩa vụ giao. DEL-H1 hoàn tất không đủ để kết luận order đã giao đủ 72 EA.

Ở biến thể hủy, kết luận có thể là:

> SO-H đã xử lý hết phần mở: khách nhận 45 EA, phần 27 EA được hủy đúng thẩm quyền. Lượng thực nhận vẫn là 45 EA.

Không báo “đã giao 72 EA” hoặc “còn phải giao 0 nên receipt đạt 100% lượng đặt ban đầu”. Nếu cần tỷ lệ hoàn tất nghĩa vụ sau thay đổi, đặt tên và giải thích riêng.

### Đáp án bài 3

~~~text
Thời điểm nhận – Hẹn = 26/12 10:55 – 26/12 11:00
                    = –5 phút
→ Sớm 5 phút

Bằng chứng khả dụng – Thời điểm nhận
  = 27/12 07:10 – 26/12 10:55
  = 20 giờ 15 phút

Xác minh xong – Thời điểm nhận
  = 27/12 07:25 – 26/12 10:55
  = 20 giờ 30 phút
~~~

Tại cutoff đầu, chưa đủ bằng chứng receipt để kết luận khách đã nhận, nhận đủ hay đúng hạn. Không dùng hiểu biết của ngày hôm sau để giả định người lập báo cáo đã biết tại 18:00.

Bản cập nhật giữ hẹn 26/12 11:00, receipt thực tế 26/12 10:55, evidence available 27/12 07:10, verified 27/12 07:25 và cutoff 26/12 18:00. Đồng thời lưu thời điểm phát hành bản cập nhật. Không thay receipt time bằng ngày 27/12.

### Đáp án bài 4

~~~text
Lượng thiếu = 56 – 53 = 3 EA
Lượng POD dự kiến = 56 – 3 = 53 EA

Giá trị trước chênh lệch = 56 × 150.000
                         = 8.400.000 VND

Billing theo giả định sau xác nhận = 53 × 150.000
                                   = 7.950.000 VND

Chênh lệch giá bán = 3 × 150.000
                   = 450.000 VND

Tồn hiện tại = 90 – 56 = 34 EA
~~~

Đang lưu chênh lệch chưa đồng nghĩa Confirmed. Theo giả định của bài, chưa tạo billing khi POD chưa xác nhận và các điều kiện chưa đạt.

Sau xác nhận, vẫn cần xử lý nguyên nhân thiếu/trách nhiệm liên quan và đánh giá các điều chỉnh quantity/value cần thiết theo quy trình. Không tự tăng tồn từ 34 lên 37 EA, không tự đảo 3 EA và không gọi 450.000 VND là giá vốn tổn thất khi chưa có dữ kiện.

### Đáp án bài 5

~~~text
Tổng PGI gốc = 18 + 15 = 33 EA
Tổng đảo PGI = 18 EA
PGI thuần = 33 – 18 = 15 EA

Tồn cuối = 70 – 18 + 18 – 15 + 2
          = 57 EA
~~~

2 EA trả hàng là tăng tồn từ luồng returns độc lập, không phải đảo PGI. Vì vậy, PGI thuần của ca là 15 EA. Nếu muốn theo dõi lượng hàng ròng sau trả hàng, cần lập một chỉ tiêu khác với quy tắc rõ ràng; không đổi tên nó thành GI thuần.

Báo cáo trước bước 2 có thể phản ánh GI thuần 18 EA tại cutoff của nó. Báo cáo sau bước 4 phản ánh GI thuần 15 EA và returns 2 EA. Hai báo cáo có thời điểm khác nhau, không cần cùng kết quả; cả hai phải bảo toàn lịch sử chứng từ và phạm vi.

### Đáp án bài 6

Trước retry: xác định đúng delivery/item và hệ thống đích; ghi mã thông điệp/correlation; đọc ý nghĩa ACK; kiểm tra trạng thái thông điệp; tra kết quả nghiệp vụ và material document đích; kiểm tra khả năng đã xử lý thành công nhưng phản hồi chưa về.

Nếu đã có chứng từ đích đúng, tập trung vào phản hồi, đồng bộ hoặc hiển thị, tránh tạo thêm PGI. Nếu thông điệp lỗi và chưa có kết quả đích, giao nhóm tích hợp phối hợp chủ nghiệp vụ xử lý theo cơ chế retry của triển khai. Sau xử lý phải đọc lại thông điệp và chứng từ/trạng thái đích.

Timeout và ACK tiếp nhận chưa tạo cơ sở cho delivery thay thế. Phải xác định tình trạng của yêu cầu trước, quan hệ chứng từ và nhu cầu giao thực tế.

## 14. Mẫu hồ sơ và báo cáo hoàn tất

### 14.1. Phiếu đối chiếu một delivery item

Có thể dùng mẫu dưới đây trong công cụ hồ sơ được doanh nghiệp chấp thuận. Các tên trường mô tả nội dung kiểm tra, không yêu cầu tự tạo chúng trong SAP.

~~~text
HỆ THỐNG / MÔI TRƯỜNG:
PHIÊN BẢN / CÔNG CỤ:
NGƯỜI KIỂM TRA:
CUTOFF VÀ MÚI GIỜ:
THỜI ĐIỂM TRÍCH XUẤT:

ORDER / ITEM:
DELIVERY / ITEM:
SHIP-TO / ĐỊA ĐIỂM:
VẬT TƯ / BATCH-SERIAL-HU NẾU ÁP DỤNG:
QUANTITY / ĐƠN VỊ / QUY ĐỔI NẾU CÓ:
PHẠM VI RELEVANCE:

PICKING / PACKING / WAREHOUSE:
GI STATUS:
CHỨNG TỪ PGI GỐC:
CHỨNG TỪ ĐẢO / ĐIỀU CHỈNH:
PGI THUẦN VÀ CÁCH TÍNH:

RECEIPT EVIDENCE / NGUỒN / PHIÊN BẢN:
LƯỢNG KHÁCH NHẬN ĐƯỢC XÁC MINH:
THỜI ĐIỂM NHẬN THỰC TẾ:
THỜI ĐIỂM BẰNG CHỨNG KHẢ DỤNG:
THỜI ĐIỂM XÁC MINH:
ĐỊA ĐIỂM / NGƯỜI NHẬN / NGOẠI LỆ:

POD RELEVANCE / STATUS:
LƯỢNG / CHÊNH LỆCH / REASON:
CƠ CHẾ XÁC NHẬN / THAM CHIẾU LOG NẾU CÓ:
BILLING / QUANTITY / VALUE:
FI / THANH TOÁN / CLEARING NẾU THUỘC PHẠM VI:

KẾT LUẬN ĐƯỢC CHỨNG MINH:
ĐIỀU CHƯA ĐỦ DỮ LIỆU:
NGOẠI LỆ / CHỦ SỞ HỮU / HẠN XỬ LÝ:
TIÊU CHÍ ĐÓNG / BẰNG CHỨNG ĐÓNG:
THAM CHIẾU BẢN BỔ SUNG HOẶC THAY THẾ:
~~~

### 14.2. Cách viết kết luận ngắn có thể kiểm tra lại

Một kết luận nên nêu đối tượng, cutoff, quantity, lớp hoàn tất và việc còn mở. Ví dụ cho ca A:

> Tại 23/12/2026 09:10 UTC+7, SO-A có PGI thuần 60 EA, đã đối chiếu bằng chứng khách nhận đủ 60 EA và POD hai delivery đã xác nhận theo giả định ca. DEL-A2 thực nhận trễ 20 phút; bằng chứng khả dụng sau receipt 17 giờ. Billing 10.800.000 VND đã hạch toán theo dữ kiện ca; chưa có thanh toán/clearing.

Ví dụ cho ca B:

> DEL-B có PGI 40 EA, receipt được xác minh 38 EA và POD đã xác nhận thiếu 2 EA. Billing theo giả định dùng 38 EA, giá trị 8.360.000 VND. Chưa có điều chỉnh lượng/giá trị; tồn trong ca còn 40 EA. Ngoại lệ thiếu 2 EA tiếp tục mở với chủ sở hữu logistics và kế toán theo phạm vi xử lý.

Hai câu báo cáo giúp người đọc biết chính xác “hoàn tất” ở lớp nào. Khi dữ liệu chưa đủ, ghi rõ phần chưa xác minh và hành động cần làm; khi dữ liệu được bổ sung, giữ quan hệ với báo cáo trước và thời điểm bằng chứng trở nên khả dụng.
