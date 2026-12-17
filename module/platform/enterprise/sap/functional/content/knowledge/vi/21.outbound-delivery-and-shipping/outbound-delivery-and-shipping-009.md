# Phân định phạm vi xử lý delivery với hệ thống kho hoặc vận tải tích hợp

## 1. Mục tiêu của việc phân định phạm vi

Một outbound delivery có thể xuất hiện đồng thời trong Delivery Management, hệ thống kho và hệ thống vận tải. Các đối tượng đó cùng phục vụ một lần giao hàng nhưng không thực hiện cùng nhiệm vụ. Nếu không xác định ai chịu trách nhiệm ở từng giai đoạn, hai nhóm có thể cùng sửa số lượng, cùng xác nhận một sự kiện hoặc cùng chờ hệ thống khác xử lý.

Trong chương **Giao hàng và vận chuyển** của SAP Functional, bài này hướng dẫn xác định ranh giới nghiệp vụ giữa delivery, thực thi kho và vận tải tích hợp. Trọng tâm là kiểm chứng dữ liệu, chứng từ, trạng thái và thông điệp qua các phân hệ để xác định sai lệch và giao việc đúng nơi.

Sau bài học, người học có thể:

- Phân biệt outbound delivery, outbound delivery order, warehouse task, freight unit và freight order.
- Nhận diện mô hình non-WM, WM/EWM, WMS bên thứ ba và TM đang áp dụng.
- Chọn điểm khởi tạo thay đổi theo dữ liệu và giai đoạn thực thi.
- Phân biệt kế hoạch vận tải, xác nhận kho, goods issue và chứng từ kế toán.
- Xử lý tình huống giao thiếu, thay đổi HU, delivery split, lỗi đồng bộ và yêu cầu hủy.
- Thiết kế ma trận trách nhiệm, điểm bàn giao và bằng chứng nghiệm thu tích hợp.

Bài dùng tình huống đào tạo độc lập, không mô tả cấu hình sẵn có của một doanh nghiệp. Tên hệ thống, chứng từ, trạng thái nghiệp vụ trong ví dụ và thời gian xử lý đều được nêu làm dữ kiện. Khi áp dụng, cần chọn đúng sản phẩm, release và kiểu tích hợp thực tế; không dùng một chuỗi transaction cho mọi kiến trúc.

## 2. Ba miền nghiệp vụ cùng nhìn một lô hàng

| Miền | Câu hỏi chính | Ví dụ quyết định thuộc miền |
| --- | --- | --- |
| Delivery Management, LE-SHP/SD | Cần giao hàng gì, cho ai, từ đâu và theo chứng từ nào? | Lượng giao được phép, tham chiếu đơn hàng, điều kiện giao, chứng từ giao |
| Warehouse Management | Hàng đang ở đâu và phải thực hiện công việc nào trong kho? | Bin lấy hàng, batch/serial thực tế, WT, packing, staging và xác nhận kho |
| Transportation Management | Hàng được vận chuyển bằng phương án nào giữa các địa điểm? | Freight unit, phương tiện, carrier, tuyến chặng, lịch xe và kế hoạch tải |

SAP Learning phân biệt kho là các hoạt động trong một địa điểm, còn vận tải là di chuyển giữa các địa điểm. Hai miền gặp nhau ở hoạt động xuất/nhập kho và loading/unloading. [SAP Learning — Integrating Transportation and Warehouse Management](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-warehouse-management/integrating-transportation-and-warehouse-management_aa801def-6b0d-43cb-930a-5e0bf5625504)

Ranh giới này là cơ sở phân tích, không có nghĩa các ứng dụng chỉ được hiển thị dữ liệu của một miền. Một ứng dụng vận tải tích hợp có thể khởi tạo hành động dẫn tới goods movement qua chức năng được hỗ trợ. Điều cần phân biệt là **điểm người dùng thao tác**, **đối tượng được cập nhật** và **hệ thống thực sự ghi nhận nghiệp vụ**.

### 2.1. Ví dụ về câu hỏi đúng phạm vi

Nếu nhân viên nói “delivery bị kẹt”, cần chuyển thành câu hỏi có thể kiểm chứng:

- Chưa tạo delivery hay đã tạo nhưng chưa phân phối sang kho?
- Kho chưa nhận yêu cầu hay đã nhận nhưng chưa được phép tạo WT?
- WT còn mở hay đã xác nhận thiếu?
- Hàng đã chuẩn bị nhưng chưa gán vào chuyến?
- TM có kế hoạch nhưng kết quả chưa gửi sang kho?
- GI đã hoàn tất ở nguồn nhưng chưa cập nhật sang hệ thống ghi sổ?
- Xe đã rời kho nhưng chưa có sự kiện vận tải ở hệ thống đích?

Những tình huống này cần người phụ trách và cách xử lý khác nhau. Tên delivery chung không đủ để định tuyến lỗi.

### 2.2. Hai loại trách nhiệm cần ghi riêng

**Trách nhiệm nghiệp vụ** quyết định điều được phép xảy ra: có giao thiếu không, có đổi ngày giao không, có thay carrier không.

**Trách nhiệm xử lý hệ thống** xác định nơi ghi hành động: chỉnh lượng qua luồng nào, xác nhận WT ở đâu, phát GI từ đâu, theo dõi thông điệp bằng công cụ nào.

Một người shipping có thể quyết định giao một phần cùng bộ phận kinh doanh nhưng không được dùng quyền sửa delivery để bỏ qua chênh lệch kho. Ngược lại, nhóm kho xác nhận chỉ có 90 EA thực tế không tự quyết định xóa 10 EA khỏi nghĩa vụ giao của đơn hàng.

## 3. Nhận diện đối tượng trước khi nối trạng thái

### 3.1. Bảng đối tượng thường gặp

| Đối tượng | Vai trò trong phạm vi bài | Không nên hiểu thành |
| --- | --- | --- |
| Sales order | Nguồn cam kết và nhu cầu bán theo ca | Chứng từ xác nhận hàng đã rời kho |
| LE outbound delivery | Cơ sở xử lý giao hàng trong Delivery Management | Bản sao một-một của mọi công việc kho |
| EWM outbound delivery order, ODO | Đối tượng điều phối và theo dõi thực thi outbound trong EWM | Freight order vận tải |
| Warehouse task, WT | Công việc kho cụ thể và kết quả xác nhận | Cam kết với carrier |
| Warehouse order | Nhóm công việc kho theo thiết kế | Đơn hàng bán |
| Handling Unit, HU | Hàng và bao bì trong đơn vị nhận diện cụ thể | Số lượng hàng hoặc số chuyến |
| Freight unit, FU | Đơn vị nhu cầu phục vụ lập kế hoạch vận tải | Chứng từ xuất tồn |
| Freight order, FO | Đối tượng lập kế hoạch/thực thi vận tải trong phạm vi tương ứng | Material document hoặc hóa đơn |
| EWM transportation unit, TU | Đối tượng vận hành phương tiện/đơn vị vận tải trong kiểu tích hợp dùng TU | Một đối tượng bắt buộc trong mọi tích hợp TM–EWM |
| Material document | Bằng chứng goods movement trên hệ thống ghi nhận | Bằng chứng thanh toán cước |
| Freight settlement document | Đối tượng phục vụ quyết toán chi phí vận tải theo luồng TM | Hóa đơn bán hàng cho khách |

SAP mô tả ODO chứa dữ liệu để khởi tạo và theo dõi quá trình outbound, gồm các hành động như picking, loading, điều chỉnh lượng và goods issue trong phạm vi chức năng tương ứng. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002)

### 3.2. Quan hệ có thể nhóm hoặc tách

Không giả định:

~~~text
1 sales order = 1 delivery = 1 ODO = 1 HU = 1 FU = 1 FO = 1 GI document
~~~

Một đơn hàng có thể giao nhiều lần. Một delivery có thể cần nhiều HU hoặc FU. Một FO có thể gom nhu cầu từ nhiều delivery. Một delivery có thể bị split khi kế hoạch hoặc thực thi thay đổi. Quan hệ thực tế phải được lấy từ tham chiếu chứng từ và cấu trúc item.

Ví dụ, hai delivery đi cùng một xe vẫn giữ được nguồn đơn hàng và lượng riêng. Một pallet chứa hàng của nhiều delivery, nếu quy trình hỗ trợ và điều kiện được đáp ứng, cần giữ quan hệ HU–delivery ở cấp chi tiết. Không đánh mất tham chiếu chỉ vì cùng mã pallet ngoài cùng.

### 3.3. Không so trực tiếp số chứng từ khác hệ thống

Mã D-A ở LE có thể được tham chiếu bởi một ODO mang mã khác tại EWM. Một FO cũng không cần có cùng số với TU. Đối chiếu bằng external reference, logical system, delivery/item và document flow theo thiết kế.

Một mã vật tư đúng chưa đủ để nối hai dòng. Cần biết nó thuộc delivery nào, item nào, đơn vị nào và thời điểm nào. Trong trường hợp split, còn cần quan hệ chứng từ trước–sau hoặc cha–con.

## 4. Phân loại kiến trúc trước khi giao thao tác

### 4.1. Các mô hình cần phân biệt

| Mô hình | Đặc điểm cần xác định | Trọng tâm kiểm tra |
| --- | --- | --- |
| Delivery không liên quan quản lý kho | Hoạt động lấy hàng được ghi theo ứng dụng shipping phù hợp | Lượng thực tế, trạng thái delivery và GI |
| Classic WM hoặc Stock Room Management theo phạm vi | Có chứng từ kho và cách xác nhận riêng | Chứng từ kho, xác nhận và cập nhật delivery |
| Embedded EWM | Kho thuộc cùng môi trường S/4HANA nhưng có đối tượng nghiệp vụ EWM | ODO, WT, HU, trạng thái và cập nhật liên quan |
| Decentralized EWM | Có ranh giới hệ thống và kết nối tích hợp | Phân phối delivery, tham chiếu, thông điệp và kết quả hai phía |
| WMS bên thứ ba | Hành vi phụ thuộc giao diện và hợp đồng tích hợp được triển khai | Acknowledgment, cập nhật trung gian, xác nhận cuối và chống trùng |
| TM tích hợp | Có lập kế hoạch/thực thi vận tải gắn với nhu cầu giao | FU/FO, lịch, tải, sự kiện và thay đổi kế hoạch |
| Kho và TM cùng tích hợp | Có cả ranh giới kho và vận tải | Điểm bàn giao, chủ thay đổi và sự nhất quán nhiều đối tượng |

“Embedded” không đồng nghĩa mọi bảng hoặc trạng thái tự động giống nhau ở cùng một thời điểm. “Có WMS” cũng không nói lên hệ thống đó là EWM hay cách nó xác nhận GI.

Trong bài, non-WM không có nghĩa không có công việc kho vật lý. Nó chỉ mô tả phạm vi hệ thống không dùng luồng warehouse management tương ứng để quản lý công việc đó.

### 4.2. Hai kiểu TM–EWM không được trộn

SAP phân biệt các kiểu tích hợp TM–EWM, trong đó có tích hợp dựa trên FO và tích hợp dựa trên delivery cùng EWM TU. Với kiểu dùng TU, kế hoạch từ TM và xác nhận thực thi từ EWM được trao đổi theo cơ chế của kiểu tích hợp đó. [SAP Help — Integration with Extended Warehouse Management](https://help.sap.com/docs/PRODUCT_ID/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bd1fbe54f20dc40ae10000000a441470.html)

| Tiêu chí | Tích hợp dựa trên EWM TU | Advanced Shipping and Receiving, ASR |
| --- | --- | --- |
| Đối tượng điều phối được nhấn mạnh | FO phía TM và TU phía EWM | FO dùng trong mô hình tích hợp |
| Cách hiểu TU | Đối tượng của luồng tích hợp được chọn | Không tìm TU như điều kiện chung của ASR |
| Bằng chứng cần nối | Delivery, FU/FO, TU và thông điệp theo luồng | Delivery/ODO, FU/FO và trạng thái ASR theo luồng |
| Cách vận dụng bài | Ca chính dùng mô hình TU | Ca ASR được nêu riêng, không chép bước TU sang |

SAP nêu ASR dựa trên freight order và không dùng EWM TU hoặc EWM vehicle. ASR hỗ trợ các kịch bản mixed hoặc nhiều warehouse trong một FO theo phạm vi sản phẩm. [SAP Help — Advanced Shipping and Receiving](https://help.sap.com/docs/PRODUCT_ID/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/65c4edc97c5c45048192fb079cfd87f0.html?locale=en-US)

Đừng giải thích “không thấy TU” là lỗi nếu kịch bản thực tế là ASR. Cũng đừng khẳng định một FO của ASR tự chứng minh tất cả WT hoặc mọi GI đã hoàn tất.

### 4.3. Hồ sơ kiến trúc một trang

Trước khi viết hướng dẫn thao tác, hoàn thành các dòng:

~~~text
Nguồn nhu cầu: sales order / STO / nguồn khác được nêu
Hệ thống giữ LE delivery:
Mô hình kho cho từng storage location:
Hệ thống thực thi kho:
Mô hình TM và cách nhận nhu cầu:
Kiểu TM–EWM: TU-based / ASR / khác, ghi rõ
Luồng khởi tạo và xác nhận GI:
Điểm khởi tạo reversal:
Cơ chế tích hợp và công cụ monitor:
Điều kiện được phép sửa sau phân phối:
Chủ dữ liệu và người phụ trách xử lý ngoại lệ:
~~~

Không để một câu “SAP tích hợp tự động” thay cho các thông tin này. Tự động hóa vẫn cần điểm kích hoạt, điều kiện và bằng chứng hoàn tất.

## 5. Phân quyền theo dữ liệu và giai đoạn

### 5.1. Ma trận trách nhiệm không thay thế chức năng hệ thống

Bảng sau là mô hình phân công để thiết kế quy trình. Nó không khẳng định mọi cột là một nút hay trường chuẩn SAP. Dự án phải ánh xạ vào vai trò, ứng dụng và cơ chế được hỗ trợ.

| Quyết định hoặc dữ liệu | Chủ quyết định nghiệp vụ | Nơi ghi nhận ưu tiên theo ca tích hợp | Bên cần nhận kết quả |
| --- | --- | --- | --- |
| Khách nhận, địa chỉ và nghĩa vụ giao | Kinh doanh/SD/shipping | Chứng từ nguồn hoặc delivery theo điều kiện cho phép | Kho, TM và các kiểm tra liên quan |
| Giao đủ hay giao thiếu | Shipping phối hợp chủ đơn hàng | Luồng điều chỉnh lượng được hỗ trợ | Kho, LE, TM và phần nhu cầu còn lại |
| Bin và công việc lấy hàng | Điều hành kho | WMS/EWM hoặc WM của nguồn đó | Delivery và theo dõi thực thi |
| Lượng pick thực tế | Nhân viên/điều hành kho | Xác nhận công việc kho hoặc ứng dụng non-WM phù hợp | Các đối tượng cần lượng cuối |
| Batch/serial thực xuất | Kho và kiểm soát dữ liệu liên quan | Đối tượng thực thi được thiết kế | Delivery, truy xuất và TM khi cần |
| Nội dung HU và trọng lượng thực | Kho/đóng gói | Packing/work center theo mô hình | LE, vận tải, nhãn và chứng từ giao |
| Carrier, tuyến, phương tiện, lịch xe | Điều phối vận tải | TM hoặc hệ thống vận tải đã chỉ định | Kho, shipping và đối tác liên quan |
| Door/loading point | Điều hành bãi/kho phối hợp vận tải | Đối tượng vận hành phù hợp | Thực thi kho và chuyến |
| PGI | Vai trò chịu trách nhiệm được phân công | Điểm khởi tạo GI của kịch bản | MM-IM/FI và các hệ thống đích |
| Hủy GI hoặc hủy chuyến | Chủ nghiệp vụ cùng nhóm liên quan | Luồng đảo/hủy theo trạng thái | Mọi chứng từ chịu ảnh hưởng |
| Cước phải trả carrier | TM và mua dịch vụ/FI | Luồng freight settlement và chứng từ sau | MM/FI, không chỉ delivery |

Nơi nhập dữ liệu có thể thay đổi theo giai đoạn. Trước phân phối, shipping có thể còn sửa một dữ liệu tại LE. Sau khi kho đã thực thi, một thay đổi lượng có thể phải bắt đầu từ kết quả kho hoặc qua change management. Vì vậy, không gắn quyền sửa vĩnh viễn chỉ vào tên trường.

### 5.2. Ba giai đoạn có quyền thay đổi khác nhau

| Giai đoạn | Câu hỏi trước khi sửa | Nguyên tắc xử lý |
| --- | --- | --- |
| Chưa bàn giao cho kho/vận tải | Đã có đối tượng hoặc kế hoạch đích nào chưa? | Sửa đúng nguồn và phát cập nhật theo thiết kế |
| Đã bàn giao, chưa thực thi hoặc thực thi một phần | Ai đang giữ công việc và trạng thái nào khóa thay đổi? | Đồng bộ quyết định với công việc mở và kế hoạch |
| Đã GI hoặc đã có chứng từ sau | Có thể đảo bước nào, phạm vi hủy là gì? | Đọc phụ thuộc, dùng reversal/cancellation/returns đúng sự kiện |

SAP mô tả khả năng cập nhật một số trường delivery tích hợp với TM phụ thuộc giai đoạn, kịch bản và trạng thái warehouse execution/processing. Vì vậy, không dùng quy tắc “đã phân phối thì mọi trường đều không sửa được” hoặc “vẫn mở màn hình sửa thì mọi trường đều được sửa”. [SAP Help — Delivery Updates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/693aeda8a54147aa98026d269dbc8322.html?q=resource)

### 5.3. Giữ một quyết định được kiểm soát cho mỗi thay đổi

Nếu kho ghi 90 EA do short pick còn TM vẫn cần 100 EA, đừng sửa cả hai độc lập để “cho giống”. Trước hết chốt nghiệp vụ giao 90 hay lấy bù 10. Sau đó dùng điểm khởi tạo được hỗ trợ và xác nhận kết quả lan truyền.

Đối với một thay đổi, nên lưu:

~~~text
Đối tượng và phiên bản trước thay đổi:
Sự kiện hoặc yêu cầu nghiệp vụ:
Người chấp thuận:
Trường và lượng cần đổi:
Điểm khởi tạo:
Trạng thái và điều kiện cho phép:
Các đối tượng cần được cập nhật:
Bằng chứng bên nhận đã áp dụng:
Công việc hoặc kế hoạch còn mở:
~~~

“Phiên bản” ở đây là cách quản lý tình huống, không mặc định mọi giao diện SAP có một trường version chung. Dùng số thông điệp, change timestamp hoặc khóa khác phù hợp thiết kế.

## 6. Điểm bàn giao phải có điều kiện nhận và bằng chứng hoàn tất

### 6.1. Từ LE delivery sang kho

Điểm bàn giao gồm nhiều bước:

1. Delivery đủ điều kiện được chọn để phân phối.
2. Dữ liệu được phát theo kênh tích hợp.
3. Hệ thống kho nhận và kiểm tra dữ liệu.
4. Đối tượng kho hợp lệ được tạo hoặc cập nhật.
5. Công việc được phép chuyển sang bước thực thi theo quy trình.
6. Người giám sát có thể truy ngược đối tượng kho về delivery/item nguồn.

Một trạng thái “đã gửi” chưa chứng minh bước 4 hoặc 5 đã hoàn tất. Giao diện nhận thành công về kỹ thuật cũng chưa tự chứng minh dữ liệu nghiệp vụ hợp lệ nếu còn lỗi xử lý ứng dụng.

Trong phạm vi decentralized WMS truyền thống, SAP mô tả delayed distribution và quan hệ giữa phân phối với change management. Nguồn này minh họa rằng thời điểm bàn giao và quyền thay đổi phải được thiết lập, không phải luôn cố định cho mọi delivery. [SAP Help — Delayed Distribution of Inbound and Outbound Deliveries to the Decentralized WMS](https://help.sap.com/docs/SAP_ERP/b9f277e5ff1f439ca0de1d80158a961a/fc6cb6531de6b64ce10000000a174cb4.html?locale=en-US)

Không dùng các mã trạng thái của decentralized WMS cổ điển làm bản đồ chung cho mọi release EWM hoặc WMS bên thứ ba.

### 6.2. Từ nhu cầu giao sang vận tải

TM có thể nhận nhu cầu dựa trên order hoặc delivery tùy luồng. Nếu lập kế hoạch sớm từ order, khi delivery phát sinh cần kiểm tra cơ chế cập nhật/tiêu thụ nhu cầu, không đếm cả nhu cầu order và delivery thành hai chuyến hàng độc lập.

Trong phạm vi SAP TM 9.6 được tài liệu mô tả, delivery-based transportation requirement biểu diễn nhu cầu từ một delivery và có thể tạo FU hoặc tiêu thụ FU đã có. Đây là một đối tượng cần nhận diện trong luồng external TM tương ứng; không bắt buộc người học tìm cùng màn hình DTR trong mọi kiến trúc embedded. [SAP Help — Delivery-Based Transportation Requirement](https://help.sap.com/docs/PRODUCT_ID/54cf405c9d9e4c96bf091967ea29d6a7/4d3c4a444b9e4e89afbb88778661d019.html)

### 6.3. Từ kế hoạch vận tải sang kho

Kế hoạch phải cung cấp các thông tin đủ để kho thực hiện bước liên quan: nhu cầu nào thuộc chuyến, ngày giờ nào, phương tiện hoặc tài nguyên nào, điểm nhận/xếp nào theo thiết kế. Kho không nên tự tạo một chuyến thứ hai chỉ vì chưa thấy đối tượng vận tải được đồng bộ.

Với kiểu TU-based, một FO phía TM và TU phía EWM phải được liên kết qua cơ chế tích hợp của kịch bản. Với ASR, người giám sát dùng FO và các đối tượng liên quan trong mô hình đó, không tạo thêm TU để bắt chước luồng cũ.

### 6.4. Từ thực thi kho trở về delivery và TM

Kết quả có thể gồm lượng thực tế, batch, HU, trọng lượng, loading, GI và departure. Những dữ liệu này có thể được phát ở các thời điểm khác nhau; không giả định mọi cập nhật chỉ diễn ra ở một thông điệp duy nhất.

Trong ví dụ TU-based outbound của SAP, TM gửi kế hoạch sang EWM; EWM phản hồi kết quả khi xe rời. Nếu bật early updates, có thể có phản hồi bổ sung khi loading hoàn tất. Điều kiện này thuộc kịch bản được mô tả, không có nghĩa mọi kho đều phát cùng sự kiện ở cùng thời điểm. [SAP Help — Example Process: Delivery- and Order-Based Planning (Outbound)](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html)

### 6.5. Mẫu tiêu chí hoàn tất một điểm bàn giao

| Điểm bàn giao | Điều kiện đầu vào | Điều kiện nhận hoàn tất |
| --- | --- | --- |
| Delivery → kho | Đúng nguồn kho, vật tư, đơn vị, đối tác và khả năng phân phối | Đối tượng kho tồn tại hợp lệ và tham chiếu đúng |
| Nhu cầu → TM | Đúng tính liên quan vận tải, địa điểm, lượng và lịch | Nhu cầu/FU hợp lệ, không tạo trùng |
| Kế hoạch TM → kho | Chuyến được phát theo thiết lập, gán nhu cầu đúng | Kho nhận đối tượng và dữ liệu kế hoạch đúng |
| Kết quả kho → LE | Lượng, HU hoặc GI được xác nhận đúng bước | LE phản ánh kết quả theo cùng tham chiếu |
| Kết quả kho → TM | Sự kiện được phát ở mốc cấu hình | FU/FO phản ánh lượng và sự kiện tương ứng |
| GI → kế toán | Nghiệp vụ goods movement được ghi thành công | Chứng từ lượng/giá trị phù hợp và truy xuất được |

Không dùng một dấu kiểm kỹ thuật để đánh dấu cả bảng. Mỗi dòng đo một phần khác nhau của tiến trình.

## 7. Thứ tự vận tải và kho: transport-driven hoặc warehouse-driven

### 7.1. Transport-driven

Trong thiết kế transport-driven, một phần hoặc toàn bộ việc lập kế hoạch vận tải diễn ra trước khi thực thi kho được mở. Mục tiêu có thể là pick theo chuyến, theo thời gian xe hoặc theo cấu trúc tải đã xác định.

Với chức năng ASR được SAP mô tả, có kịch bản chặn warehouse activities cho đến khi điều kiện planning và việc mở xử lý kho được đáp ứng. Người vận hành cần xác định trạng thái Ready for Warehouse Processing ở đúng đối tượng, không coi việc đã có delivery là đã được phép lấy hàng. [SAP Help — Transport-Driven Execution](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f296651f454c4284ade361292c633d69/ae0ced8983174a4da82e7129eae9f065.html?locale=en-US&state=PRODUCTION&version=2022.001)

### 7.2. Warehouse-driven

Trong warehouse-driven, kho có thể xử lý trước hoặc song song với planning theo thiết kế. Khi hàng đã được chuẩn bị, dữ liệu HU và lượng thực tế giúp vận tải lập kế hoạch chính xác hơn.

SAP mô tả trong warehouse-driven ASR, warehouse processing không bị chặn ban đầu; sau picking, packing và readiness, FU được cập nhật thông tin HU và thay đổi lượng để phục vụ planning. Đây là hành vi của kịch bản được hỗ trợ, không phải một bước bắt buộc của luồng TU-based. [SAP Help — Warehouse-Driven Scenario](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a%20/b5625b85db90419fb036adf06b25ddb6.html)

### 7.3. Cách nhận diện trong thực tế

Hãy tìm câu trả lời cho:

- ODO có bị chặn xử lý ngay khi tạo không, và bởi điều kiện nào?
- Ai được mở warehouse processing?
- FU được tạo từ nhu cầu nào và ở mốc nào?
- Khi HU thay đổi, planning hiện có được cập nhật hay cần thao tác lại?
- Thời điểm nào lượng và cấu trúc hàng trở thành cơ sở kế hoạch vận tải?
- Nếu chỉ một phần FU được gán vào FO, điều gì xảy ra với phần còn lại?

Không gán nhãn transport-driven chỉ vì TM được cài đặt. Nhãn phải mô tả thứ tự và cơ chế kiểm soát của luồng cụ thể.

## 8. Hợp đồng dữ liệu giữa các miền

“Hợp đồng dữ liệu” trong bài là tập quy tắc hai phía thống nhất, không phải tên một đối tượng SAP riêng.

### 8.1. Dữ liệu cần thống nhất

| Nhóm | Trường hoặc ý nghĩa cần đối chiếu | Sai lệch điển hình |
| --- | --- | --- |
| Định danh | Hệ thống nguồn, delivery, item, external reference, quan hệ split | Nối nhầm hai delivery trùng số ở hai hệ thống |
| Vật tư | Mã vật tư/product và mapping | Mã đúng hình thức nhưng không tồn tại ở kho |
| Đơn vị | Đơn vị cơ sở, đơn vị giao, hệ số và precision | 10 BOX bị đọc thành 10 EA |
| Số lượng | Requested/planned/confirmed/actual theo định nghĩa | Đổi số kế hoạch thành số thực tế mà không xác nhận |
| Địa điểm | Plant, storage location, warehouse, shipping point, location | Cùng tên kho nhưng mapping sang điểm vận tải khác |
| Thời gian | Múi giờ, planned/actual, cửa sổ giao và thứ tự sự kiện | Xe đến trước ngày lấy hàng vì lệch múi giờ |
| HU | ID, cấp cha con, nội dung, gross/net/tare | Cộng cả pallet và thùng con thành hai lượng |
| Batch/serial | Cấp chi tiết và nơi xác nhận | Tổng đúng nhưng dữ liệu truy xuất chưa cập nhật |
| Trạng thái | Đối tượng, ý nghĩa, điều kiện chuyển và bên phát | “Completed” của FO bị hiểu là GI complete |
| Hủy | Khóa gốc, phạm vi hủy, phản hồi và phụ thuộc | Hủy chuyến nhưng delivery vẫn đang xuất |
| Thông điệp | ID, lần gửi, quan hệ cập nhật, phản hồi kỹ thuật/nghiệp vụ | Gửi lại tạo trùng đối tượng hoặc áp dữ liệu cũ |

### 8.2. Số lượng kế hoạch và thực tế cùng có thể đúng

Giả định kế hoạch 100 EA, kho thực tế chuẩn bị 90 EA. Ở thời điểm kho vừa xác nhận, TM chưa nhận cập nhật nên vẫn có kế hoạch 100 EA. Sự khác nhau mô tả hai giai đoạn của tiến trình; cần xác định cập nhật đang chờ hay lỗi.

Nó trở thành sai lệch cần xử lý nếu bên nhận không áp kết quả khi đã đến điểm bàn giao, hoặc kế hoạch tiếp tục được sử dụng như dữ liệu thực tế dù đã biết thay đổi. Phải đặt thời điểm và loại lượng cạnh mỗi con số.

### 8.3. Không ghi ngược một sự kiện chỉ vì đồng bộ trễ

Nếu kho đã xác nhận hàng thật 90 EA, không sửa lại thành 100 để giống TM cũ. Nếu LE đã nhận GI 90, không tạo GI thêm 10 chỉ để bằng kế hoạch ban đầu. Sửa nguyên nhân cập nhật hoặc quyết định nghiệp vụ; giữ bằng chứng thực tế làm cơ sở.

## 9. Ca thực hành chính: giao thiếu trong luồng EWM TU–TM

### 9.1. Dữ kiện và phạm vi

Ca A sử dụng mô hình **TM–EWM dựa trên EWM TU**, có LE delivery ở hệ thống S4-A, EWM ở hệ thống EWM-A và TM ở hệ thống TM-A. Cách phân bổ hệ thống này là dữ kiện của ca; không dùng nó làm cấu trúc duy nhất được hỗ trợ.

| Thuộc tính | Dữ kiện ca A |
| --- | --- |
| Sales order | SO-A, M-A, 100 EA |
| LE delivery | D-A, item 10, ban đầu 100 EA |
| Nguồn kho | Plant P100, storage location E100, EWM warehouse W100 |
| EWM object | ODO-A tham chiếu D-A/item 10 |
| TM demand | Nhu cầu/FU-A của D-A, kế hoạch ban đầu 100 EA |
| Chuyến | FO-A tại TM, có liên kết TU-A tại EWM theo kiểu tích hợp |
| Điểm nhận | LOC-C, không thay đổi trong ca |
| Tồn IM đầu ca | 200 EA M-A thuộc phạm vi của nguồn xuất |
| Chi phí giả định | 120.000 VND/EA, không thay đổi |
| Hàng thực tế lấy được | 90 EA; 10 EA chưa lấy được |
| Quyết định nghiệp vụ | Cho phép giao 90 EA, giữ 10 EA của SO-A mở |
| Bao gói | 10 EA/thùng; mỗi thùng là HU con; một pallet là HU ngoài cùng |
| Trọng lượng | Hàng 2 kg/EA; thùng tare 1 kg; pallet tare 9 kg |
| Kế hoạch ban đầu | 10 thùng chứa 100 EA trên một pallet; gross 219 kg |
| Kết quả sau quyết định | 9 thùng chứa 90 EA trên một pallet; gross cần tính |
| Giới hạn khối lượng của phương án xe | 230 kg cho phần hàng ca này; các giới hạn khác được giả định thỏa mãn |
| Luồng cập nhật lượng | EWM dùng chức năng điều chỉnh được hỗ trợ của ca, LE nhận kết quả |
| Luồng cập nhật TM | Ca bật early update khi loading hoàn tất theo kiểu TU-based |
| GI | Nhân viên có quyền khởi tạo ở EWM; S4-A ghi nhận cập nhật theo tích hợp |
| Chứng từ sau | Chưa billing, chưa freight settlement, chưa reversal |
| Giao dịch khác | Không có nhập, xuất hoặc thay đổi giá khác |

Ca giả định cấu hình cho phép giao thiếu qua luồng hợp lệ và cơ chế truyền dữ liệu đã được thiết kế. Bài không hướng dẫn bỏ qua lỗi hoặc ép trường để tạo kết quả này.

10 EA chưa lấy được phải có hồ sơ ngoại lệ kho riêng. Giảm lượng giao về 90 không tự giải thích tồn chênh ở bin. Trong ca, tổng tồn IM 200 EA không được coi là bằng chứng toàn bộ đều đang ở vị trí có thể lấy ngay.

### 9.2. Trạng thái tại 08:00

- LE D-A có lượng 100 EA.
- EWM ODO-A yêu cầu 100 EA, mới xác nhận picking 90 EA.
- Kế hoạch TM FU-A/FO-A còn 100 EA, gross kế hoạch 219 kg.
- Chưa loading, chưa GI.
- Kho đã báo thiếu 10 EA và shipping chưa hoàn tất quyết định hệ thống.

Có hai việc cần giải quyết song song về trách nhiệm, nhưng không được sửa dữ liệu độc lập:

1. Nghiệp vụ xác nhận giao 90 hay lấy bù 10.
2. Kho xác minh chênh lệch thực tế và xử lý công việc còn mở theo quyết định.

TM không được tự quyết định rằng order chỉ cần 90 chỉ vì xe đang sẵn sàng. Shipping cũng không nhập pick 100 ở LE thay cho xác nhận thực tế của EWM.

### 9.3. Đề bài cho người học

1. Xác định người quyết định giao thiếu và nơi ghi nhận kết quả kho.
2. Tính gross thực tế của 90 EA được đóng chín thùng trên pallet.
3. Chỉ ra các đối tượng cần được cập nhật khi D-A còn 90 EA.
4. Tại thời điểm EWM/LE đã có 90 nhưng TM còn 100, cần thu thập dữ liệu gì?
5. Nếu early update sang TM lỗi do mapping đơn vị, nhóm nào sửa nguyên nhân và nhóm nào xác nhận kết quả?
6. Sau GI 90 thành công và cập nhật đầy đủ, tính tồn cuối và giá trị xuất.
7. Chỉ ra những trạng thái chưa chứng minh GI: TU đã tạo, loading hoàn tất hoặc xe đã check-in.
8. Giải thích phần SO-A còn lại và lý do không tạo thêm một D-A mới để thay cập nhật đang lỗi.

### 9.4. Tự đối chiếu trách nhiệm

| Việc cần làm | Chủ quyết định/xác nhận | Bằng chứng hoàn tất |
| --- | --- | --- |
| Chấp thuận giao 90, giữ 10 mở | Shipping phối hợp chủ SO-A | Quyết định và lượng nghĩa vụ còn lại |
| Ghi short pick và xử lý phần 10 | Kho/EWM | Xác nhận thực tế, công việc mở hoặc hủy được xử lý |
| Đổi lượng thực giao qua luồng hỗ trợ | Vai trò có quyền trong EWM/LE theo thiết kế ca | ODO-A và D-A thống nhất 90 EA |
| Đóng gói chín thùng | Kho/packing | Nội dung HU đúng 90 EA và nhãn hiện hành |
| Cập nhật planning theo kết quả | TM nhận dữ liệu và điều phối xác nhận | FU-A/FO-A đúng lượng và trọng lượng cuối |
| Xử lý lỗi mapping thông điệp | Tích hợp phối hợp chủ dữ liệu | Thông điệp xử lý thành công và dữ liệu đích đúng |
| GI | Kho tại EWM theo quyền ca | Chứng từ xuất và cập nhật S4-A |
| Kiểm tra giá trị | MM và FI/CO | Material document và chứng từ kế toán liên quan |

“Chủ dữ liệu” không có nghĩa phải sửa bằng tay ở mọi bản sao. Một điểm khởi tạo hợp lệ phải tạo kết quả mà các bên nhận có thể truy xuất và xác minh.

### 9.5. Phép tính bao gói và lượng

~~~text
Net hàng thực = 90 × 2 = 180 kg
Tare thùng = 9 × 1 = 9 kg
Tare pallet = 9 kg
Gross thực = 180 + 9 + 9 = 198 kg

Chênh gross so với kế hoạch = 219 − 198 = 21 kg
Lượng giảm so với kế hoạch = 100 − 90 = 10 EA
~~~

219 kg gồm 200 kg hàng, 10 kg thùng và 9 kg pallet. 198 kg gồm 180 kg hàng, 9 kg thùng và 9 kg pallet. Chênh 21 kg có cả 20 kg hàng và 1 kg thùng; không dùng chênh trọng lượng để tự suy lượng khi chưa hiểu bao bì.

Cả hai gross đều nhỏ hơn 230 kg theo dữ kiện khối lượng ca. Điều này không miễn kiểm tra thể tích, kích thước, tương thích tải hoặc các điều kiện khác trong thực tế. Bài đã giả định chúng thỏa mãn để tập trung vào dữ liệu tích hợp.

### 9.6. Dòng thời gian và bằng chứng

| Giờ | Sự kiện của ca | Trạng thái cần diễn giải |
| --- | --- | --- |
| 08:00 | Kho xác nhận chỉ pick được 90/100 EA | Có chênh thực thi cần quyết định |
| 08:05 | Chấp thuận giao 90 EA, giữ 10 mở | Quyết định nghiệp vụ đã có, chưa thay mọi dữ liệu |
| 08:10 | Xử lý điều chỉnh và công việc kho theo luồng; LE nhận 90 | ODO và delivery thống nhất lượng cuối |
| 08:20 | Pack đủ 90, chín thùng trên một pallet, gross 198 kg | Dữ liệu packing cuối cần được chuyển đúng mốc |
| 08:30 | Loading hoàn tất; early update sang TM được phát | Có yêu cầu cập nhật, chưa chắc TM đã áp dụng |
| 08:31 | Thông điệp lỗi vì mapping đơn vị theo dữ kiện ca | TM vẫn có 100/219, lỗi cần xử lý |
| 08:40 | Nguyên nhân mapping được sửa; thông điệp được xử lý lại đúng cơ chế | Phải kiểm chứng TM thành 90/198 |
| 08:45 | TM xác nhận FU/FO đúng kết quả và phương án vẫn hợp lệ | Hoàn tất đối chiếu vận tải trước mốc GI của ca |
| 08:50 | GI khởi tạo ở EWM và S4-A nhận kết quả thành công | Cần chứng từ vật tư/giá trị làm bằng chứng |
| 09:00 | Xe rời theo quy trình; xác nhận gửi/nhận cập nhật departure | Departure là sự kiện riêng, không thay GI |

Dòng thời gian là thiết kế đào tạo. Nó không áp một quy tắc mọi hệ thống phải chờ cùng mốc early update hoặc GI đúng thứ tự giờ như vậy. Khi lỗi cập nhật xảy ra, quyết định có giữ bước tiếp theo hay không phải theo điều kiện vận hành và thiết kế đã được phê duyệt.

### 9.7. Ở 08:31, điều gì đang đúng và điều gì chưa hoàn tất?

- EWM có thể đã ghi nhận đúng 90 EA thực tế và gross 198 kg.
- LE đã nhận lượng 90 theo dữ kiện.
- TM còn dữ liệu kế hoạch 100/219 do cập nhật chưa xử lý thành công.
- Không có cơ sở sửa EWM trở lại 100 chỉ để giống TM.
- Chưa được kết luận điểm bàn giao sang TM hoàn tất.
- Nhóm tích hợp cần giữ message ID, tham chiếu FO/TU/delivery và thông báo mapping.
- Sau sửa, cả kỹ thuật và nghiệp vụ phải được đọc lại; thông điệp xanh chưa đủ nếu FU/FO vẫn 100.

Một kết luận lỗi đúng là: “Cập nhật kết quả loading của D-A/TU-A sang FO-A chưa áp dụng do mapping đơn vị; EWM/LE có 90 EA, TM còn 100 EA tại 08:31.” Câu này chỉ rõ ranh giới lỗi và bên cần hành động.

### 9.8. Kết quả sau GI

Theo giả định không có giao dịch khác:

~~~text
GI ròng = 90 EA
Tồn IM cuối = 200 − 90 = 110 EA
Giá trị xuất = 90 × 120.000 = 10.800.000 VND
SO-A còn chưa giao theo GI = 100 − 90 = 10 EA
~~~

Giá trị xuất và bút toán liên quan được kiểm tra ở hệ thống ghi nhận goods movement. Trong luồng hàng bán được định giá của ca, mô hình kế toán là Nợ giá vốn/Có tồn kho theo cấu hình thực tế. Không lấy FO đã hoàn tất hoặc giá cước vận tải làm bằng chứng cho số 10.800.000 VND.

SAP mô tả PGI cập nhật lượng và giá trị tồn cùng các chứng từ liên quan; giá trị căn cứ chi phí vật tư. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9)

### 9.9. Mẫu kết quả cuối ca

~~~text
Phạm vi: TU-based outbound, D-A/item 10, ODO-A, FU-A, FO-A, TU-A
Quyết định: giao 90 EA, SO-A giữ mở 10 EA
Kho: pick/pack 90 EA, gross pallet 198 kg
LE: delivery lượng cuối 90 EA, GI đã nhận thành công
TM: lượng cuối 90 EA, gross 198 kg, kế hoạch và execution được đối chiếu
Tồn: 200 → 110 EA, không có giao dịch khác
Giá trị xuất: 10.800.000 VND, ghi tham chiếu chứng từ thực tế
Lỗi tích hợp: nguyên nhân mapping đã sửa, message đã áp dụng đúng
Departure: xác nhận theo luồng riêng
Billing/freight settlement: chưa thực hiện trong ca
~~~

Không ghi số material document hoặc số thông điệp giả vào biên bản thực tế. Các mã trong bài là ký hiệu để hiểu quan hệ.

## 10. Ca ASR độc lập: một FO lấy hàng từ hai phạm vi kho

Ca B dùng ASR embedded theo phạm vi được hỗ trợ. Không sử dụng TU-A của ca chính.

Dữ kiện:

- D-B1 xuất 60 EA M-B từ storage location được EWM quản lý.
- D-B2 xuất 40 EA M-C từ storage location được IM quản lý.
- Hai nguồn ở cùng địa điểm lấy hàng theo thiết kế ca.
- FU-B1 và FU-B2 được gán vào FO-B.
- Kho EWM có WT cho D-B1; phần IM có quy trình shipping riêng phù hợp.
- Mỗi delivery và nguồn có điều kiện GI riêng cần được đáp ứng.
- Chưa xảy ra GI ở đầu ca.

SAP mô tả ASR embedded EWM có FO chứa các storage location thuộc EWM và IM, có thể cùng dùng loading point theo phạm vi. [SAP Help — Advanced Shipping and Receiving for Embedded EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/c34f79e13e0c4de7ae72d8741cb25384.html?locale=en-us)

### 10.1. Bảng kiểm tra theo từng nguồn

| Đối tượng | Bằng chứng cần xem | Không suy từ đối tượng khác |
| --- | --- | --- |
| D-B1 | ODO/WT, lượng và HU của phần EWM | Không lấy D-B2 đã sẵn sàng làm bằng chứng D-B1 pick xong |
| D-B2 | Lượng và điều kiện shipping của phần IM | Không tạo WT chỉ để giống nguồn EWM |
| FO-B | FU được gán đúng, sự kiện và lượng từng phần | Không coi tổng 100 EA là đủ nếu trộn hai vật tư |
| GI mỗi phần | Chứng từ xuất và cập nhật liên quan | Không lấy FO check-in thay chứng từ GI |

FO-B là điểm điều phối chuyến nhưng không làm mất ranh giới vật tư, delivery và nguồn kho. Nếu D-B1 chưa pick đủ, cần xử lý phần đó theo luồng kho; không đánh dấu hoàn tất toàn bộ bằng một trạng thái FO.

### 10.2. Kết luận quan trọng của ca

Không tìm EWM TU như điều kiện chung trong ASR. Không nhập pick ở IM để bù WT thiếu của EWM. Khi một màn hình tích hợp có thể kích hoạt nhiều hành động, vẫn phải đọc kết quả ở các chứng từ chịu tác động và xác nhận phần nào đã hoàn tất.

## 11. Delivery split, batch split và thay đổi HU

### 11.1. Ba sự kiện khác nhau

| Sự kiện | Điều thay đổi | Câu hỏi đối chiếu |
| --- | --- | --- |
| Batch split | Một lượng vật tư được biểu diễn theo nhiều batch | Tổng các chi tiết có bằng lượng giao không? |
| Delivery split | Nhu cầu giao được tách thành các delivery/đối tượng kế tiếp | Phần nào thuộc chứng từ cũ, phần nào thuộc chứng từ mới? |
| HU thay đổi | Cách hàng được đóng hoặc nhóm vào kiện thay đổi | Lượng, quan hệ HU, nhãn và trọng lượng đã cập nhật chưa? |

Một batch split không tự có nghĩa phát sinh chuyến thứ hai. Một HU mới không tự có nghĩa phát sinh doanh thu hoặc GI mới. Một delivery split cũng không được cộng cả lượng trước split và lượng sau split như hai nhu cầu độc lập.

Trong TU-based integration, SAP mô tả việc batch được xác định ở EWM và phản hồi có thể tạo subitem tương ứng ở TM. Vì thế, FU/FO lúc lập kế hoạch chưa có batch không nhất thiết là lỗi nếu thiết kế cho phép xác định batch ở kho sau đó. [SAP Help — Batch Split](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/392db0527c609f11e10000000a441470.html?q=Date+)

### 11.2. Ca split độc lập

D-C ban đầu 100 EA M-C. Sau quyết định vận hành hợp lệ, 60 EA đi chuyến FO-C1 và 40 EA đi FO-C2. Kết quả được hệ thống xử lý thành delivery D-C1 60 EA và D-C2 40 EA theo luồng hỗ trợ của ca.

~~~text
Tổng sau split = 60 + 40 = 100 EA
Không tính: 100 trước split + 60 + 40 = 200 EA
~~~

Cần kiểm tra:

- Chứng từ gốc còn giữ lượng nào và trạng thái nào?
- Hai delivery sau có tham chiếu nguồn và tổng nhu cầu đúng không?
- ODO/WT/HU nào thuộc từng phần?
- FU nào thuộc từng FO và có còn phần không được gán không?
- Có công việc kho mở cho lượng đã chuyển sang đối tượng khác không?
- GI của từng phần đã thực hiện chưa và lượng ròng là bao nhiêu?

Ca không khẳng định mọi split đổi tên chứng từ như ví dụ. Một số luồng giữ chứng từ gốc cho một phần và tạo chứng từ mới cho phần còn lại. Điều bắt buộc là giữ quan hệ và không mất hoặc nhân đôi nhu cầu.

### 11.3. Điều kiện split phụ thuộc kiểu tích hợp

Với ASR, SAP mô tả các điểm split theo giai đoạn planning và warehouse processing, dựa trên FU; sau split có thể phát sinh ODO và LE delivery tương ứng. Tài liệu cũng cảnh báo về trường hợp còn open WT khi cố hoàn tất loading để split. [SAP Help — Delivery Split for Outbound Delivery Orders in Advanced Shipping and Receiving](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/baafa7fee1a04e7982333393316ab9d1.html?q=outbound+delivery)

Không dùng điều kiện split của ASR để bỏ qua giới hạn của external TM–ERP cũ. Ngược lại, tài liệu của một release external TM không phải bằng chứng mọi split đều bị cấm sau khi delivery đã đến EWM trong các kịch bản mới.

Người làm chức năng phải ghi rõ sản phẩm, release, loại integration và trạng thái hiện tại khi phân tích “có split được không”.

### 11.4. Thay HU nhưng lượng hàng không đổi

Giả định một pallet bị hỏng trước GI. Hàng vẫn đủ 90 EA nhưng phải đổi pallet và nhãn. Kho xác nhận hàng, đóng lại HU theo luồng hỗ trợ. Các bên nhận cần dữ liệu HU cuối, không chỉ tổng 90 EA.

Kiểm tra trọng lượng tare có đổi không. Nếu pallet mới tare 12 kg thay 9 kg trong ca chính, gross thành 201 kg dù hàng vẫn 90 EA. Việc chỉ truyền lượng mà bỏ dữ liệu bao bì có thể làm kế hoạch tải hoặc chứng từ vận tải lỗi thời.

Nếu một HU chứa hàng nhiều delivery theo quy trình được hỗ trợ, thay HU có thể ảnh hưởng nhiều tham chiếu. Không xóa một delivery khỏi kế hoạch mà bỏ qua các item khác trong cùng cấu trúc đóng gói.

## 12. Ready for Shipping, loading, GI và departure không cùng nghĩa

### 12.1. Ma trận sự kiện

| Sự kiện hoặc trạng thái | Điều nó chứng minh trong phạm vi thích hợp | Điều cần kiểm tra riêng |
| --- | --- | --- |
| Delivery được phân phối | Yêu cầu đã qua bước bàn giao theo trạng thái được đọc | Đối tượng kho hợp lệ và công việc được mở |
| Ready for Warehouse Processing | Đã đạt điều kiện cho xử lý kho theo kịch bản | Pick/pack chưa chắc đã làm |
| Picking hoàn tất | Kết quả picking thuộc phạm vi đã được xác nhận | Packing, loading, GI |
| Ready for Shipping | Sẵn sàng giao theo điều kiện chức năng | Chứng từ GI và departure |
| Loading hoàn tất | Loading đã được xác nhận theo luồng | GI, thông điệp và vận chuyển thực tế |
| GI hoàn tất tại nguồn | Nguồn ghi nhận nghiệp vụ đã hoàn tất | Hệ thống đích nhận và ghi giá trị đúng |
| Xe check-out/departure | Sự kiện rời địa điểm đã được ghi nhận | Khách nhận, billing hoặc settlement |
| FO hoàn tất theo trạng thái được xem | Chu trình của đối tượng vận tải đạt điều kiện tương ứng | Mọi delivery con và giá trị kế toán theo từng phạm vi |

Một số ứng dụng tích hợp có thể tự suy diễn hoặc đăng ký bước trước khi nhận sự kiện sau. Vì vậy, kiểm tra log và cấu hình thực tế, tránh đòi người dùng nhấn từng trạng thái nếu thiết kế tự động hóa đã xử lý chúng. Tài liệu SAP Learning trình bày khả năng đơn giản hóa cập nhật các bước trong một số luồng tích hợp Public Edition. [SAP Learning — Integrating Transportation and Warehouse Management](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/integrating-transportation-and-warehouse-management_ab8470c7-8388-4059-b784-140688a44bf8)

### 12.2. Cập nhật sớm không phải GI

Trong phạm vi EWM hỗ trợ cập nhật delivery trước goods issue, Ready for Shipping sau picking/packing có thể gửi dữ liệu lượng, batch và HU tới Delivery Management. Nếu phải sửa sau readiness, cần theo luồng đảo readiness và cập nhật lại thích hợp. [SAP Help — Update Delivery in Delivery Management Before Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html)

Không trộn chức năng cập nhật LE trước GI với early update sang TM tại loading finished của ca TU-based. Chúng có đối tượng đích và điều kiện khác nhau. Một dự án có thể sử dụng một, cả hai hoặc một cơ chế khác theo phạm vi được hỗ trợ.

### 12.3. Giám sát bằng trạng thái thuộc đúng đối tượng

Biên bản nên ghi “ODO-A picking complete, D-A GI chưa hoàn tất tại LE, FO-A loading confirmed” thay vì “chuyến hoàn tất”. Cách ghi theo đối tượng cho thấy ngay còn ranh giới nào chưa đạt.

Nếu trạng thái header tổng hợp chưa rõ, đi xuống item, HU hoặc stop/chặng. Một FO có nhiều delivery không được đánh giá chỉ bằng một delivery đã hoàn tất.

## 13. WMS bên thứ ba: xác định rõ giao diện trước khi vận hành

### 13.1. Không giả định WMS ngoài có cùng hành vi EWM

Trong các scope tích hợp WMS bên thứ ba của SAP, delivery được gửi bằng Web Services và các hoạt động như picking, cập nhật, split hoặc goods issue có thể được thực hiện ở WMS rồi gửi confirmation về. Chi tiết thao tác trong WMS phụ thuộc sản phẩm bên ngoài. [SAP Help — Picking and Goods Issue in Third-Party WMS](https://help.sap.com/docs/s4hana-cloud-best-practices/retail-logistics-with-third-party-warehouse-management-69m-br/picking-and-goods-issue-in-third-party-wms?locale=en-US&state=PRODUCTION&version=2608)

Nguồn trên là ví dụ phạm vi Retail Logistics cụ thể. Không lấy toàn bộ luồng của nó làm hợp đồng mặc định cho mọi WMS. Dự án cần xác định giao diện đã chọn, loại nghiệp vụ, dữ liệu và điều kiện phản hồi.

### 13.2. Cập nhật trung gian và xác nhận cuối

SAP có phạm vi WMS cho phép nhiều intermediate update trước final confirmation of goods issue qua các interface được nêu. Điều này minh họa vì sao nhận một cập nhật lượng hoặc packing chưa đồng nghĩa đã nhận xác nhận GI cuối. [SAP Help — Update Outbound Delivery from WMS (Optional)](https://help.sap.com/docs/s4hana-cloud-best-practices/logistics-with-third-party-warehouse-management-1zq-ae/update-outbound-delivery-from-wms-optional?locale=en-US&state=PRODUCTION&version=2608)

Trong thiết kế, cần định nghĩa ít nhất:

- Delivery request được coi là WMS nhận khi nào?
- Có acknowledgment kỹ thuật và acknowledgment nghiệp vụ riêng không?
- Intermediate update được phép thay trường nào?
- Final confirmation mang ý nghĩa gì với lượng, batch, HU và GI?
- Bên nào tạo stock posting trong SAP, ở mốc nào?
- Bên nào khởi tạo hủy; WMS có phải xác nhận đã dừng công việc không?
- Gửi lại một message có tạo trùng không và cơ chế chống trùng là gì?
- Một message cập nhật cũ đến sau message mới được xử lý thế nào?

### 13.3. Ca W độc lập: cập nhật trung gian bị hiểu nhầm

D-W có yêu cầu 50 EA. WMS gửi intermediate update đã pick 40 EA, chưa final GI. Một người tại SAP thấy số 40 được cập nhật và đề nghị tự PGI để đóng delivery.

Chưa đủ cơ sở. Cần xác nhận người đó có đang được phép khởi tạo GI trong thiết kế tích hợp không, WMS còn xử lý 10 EA hay đã chấp thuận giao 40, và final confirmation được kiểm soát thế nào. Nếu WMS sau đó gửi GI 50 mà SAP đã tự ghi 40, quy trình có thể bị lỗi hoặc rơi vào trạng thái không thống nhất.

Kết quả hợp lệ của ca phải xác định một luồng duy nhất cho xác nhận cuối. Intermediate update cung cấp tiến độ, không tự thay đổi nghĩa vụ order hoặc quyền ghi sổ.

### 13.4. Retry phải giữ quan hệ với sự kiện gốc

Khi gửi lại message do timeout, không mặc định tạo một request nghiệp vụ mới với số delivery mới. Xác định hệ thống đích đã áp lần trước chưa, giữ correlation/reference phù hợp và dùng cơ chế retry được thiết kế.

Idempotency là mục tiêu xử lý để một sự kiện được gửi lại không gây tác động nghiệp vụ trùng. Cách thực hiện phải dựa trên giao diện cụ thể; không tự thêm một trường “idempotencyKey” rồi coi mọi SAP API đều hỗ trợ.

## 14. Giám sát lỗi tích hợp theo cả kỹ thuật và nghiệp vụ

### 14.1. Sáu điểm cần xác minh

~~~text
1. Có phát yêu cầu không?
2. Có chuyển đến đúng đích không?
3. Đích có nhận không?
4. Xử lý kỹ thuật có thành công không?
5. Dữ liệu nghiệp vụ có được chấp nhận và áp dụng không?
6. Đối tượng cuối có đúng và truy ngược được về nguồn không?
~~~

Một mã phản hồi HTTP, qRFC hoặc trạng thái middleware không tự trả lời cả sáu câu. Công cụ monitor được chọn theo cơ chế thực tế: qRFC, Web Services, IDoc, middleware hoặc ứng dụng tích hợp của sản phẩm.

SAP EWM Operations Guide trình bày việc giám sát qRFC qua công cụ kỹ thuật và khả năng xem queue trong ngữ cảnh nghiệp vụ bằng Warehouse Management Monitor. Tài liệu này áp dụng cho phạm vi EWM được mô tả; không có nghĩa mọi thông điệp TM/WMS đều đi qua cùng queue. [SAP Help — EWM Operations Guide](https://help.sap.com/doc/46c4636259b14bc493e3785b8318c9f7/9.5.0.2/en-US/EWM_950_Operations_Guide.pdf#page=16)

### 14.2. Ma trận triệu chứng và ranh giới điều tra

| Triệu chứng | Ranh giới cần kiểm tra trước | Bằng chứng ưu tiên |
| --- | --- | --- |
| LE có delivery, kho không thấy | Phân phối LE → WMS/EWM | Tính liên quan, message, reference, lỗi nhận |
| Kho có ODO nhưng không tạo WT | Điều kiện thực thi nội bộ kho hoặc chặn từ planning | Trạng thái ODO, stock, warehouse processing và lỗi |
| TM không có FU | Nhu cầu nguồn → TM | Tính liên quan vận tải, loại nhu cầu và log tạo |
| FO đã gửi nhưng không có TU ở luồng TU-based | TM → EWM theo kiểu TU | Trạng thái phát, message và mapping chuyến |
| Không có TU trong ASR | Trước hết kiểm tra đúng kiến trúc | FO/ASR; có thể không phải lỗi |
| Kho 90, TM 100 | Cập nhật thực thi → planning/execution TM | Mốc phát, số liệu message, trạng thái nhận |
| LE 90, WMS còn 100 sau yêu cầu giảm | Change request và chấp nhận của kho | Response, công việc đang mở, khóa hoặc lỗi |
| FO đã departure nhưng LE chưa GI | Hai sự kiện độc lập hoặc cập nhật lỗi | GI source, stock document và message tới LE |
| Message thành công nhưng dữ liệu sai | Mapping/ngữ nghĩa hoặc đối tượng bị đọc nhầm | Payload hợp lệ, đơn vị, item, version và reference |
| Gửi lại tạo đối tượng thứ hai | Retry/chống trùng | Message ID, business key và lịch sử xử lý |
| Hủy FO nhưng kho vẫn pick | Phạm vi cancellation chưa bao gồm kho | Các request hủy, kết quả nhận và WT còn mở |
| GI đã đảo nhưng TM còn actual cũ | Reverse/update tới TM | Chuỗi gốc–hủy, message và trạng thái FO/FU |

### 14.3. Quy trình xử lý lỗi có kiểm soát

1. Chốt trạng thái thực tế của hàng và quyết định có cần giữ bước tiếp theo.
2. Ghi khóa delivery/item, ODO, FU/FO/TU nếu có và message liên quan.
3. Xác định chiều truyền và mốc sự kiện.
4. Đọc thông báo lỗi gốc, dữ liệu nguồn và dữ liệu đã tới đích.
5. Phân loại nguyên nhân: dữ liệu chủ, mapping, cấu hình, quyền, kết nối, trạng thái nghiệp vụ hoặc thứ tự cập nhật.
6. Sửa nguyên nhân ở đúng nơi được phép.
7. Dùng cơ chế xử lý lại được hỗ trợ, giữ quan hệ sự kiện gốc.
8. Đọc lại đối tượng đích, kiểm tra tổng và chi tiết.
9. Xác nhận không còn công việc hoặc nhu cầu trùng.
10. Đóng hồ sơ với bằng chứng cuối và người nhận bàn giao.

Không xóa queue hoặc đổi trạng thái trực tiếp để làm màn hình hết đỏ. Xóa dấu vết không chứng minh nghiệp vụ đã hoàn tất và có thể làm mất khả năng khôi phục có căn cứ.

### 14.4. Lỗi cũ đến sau cập nhật mới

Giả định WMS có hai intermediate update: lần 1 là 40 EA, lần 2 là 50 EA. Nếu lần 1 được xử lý lại sau lần 2, cần biết giao diện xử lý bản cập nhật cũ thế nào. Kết quả không được đánh giá chỉ bằng “cả hai message đều xanh”.

Đây là tiêu chí phải thử trong thiết kế tích hợp, kể cả khi ứng dụng có cơ chế khóa hoặc thứ tự riêng. Không tự sửa payload của một message cũ thành giá trị mới để vượt lỗi; điều đó làm thay đổi ý nghĩa sự kiện.

## 15. Thay đổi muộn và hủy: theo sự kiện đã xảy ra

### 15.1. Hủy một đối tượng không tự hủy toàn chuỗi

| Yêu cầu | Điều phải xác minh |
| --- | --- |
| Hủy delivery chưa phân phối | Có FU/FO hoặc nhu cầu kế tiếp nào đã được tạo không? |
| Hủy sau phân phối kho | Kho đã nhận chưa, còn WT hay hàng đang ở staging không? |
| Hủy hoặc đổi FO | Có thể unassign/replan không, xe đã đến hoặc load chưa? |
| Giảm lượng sau packing | HU, nhãn, lượng và trọng lượng cần đổi ở những đâu? |
| Sửa sau GI | Có reversal được hỗ trợ không, phạm vi và chứng từ sau là gì? |
| Khách trả sau giao | Có phải dùng returns thay vì đảo GI nhầm không? |

Nếu carrier hủy chuyến nhưng hàng vẫn cần giao, thường phải xử lý kế hoạch vận tải và phương án thay thế, không xóa nghĩa vụ đơn hàng. Nếu khách hủy hàng, chỉ hủy FO vẫn để lại delivery và công việc kho có thể được thực hiện.

### 15.2. Phạm vi reversal phải được biết trước

Với EWM, tài liệu SAP mô tả có thể đảo GI trong outbound process bằng các delivery app tương ứng. Điểm khởi tạo và kết quả hai phía phải được kiểm tra theo luồng thực tế. [SAP Help — Reversal of Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html)

Nếu nhiều delivery được EWM post GI chung trong một material document, tài liệu SAP nêu việc hủy áp dụng cho toàn material document đó. Không cam kết hủy riêng một delivery trước khi kiểm tra quan hệ chứng từ chung. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002)

Với LE-SHP tiêu chuẩn, phụ thuộc billing và phạm vi đảo GI cần được kiểm tra trước khi sửa lại delivery. Không lấy quy tắc của một luồng đặc thù làm cách hủy chung cho mọi integration. [SAP Help — Goods Issue Reversal](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html)

### 15.3. Ca hủy độc lập

D-R có 70 EA đã pack, FO-R đã được gán và hàng chưa GI. Carrier báo xe không tới.

Cần chốt mục tiêu trước:

- Nếu vẫn giao 70 EA bằng xe khác: điều phối vận tải xử lý FO/assignment theo điều kiện cho phép; kho giữ hoặc điều chỉnh staging/loading theo kế hoạch mới.
- Nếu khách hủy 70 EA: chủ đơn hàng xác nhận quyết định; kho dừng và xử lý công việc/HU; delivery và nhu cầu TM được hủy hoặc điều chỉnh qua luồng hỗ trợ.
- Nếu hàng đã GI khi nhận yêu cầu: kiểm tra sự kiện thực tế, chứng từ sau và luồng reversal/returns phù hợp trước khi thao tác.

Không có đáp án “hủy FO là xong” cho cả ba trường hợp. Phạm vi hủy phải gắn với mục tiêu nghiệp vụ.

### 15.4. Freight settlement có luồng giá trị riêng

FO thực hiện vận tải và freight settlement không thay thế hóa đơn bán hàng. SAP mô tả freight settlement dùng chứng từ vận tải để đưa chi phí sang MM và phục vụ các bước chứng từ mua dịch vụ/kiểm tra hóa đơn theo tích hợp. [SAP Help — Freight Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/7eb8bdf270d84b16ab8a755d09b11e81.html?locale=en-US&state=PRODUCTION&version=2025.002)

Khi đổi carrier hoặc hủy sau khi đã settlement, cần kiểm tra cả nghĩa vụ chi phí và chứng từ sau. Đừng sửa delivery để giải quyết một invoice carrier mà không có quan hệ nghiệp vụ phù hợp.

## 16. Hồ sơ thiết kế và nghiệm thu tích hợp

### 16.1. Ma trận hành động cần bàn giao cho vận hành

| Hành động | Điều kiện cho phép | Điểm khởi tạo | Kết quả đích cần thấy | Người xử lý ngoại lệ |
| --- | --- | --- | --- | --- |
| Tạo/phân phối delivery | Đúng tính liên quan và dữ liệu chủ | Theo nguồn được thiết kế | Đối tượng kho/TM đúng tham chiếu | SD + tích hợp |
| Mở warehouse processing | Đúng kịch bản planning và quyền | Đối tượng được cấu hình | Kho thực thi được đúng nhu cầu | TM + EWM |
| Short pick/giao thiếu | Có kết quả thực và quyết định nghiệp vụ | Luồng kho/delivery hỗ trợ | Lượng cuối và nhu cầu còn lại đúng | Kho + shipping |
| HU/trọng lượng thay đổi | Đúng trạng thái được sửa | Packing/work center | Dữ liệu đích và nhãn cuối đúng | Kho + TM |
| Split | Đáp ứng điều kiện theo integration | Chức năng split của kịch bản | Không mất/trùng delivery, FU, công việc | SD + EWM + TM |
| GI | Đủ điều kiện và đúng hệ thống | Luồng GI chỉ định | Chứng từ xuất, giá trị, trạng thái đích | Kho + MM/FI |
| Reversal/cancel | Đã xác minh phụ thuộc và phạm vi | Luồng đảo/hủy hỗ trợ | Gốc/hủy và nhu cầu còn lại rõ | Các chủ nghiệp vụ liên quan |
| Retry message | Kết quả trước đã được xác minh | Công cụ xử lý lại hợp lệ | Không trùng và dữ liệu đúng | Tích hợp + chủ đối tượng |

Bảng cần điền bằng ứng dụng, vai trò và quy tắc thực tế trước khi đưa vào hướng dẫn vận hành. Không để các cụm “theo thiết kế” tồn tại như chỗ trống ở bản triển khai cuối.

### 16.2. Ma trận kiểm thử đề xuất

Đây là bộ ca để thiết kế kiểm thử trên môi trường phù hợp, không phải kết quả đã chạy SAP.

| Mã | Tình huống | Tiêu chí đạt |
| --- | --- | --- |
| T01 | Tạo delivery cho nguồn EWM | ODO hợp lệ, tham chiếu item và đơn vị đúng |
| T02 | Tạo delivery không liên quan WM | Không áp quy trình WT của nguồn EWM |
| T03 | LUồng TU-based, FO gửi sang EWM | Liên kết FO/TU và các delivery đúng |
| T04 | ASR không dùng TU | Giám sát theo FO và đối tượng ASR, không báo thiếu TU |
| T05 | Transport-driven còn chặn kho | Chỉ mở khi điều kiện và vai trò phù hợp |
| T06 | Warehouse-driven xử lý trước planning | HU/lượng cuối cập nhật theo điểm bàn giao đã chọn |
| T07 | Short pick 90/100 của ca A | Quyết định giao thiếu, công việc kho, LE và TM nhất quán |
| T08 | Lỗi đơn vị khiến TM giữ 100 | Sửa nguyên nhân và xử lý lại, TM nhận 90/198 đúng |
| T09 | Hai nguồn EWM/IM chung FO trong ca B | Mỗi nguồn có bằng chứng thực thi và GI riêng |
| T10 | Split 100 thành 60/40 | Tổng nhu cầu 100, quan hệ trước–sau rõ, không còn việc thừa |
| T11 | HU đổi tare nhưng lượng giữ nguyên | Trọng lượng, nhãn và đích nhận đúng phiên bản cuối |
| T12 | Intermediate update WMS chưa final GI | Không suy thành GI hoàn tất |
| T13 | Message bị gửi lại | Không tạo tác động nghiệp vụ trùng |
| T14 | Message cũ tới sau cập nhật mới | Kết quả cuối đúng theo quy tắc thứ tự của giao diện |
| T15 | GI nguồn thành công, cập nhật LE lỗi | Phân biệt kết quả nguồn với điểm bàn giao chưa xong |
| T16 | Hủy FO khi vẫn cần giao | Nhu cầu giao còn đúng, kế hoạch thay thế được kiểm soát |
| T17 | Hủy sau GI có chứng từ sau | Phạm vi và phụ thuộc được xử lý qua luồng hỗ trợ |
| T18 | PGI chung nhiều delivery rồi yêu cầu đảo một | Phát hiện phạm vi material document chung trước thao tác |
| T19 | Xe departure nhưng chưa có bằng chứng GI | Không dùng departure thay chứng từ xuất |
| T20 | Delivery hoàn tất nhưng chưa settlement | Không kết luận cước carrier đã được quyết toán |

### 16.3. Bằng chứng để đóng một lỗi

Hồ sơ nên gồm: mục tiêu nghiệp vụ, kiến trúc, khóa liên hệ, trạng thái từng đối tượng trước/sau, thời gian và múi giờ, message ID, thông báo gốc, dữ liệu đã sửa, kết quả xử lý lại và kiểm tra không trùng.

Một ảnh hàng đợi không lỗi chưa đủ đóng hồ sơ nếu FU/FO vẫn có lượng cũ. Một ảnh delivery GI complete cũng chưa đủ đóng lỗi vận tải nếu TM chưa nhận kết quả cần thiết.

## 17. Bài tập tự luyện

Làm phần đề trước khi xem đáp án. Các ca độc lập không cộng dồn số lượng hoặc giá trị.

1. Nêu ba miền nghiệp vụ trong bài và một quyết định chính của mỗi miền.

2. Vì sao không nên dùng cùng một số delivery làm khóa nối duy nhất giữa hai hệ thống?

3. FO đã được tạo có chứng minh kho đã pick xong không? Cần xem đối tượng và bằng chứng nào?

4. Trong TU-based integration, không thấy TU sau khi FO đã được phát thì cần kiểm tra gì? Vì sao cùng quan sát “không có TU” có thể bình thường trong ASR?

5. Trong ca A, ai chấp thuận giao 90 thay 100 và ai xác nhận lượng pick thực tế? Vì sao hai trách nhiệm cần tách?

6. Tính gross kế hoạch 100 EA của ca A và gross thực tế 90 EA. Vì sao chênh 21 kg không chỉ là khối lượng hàng?

7. Tại 08:31 ca A, EWM/LE có 90 còn TM 100 do lỗi mapping. Có nên sửa EWM về 100 không? Viết một câu mô tả lỗi đủ cụ thể để giao việc.

8. Sau khi thông điệp được xử lý lại thành công về kỹ thuật, cần xem thêm gì trước khi kết luận bàn giao sang TM hoàn tất?

9. Ca A GI 90 EA từ tồn 200, chi phí 120.000 VND/EA, không có nghiệp vụ khác. Tính tồn cuối, giá trị xuất và phần order còn chưa giao.

10. Ca B có D-B1 60 EA từ EWM và D-B2 40 EA từ IM trên cùng FO. Vì sao không tạo WT cho phần IM chỉ để hai phần có cùng loại bằng chứng?

11. Nêu khác biệt giữa transport-driven và warehouse-driven. Việc có TM được cài đặt đã đủ để gọi luồng là transport-driven chưa?

12. D-C ban đầu 100 được split thành các phần 60 và 40. Báo cáo cộng cả số trước split và hai số sau thành 200 sai ở đâu?

13. Phân biệt batch split, delivery split và đổi HU. Sự kiện nào tự chứng minh phát sinh một GI mới?

14. Trong ca A, pallet tare đổi từ 9 sang 12 kg, vẫn chín thùng chứa 90 EA. Tính gross mới và chỉ ra dữ liệu nào phải cập nhật ngoài lượng.

15. WMS gửi intermediate update đã pick 40/50 EA, chưa final GI. Vì sao không thể dùng thông điệp đó để kết luận đã GI 40?

16. Một request timeout được gửi lại bằng cách tạo delivery mới. Nêu rủi ro về quan hệ chứng từ và nhu cầu. Cần xác minh điều gì trước retry?

17. Hai cập nhật WMS lần lượt 40 rồi 50 EA, nhưng lần 40 xử lý lại sau lần 50. Tiêu chí kiểm thử quan trọng là gì?

18. Carrier hủy xe khi hàng đã pack 70 nhưng chưa GI. Hãy tách hướng xử lý nếu vẫn giao hàng và nếu khách hủy nhu cầu.

19. EWM đã GI nhiều delivery chung một material document. Người dùng muốn đảo riêng một delivery. Cần kiểm tra phạm vi nào trước khi cam kết?

20. Xe đã departure và FO có trạng thái hoàn tất. Nêu những bằng chứng cần kiểm tra riêng để kết luận GI, khách đã nhận hàng, billing và freight settlement.

## 18. Đáp án và cách tự đối chiếu

1. Delivery Management quản lý chứng từ và yêu cầu giao; kho quản lý thực thi trong kho; vận tải quản lý phương án di chuyển giữa địa điểm. Ví dụ lần lượt là chấp thuận lượng giao, xác nhận nguồn/bin và chọn carrier/lịch chuyến.

2. Số có thể khác nhau giữa hệ thống hoặc trùng ở hai logical system. Cần source system, external reference, item và quan hệ split/chứng từ liên quan, không chỉ một chuỗi số.

3. Không. Cần ODO/WT hoặc chứng từ thực thi của mô hình kho, lượng đã xác nhận và bằng chứng hàng thật. FO là kế hoạch/đối tượng vận tải, không thay xác nhận lấy hàng.

4. Với TU-based, kiểm tra FO có đủ điều kiện phát chưa, message, liên kết và mapping ở EWM. Với ASR, mô hình dựa trên FO và không dùng EWM TU, nên thiếu TU không phải tự động là lỗi.

5. Shipping cùng chủ SO-A chấp thuận giao thiếu và giữ 10 mở; kho xác nhận lượng thực tế và công việc. Kho không tự xóa nghĩa vụ còn lại, shipping không làm thay một xác nhận kho không đúng thực tế.

6. Kế hoạch: 100 × 2 + 10 × 1 + 9 = 219 kg. Thực tế: 90 × 2 + 9 × 1 + 9 = 198 kg. Chênh 21 gồm 20 kg hàng và 1 kg thùng.

7. Không sửa thực tế về kế hoạch cũ. Có thể ghi: “Cập nhật loading D-A/TU-A sang FO-A lỗi mapping đơn vị; EWM và LE đã có 90 EA, TM còn 100 EA tại 08:31.” Sau đó giữ khóa message và thông báo gốc.

8. Xem FU/FO đúng 90 EA, gross 198 kg, tham chiếu đúng, trạng thái cần thiết đúng; kiểm tra không có đối tượng hoặc nhu cầu trùng và các chi tiết HU/item không bị mất.

9. Tồn cuối 110 EA; giá trị xuất 10.800.000 VND; SO-A còn 10 EA chưa giao theo GI, giữ mở theo dữ kiện. Chưa có kết luận billing hoặc settlement.

10. Phần IM có quy trình thực thi phù hợp riêng. Tạo WT giả hoặc dùng công việc EWM cho nguồn không liên quan sẽ làm sai kiến trúc và bằng chứng. Cần kiểm chứng mỗi phần theo nguồn của nó.

11. Transport-driven đặt điều kiện planning trước khi mở kho theo thiết kế; warehouse-driven cho kho thực hiện trước hoặc song song và cập nhật dữ liệu cuối cho planning. Cài TM không tự xác định thứ tự.

12. Đã cộng cả lượng trước split và lượng thay thế sau split. Tổng nhu cầu sau split là 60 + 40 = 100 EA; giữ lịch sử và quan hệ nhưng không tính hai lần.

13. Batch split tách chi tiết lô, delivery split tách chứng từ/phần giao, đổi HU tách hoặc thay cấu trúc đóng gói. Không sự kiện nào trong ba sự kiện tự chứng minh GI mới; cần chứng từ goods movement.

14. Gross mới = 180 + 9 + 12 = 201 kg. Cần cập nhật HU/bao bì, tare, gross, nhãn và dữ liệu các bên nhận theo điểm bàn giao; lượng hàng vẫn 90 EA.

15. Intermediate update mô tả tiến độ, chưa có ý nghĩa final GI nếu hợp đồng giao diện không quy định như vậy. Phải xác định điểm khởi tạo GI và final confirmation trước khi ghi sổ hoặc kết luận.

16. Có thể nhân đôi nhu cầu, tạo đối tượng kho/TM mới trong khi request cũ đã áp dụng hoặc đang chờ. Trước retry phải xác định kết quả đích, khóa sự kiện, trạng thái thông điệp và cơ chế chống trùng được hỗ trợ.

17. Kiểm tra thứ tự và cách hệ thống xử lý bản cũ để kết quả cuối không bị hồi từ 50 về 40 ngoài quy tắc. “Cả hai message xanh” chưa đủ.

18. Nếu vẫn giao, thay/replan phương án vận tải và kiểm soát trạng thái kho; giữ nhu cầu hàng. Nếu khách hủy, xử lý quyết định order/delivery, công việc/HU kho và nhu cầu TM qua luồng hủy phù hợp. Không chỉ hủy FO.

19. Xác định material document chứa những delivery nào và điều kiện hủy. Trong phạm vi EWM post chung được tài liệu mô tả, hủy áp dụng cho toàn material document, không cam kết đảo riêng một delivery.

20. GI cần chứng từ xuất và trạng thái ghi nhận; khách nhận cần bằng chứng giao nhận theo quy trình; billing cần chứng từ hóa đơn và trạng thái sau; freight settlement cần chứng từ quyết toán và các chứng từ MM/FI liên quan. Departure/FO hoàn tất không thay cả bốn nhóm.

## 19. Tài liệu tham khảo

Chọn đúng release và kiểu tích hợp của môi trường khi áp dụng các nguồn này. Tài liệu external TM, TU-based, ASR và WMS bên thứ ba có phạm vi khác nhau.

1. [SAP Learning — Integrating Transportation and Warehouse Management, Warehouse Management](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-warehouse-management/integrating-transportation-and-warehouse-management_aa801def-6b0d-43cb-930a-5e0bf5625504).
2. [SAP Help — Outbound Delivery Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/0e6f4ddc5007423fb34d3bf189398031.html?locale=en-US&state=PRODUCTION&version=2025.002).
3. [SAP Help — Integration with Extended Warehouse Management](https://help.sap.com/docs/PRODUCT_ID/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/bd1fbe54f20dc40ae10000000a441470.html).
4. [SAP Help — Advanced Shipping and Receiving](https://help.sap.com/docs/PRODUCT_ID/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/65c4edc97c5c45048192fb079cfd87f0.html?locale=en-US).
5. [SAP Help — Delivery Updates](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/693aeda8a54147aa98026d269dbc8322.html?q=resource).
6. [SAP Help — Delayed Distribution to Decentralized WMS](https://help.sap.com/docs/SAP_ERP/b9f277e5ff1f439ca0de1d80158a961a/fc6cb6531de6b64ce10000000a174cb4.html?locale=en-US).
7. [SAP Help — Delivery-Based Transportation Requirement](https://help.sap.com/docs/PRODUCT_ID/54cf405c9d9e4c96bf091967ea29d6a7/4d3c4a444b9e4e89afbb88778661d019.html).
8. [SAP Help — Example Process: Delivery- and Order-Based Planning, Outbound](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/9e4c7843349e4fec94eace1636f70f10.html).
9. [SAP Help — Transport-Driven Execution](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f296651f454c4284ade361292c633d69/ae0ced8983174a4da82e7129eae9f065.html?locale=en-US&state=PRODUCTION&version=2022.001).
10. [SAP Help — Warehouse-Driven Scenario](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a%20/b5625b85db90419fb036adf06b25ddb6.html).
11. [SAP Learning — Executing the Shipping Process](https://learning.sap.com/courses/exploring-sap-s-4hana-sales-essentials/executing-the-shipping-process_e796d891-1485-4b97-874b-f4cbcbd9dbc9).
12. [SAP Help — Advanced Shipping and Receiving for Embedded EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/c34f79e13e0c4de7ae72d8741cb25384.html?locale=en-us).
13. [SAP Help — Batch Split, TM–EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/392db0527c609f11e10000000a441470.html?q=Date+).
14. [SAP Help — Delivery Split in ASR](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/baafa7fee1a04e7982333393316ab9d1.html?q=outbound+delivery).
15. [SAP Learning — Integrating Transportation and Warehouse Management, Transportation Management](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-transportation-management/integrating-transportation-and-warehouse-management_ab8470c7-8388-4059-b784-140688a44bf8).
16. [SAP Help — Update Delivery Before Goods Issue](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/00e5a9847beb42708fc8e28a8ec87401.html).
17. [SAP Help — Picking and Goods Issue in Third-Party WMS](https://help.sap.com/docs/s4hana-cloud-best-practices/retail-logistics-with-third-party-warehouse-management-69m-br/picking-and-goods-issue-in-third-party-wms?locale=en-US&state=PRODUCTION&version=2608).
18. [SAP Help — Update Outbound Delivery from WMS, Optional](https://help.sap.com/docs/s4hana-cloud-best-practices/logistics-with-third-party-warehouse-management-1zq-ae/update-outbound-delivery-from-wms-optional?locale=en-US&state=PRODUCTION&version=2608).
19. [SAP Help — EWM Operations Guide, Message Queue Monitoring](https://help.sap.com/doc/46c4636259b14bc493e3785b8318c9f7/9.5.0.2/en-US/EWM_950_Operations_Guide.pdf#page=16).
20. [SAP Help — Reversal of Goods Issue, EWM](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9832125c23154a179bfa1784cdc9577a/dc252be566274d87b0d9c75f3171a794.html).
21. [SAP Help — Goods Issue Reversal, LE-SHP](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/021cbf53d25ab64ce10000000a174cb4.html).
22. [SAP Help — Freight Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e3dc5400c1cc41d1bc0ae0e7fd9aa5a2/7eb8bdf270d84b16ab8a755d09b11e81.html?locale=en-US&state=PRODUCTION&version=2025.002).
