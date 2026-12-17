# Phân biệt stock transfer trong hoặc giữa các đơn vị tổ chức

## 1. Mục tiêu và cách tiếp cận

Khi kho nói “chuyển 30 thùng sang kho bên kia”, SAP Functional chưa đủ dữ liệu để chọn một giao dịch. “Kho bên kia” có thể là một bin trong cùng warehouse, một storage location khác của cùng plant, một plant khác hoặc một plant thuộc company code khác. Mỗi trường hợp có chuỗi chứng từ, kiểm soát và tác động kế toán khác nhau.

Bài này giúp người học phân loại yêu cầu chuyển tồn trước khi cấu hình hoặc nhập giao dịch. Trọng tâm là liên kết bốn lớp thông tin:

- Hàng thực tế đi từ đâu đến đâu.
- Đơn vị tổ chức và chủ thể kế toán của nguồn, đích.
- Quy trình một bước, hai bước hoặc Stock Transport Order.
- Số lượng, trạng thái tồn, giá trị và chứng từ phát sinh ở từng mốc.

Sau bài, bạn có thể:

1. Phân biệt stock transfer với transfer posting và di chuyển bin trong hệ thống kho.
2. Nhận diện chuyển storage location, chuyển plant và chuyển khác company code.
3. Chọn quy trình dựa trên thời gian vận chuyển, trách nhiệm nguồn/đích, nhu cầu lập kế hoạch và chứng từ giao hàng.
4. Đọc các movement type thường gặp mà không dùng mã giao dịch thay cho yêu cầu nghiệp vụ.
5. Giải thích stock in transfer, stock in transit và lượng còn chưa xuất trên STO.
6. Đối chiếu nguồn giảm, hàng đang đi và đích nhận để tránh ghi trùng hoặc bỏ sót.
7. Nhận biết khi nào phát sinh chứng từ kế toán, company code clearing hoặc billing/invoice.
8. Thiết kế ca thử và xử lý thiếu hàng, timeout, đảo chứng từ theo đúng chuỗi.
9. Phân biệt quy trình STO truyền thống với các chức năng valuated stock in transit và Advanced Intercompany Stock Transfer.

Bài sử dụng dữ liệu minh họa độc lập, không có bộ tình huống bắt buộc. Các mã tổ chức, vật tư, phiếu chuyển và tài khoản dưới đây được đặt cho học tập. Khi thực hành, ánh xạ sang mã thật của môi trường đào tạo và ghi số chứng từ do SAP cấp.

## 2. Stock transfer, transfer posting và di chuyển trong kho

### 2.1. Stock transfer là thay đổi điểm quản lý tồn

Stock transfer diễn tả việc chuyển vật tư từ điểm nguồn sang điểm đích, chẳng hạn từ storage location này sang storage location khác, hoặc từ plant này sang plant khác. Về luồng số lượng, luôn phải giải thích được phần giảm ở nguồn và phần tăng ở đích hoặc trạng thái trung gian.

Transfer posting thường chỉ việc thay đổi thuộc tính/quyền sử dụng của tồn, ví dụ từ quality inspection sang unrestricted-use, hoặc thay đổi một khóa tồn khác theo quy trình. Nó có thể đi kèm di chuyển vật lý hoặc chỉ thay trạng thái trong hệ thống. Không phải mọi transfer posting đều là chuyến xe chuyển hàng. Xem [SAP Help — Stock Transfer and Transfer Posting](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/9b64bd534f22b44ce10000000a174cb4.html).

Ví dụ phân loại:

| Yêu cầu thực tế | Cần phân tích là gì? |
|---|---|
| Dời một pallet từ bin A sang bin B, vẫn cùng plant/storage location và khóa tồn | Di chuyển nội bộ kho theo WM/EWM đang dùng |
| Chuyển 30 EA từ S001 sang S002 của cùng plant | Stock transfer cấp storage location |
| Chuyển 30 EA từ plant P951 sang P952 | Stock transfer cấp plant; kiểm tra vùng định giá và company code |
| Chuyển từ quality inspection sang unrestricted-use, không đổi vị trí | Transfer posting trạng thái tồn |
| Chuyển giữa hai plant thuộc hai company code | Chuyển liên company code; chọn quy trình kế toán/thương mại phù hợp |
| Nhận hàng mua ngoài vào kho | Goods receipt mua ngoài; không tự gọi là stock transfer chỉ vì tăng tồn |
| Gửi hàng cho khách độc lập | Quy trình bán/giao hàng, không mặc nhiên là chuyển tồn nội bộ |

Không chọn movement type vì nó “làm giảm kho nguồn”. Một lần xuất tiêu hao hoặc scrap cũng giảm nguồn nhưng không tạo đúng phần tồn đích của một yêu cầu chuyển.

### 2.2. Tách ba mốc thường bị đồng nhất

Một chuyến chuyển có thể có:

1. **Mốc vật lý:** hàng rời kho, đến cổng, được dỡ hoặc putaway.
2. **Mốc hệ thống:** GI/GR hoặc transfer posting được hạch toán.
3. **Mốc quyền sở hữu/kiểm soát và kế toán:** theo thiết kế áp dụng cho quy trình đó.

Ba mốc có thể trùng trong quy trình đơn giản, nhưng không được mặc định luôn trùng. Khi hàng đang đi giữa hai plant, hệ thống có thể đã cập nhật giá trị cho bên nhận trong một mô hình cụ thể dù hàng chưa có ở bin nhận. Với Advanced Intercompany, có thể có các mốc transfer of control riêng.

Một email “đã chuyển” không đủ xác nhận GR. Một warehouse task hoàn tất cũng cần được đặt trong đúng luồng tích hợp để biết chứng từ MM đã được post hay chưa.

### 2.3. Không dùng chỉnh tồn để thay quy trình chuyển

Nếu cần chuyển 30 EA, không ghi một adjustment âm ở nguồn và một adjustment dương không tham chiếu ở đích chỉ để tổng lượng khớp. Cách đó làm mất quan hệ chuyến chuyển, gây khó theo dõi đang đi, giá trị và trách nhiệm xác nhận.

Chỉ dùng điều chỉnh tồn khi đó thật sự là nghiệp vụ điều chỉnh đã được xác minh/phê duyệt. Nếu chuyến chuyển có thiếu hàng, phải phân tích phần còn lại và quyết định xử lý theo quy trình, không tạo nhận đủ để dọn số đang đi.

## 3. Bản đồ tổ chức trước khi chọn quy trình

### 3.1. Những cấp tổ chức cần đọc

| Cấp/đối tượng | Câu hỏi cần trả lời |
|---|---|
| Company code | Nguồn và đích có hạch toán trong cùng đơn vị kế toán không? |
| Plant | Có chuyển quyền quản lý tồn từ plant này sang plant khác không? |
| Storage location | Lượng tồn ở cấp kho con nào giảm và tăng? |
| Warehouse number/bin/HU | Thao tác kho chi tiết và nhiệm vụ vật lý nào phải hoàn tất? |
| Valuation area | Giá trị vật tư được quản lý riêng ở cấp nào? |
| Valuation type nếu có | Có thay đổi phân đoạn split valuation không? |
| Purchasing organization | Tổ chức nào lập và quản lý STO nếu dùng? |
| Sales/shipping organization | Có dùng delivery, shipping point và intercompany billing không? |
| Material/batch/serial/special stock | Đúng hàng và đúng khóa tồn nào được chuyển? |

Không suy ra storage location là một valuation area. Không dùng cùng tên “Kho Bắc” để kết luận hai hệ thống đang nói về cùng plant. Cần bảng ánh xạ mã nguồn, đích và cấu hình tổ chức.

SAP phân biệt chuyển ở cấp storage location trong plant, giữa plant và giữa company code. Khi hai plant thuộc các vùng định giá khác nhau, stock transfer có tác động giá trị và kế toán ngoài số lượng. Xem [SAP Help — Transfer Postings and Stock Transfers: Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9e64bd534f22b44ce10000000a174cb4.html).

### 3.2. Bảng ánh xạ tối thiểu

| Nội dung | Nguồn | Đích |
|---|---|---|
| Company code | Điền mã thực | Điền mã thực |
| Plant | Điền mã thực | Điền mã thực |
| Storage location | Điền mã thực | Điền mã thực |
| Warehouse/bin khi áp dụng | Điền | Điền |
| Valuation area | Điền sau xác nhận | Điền sau xác nhận |
| Material/product | Điền | Xác nhận đã mở rộng |
| Base unit | Điền | Xác nhận tương thích |
| Batch/serial/type/special stock | Điền đúng khóa | Điền đúng điều kiện nhận |
| Price control và giá/price unit | Đọc trước giao dịch | Đọc trước giao dịch |
| Tài khoản/nhóm định giá liên quan | Theo mapping | Theo mapping |
| Vai trò người thực hiện | Xuất/chuyển | Nhận/xác nhận |

Bảng này phải được hoàn thành trước khi tạo chứng từ thử. Nếu chưa xác định company code của plant đích, chưa thể kết luận đây là chuyển nội bộ cùng công ty hay luồng liên công ty có hóa đơn.

### 3.3. Một tên công ty không đủ xác định cùng company code

Hai plant cùng thuộc một tập đoàn có thể ở hai company code khác nhau. Hai company code khác nhau cũng không tự chứng minh phải dùng đúng một quy trình intercompany billing trong mọi cấu hình.

Cần xác nhận:

- Cấu trúc pháp nhân/kế toán được mô hình hóa thế nào trong hệ thống.
- Quy trình được doanh nghiệp phê duyệt cho luồng đó.
- Có yêu cầu lập hóa đơn, định giá thương mại và đối chiếu công nợ hay chỉ company code clearing.
- Sản phẩm/release và quy trình stock transfer nào được hỗ trợ, đã cấu hình.

Bài chỉ giải thích các lựa chọn kỹ thuật và bằng chứng cần kiểm tra. Các yêu cầu thuế, hóa đơn pháp lý và điều kiện thương mại phải được chủ quy trình xác nhận cho trường hợp thật; không suy ra từ riêng mã movement type.

## 4. Chọn một bước, hai bước hay STO

### 4.1. Ba quyết định độc lập

Phải trả lời riêng:

1. **Chuyển qua ranh giới nào?** Bin, storage location, plant hay company code.
2. **Có cần hai mốc xuất–nhận riêng không?** Một bước hay hai bước.
3. **Có cần đơn vận chuyển nội bộ và shipping/billing không?** Direct transfer posting hoặc STO với biến thể phù hợp.

STO không phải tên khác của “hai bước” trong mọi trường hợp. Một số STO có delivery hỗ trợ thiết kế một bước; STO không delivery trong quy trình được tài liệu SAP mô tả là hai bước. Ngược lại, direct transfer posting cũng có thể hai bước mà không có STO.

### 4.2. Khi nào một bước phù hợp?

Một bước cập nhật nguồn và đích trong cùng lần hạch toán. Nó phù hợp khi nghiệp vụ cho phép xác nhận chuyển và nhận đồng thời, thông tin hai đầu chính xác và không cần một khoảng tồn đang đi riêng để quản lý chuyến.

Ưu điểm là ít thao tác. Hạn chế là không thể dùng trạng thái trung gian của một quy trình hai bước để theo dõi hàng trong thời gian vận chuyển. Nếu hàng còn trên xe nhưng đích đã có unrestricted-use vì post một bước, cần đánh giá quy trình đó có phản ánh đúng nhu cầu kiểm soát không.

Không chọn một bước chỉ vì thiếu người nhận hoặc muốn bỏ qua xác nhận đích. Quyền hạch toán cho cả hai đầu và trách nhiệm xác nhận phải phù hợp thiết kế.

### 4.3. Khi nào hai bước phù hợp?

Hai bước tách việc rời nguồn và việc nhận vào đích. Sau xuất, phần đang chuyển cần được theo dõi theo loại tồn và chứng từ của quy trình; khi nhận, lượng đó giảm và tồn dùng được ở đích tăng.

Hai bước hữu ích khi:

- Hai bên có trách nhiệm và người dùng riêng.
- Có thời gian vận chuyển đáng kể.
- Có thể nhận từng phần.
- Cần theo dõi chậm nhận, thiếu hoặc hư hỏng trong chuyến.
- Cần chốt số đang đi tại ngày/kỳ đối chiếu.

Hai bước không có nghĩa luôn phải có một hóa đơn. Cũng không có nghĩa hàng ở trạng thái đang chuyển đã sẵn dùng ở đích.

### 4.4. Khi nào cần STO?

STO phù hợp khi cần một chứng từ nhu cầu/cấp hàng giữa plant để lập kế hoạch, có ngày giao và lịch sử xuất–nhận, hoặc kết nối Shipping và các bước liên quan.

Cần cân nhắc STO khi có:

- Nhu cầu nhận tại plant đích cần được lập kế hoạch.
- Phân phối nhiều đợt, nhiều lịch giao.
- Theo dõi lượng chưa xuất, đã xuất chưa nhận và đã nhận theo dòng.
- Delivery, picking, packing hoặc chứng từ vận chuyển.
- Chi phí giao hàng cần được quản lý theo thiết kế.
- Intercompany billing/invoice trong luồng được phê duyệt.

Không dùng sự tồn tại của STO để kết luận hàng đã xuất. Đơn đang mở là kế hoạch/nhu cầu, chưa phải stock in transit.

### 4.5. Bảng lựa chọn theo yêu cầu

| Yêu cầu | Lựa chọn cần đánh giá | Điểm không được bỏ sót |
|---|---|---|
| Chuyển nhanh S001→S002 cùng plant, xác nhận hai đầu đồng thời | Direct một bước | Đúng kho nguồn/đích và không đổi khóa định giá ngoài dự kiến |
| Chuyển S001→S002, hai người xác nhận và có hàng đang đi | Direct hai bước | Stock in transfer cấp storage location |
| Chuyển giữa plant, không cần đơn/shipping | Direct một hoặc hai bước | Ranh giới valuation area và quyền ở hai plant |
| Chuyển giữa plant cần kế hoạch/lịch sử PO | STO không delivery hoặc có delivery | Đúng luồng GI/GR tham chiếu |
| Cần picking/packing/shipping | STO có delivery | Dữ liệu shipping và trạng thái warehouse |
| Khác company code, quy trình được duyệt dùng clearing | Biến thể hỗ trợ company code clearing | Bút toán cân ở từng company code |
| Khác company code, cần bán/mua nội bộ | STO có billing/invoice theo mô hình | Giá nội bộ, GI/GR, billing, IV và công nợ |
| Cần theo dõi transfer of control chi tiết | Chức năng SIT/Advanced phù hợp đã được triển khai | Không áp kết quả luồng truyền thống máy móc |

Nếu hai lựa chọn đều được hỗ trợ, chọn theo yêu cầu vận hành và kiểm soát của doanh nghiệp. Không coi ít chứng từ hơn luôn là tốt hơn hoặc nhiều chứng từ hơn luôn kiểm soát đúng hơn.

## 5. Movement type thường gặp và giới hạn áp dụng

### 5.1. Đọc mã cùng quy trình

Bảng sau là bản đồ tham khảo cho các quy trình MM-IM/STO thường gặp với tồn thông thường. Mã thực, biến thể special stock, khả năng ứng dụng và cấu hình phải được xác nhận theo release. Không dùng bảng như lệnh thực thi cho mọi stock type.

| Phạm vi/quy trình thường gặp | Bước nguồn | Bước đích | Tham chiếu chính |
|---|---|---|---|
| Storage location→storage location cùng plant, một bước | 311 | Cùng lần post | Direct transfer posting |
| Storage location→storage location cùng plant, hai bước | 313 | 315 | Lượng stock in transfer và chứng từ liên quan |
| Plant→plant, direct một bước | 301 | Cùng lần post | Direct transfer posting |
| Plant→plant, direct hai bước | 303 | 305 | Stock in transfer |
| STO không delivery, quy trình thông thường | 351 | 101 | STO |
| STO có delivery, cùng company code, hai bước thông thường | 641 qua delivery | 101 | STO/delivery |
| STO truyền thống có delivery và billing, khác company code | 643 qua delivery | 101 | STO/delivery/billing/IV |
| Các biến thể một bước có delivery | Có thể dùng 647 hoặc 645 theo luồng hỗ trợ | Cập nhật theo thiết kế một bước | Phải xác nhận đúng biến thể và release |

SAP công bố bảng so sánh các thủ tục direct/STO và các mã plant-to-plant 301,303/305,351/101,641/101,643/101 cùng các biến thể một bước có delivery trong tài liệu ERP. Dùng nó để nhận biết họ quy trình, rồi tra tài liệu đúng môi trường S/4HANA hoặc ECC trước khi chạy. Xem [SAP Help — Stock Transfer Using a Stock Transport Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html).

Các thao tác storage location 311,313 và315 cũng được mô tả trong tài liệu SAP về quản lý tồn/phân quyền ứng dụng. Lựa chọn thao tác trên app có thể dẫn đến movement type do hệ thống xác định; cần kiểm tra kết quả thực thay vì đoán từ tên nút. Tham khảo [SAP Help — How to Manage Authorizations for Movement Types](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/c9d9e2576941bf12e10000000a4450e5.html).

### 5.2. Không thay mã để vượt một lỗi dữ liệu

Nếu STO đã cấu hình đi qua delivery mà tạo delivery báo thiếu shipping data, không tự chuyển sang301 để hoàn thành số lượng. Cách đó có thể bỏ qua đơn, picking, vận chuyển và kiểm soát hóa đơn đã được thiết kế.

Nếu direct303/305 không phù hợp với vật tư split valuation tại đích trong phạm vi tài liệu, không sửa valuation type hoặc bỏ split chỉ để nhập được. Chọn thủ tục được hỗ trợ và chuẩn bị dữ liệu đúng.

Nếu ứng dụng không cho chọn một movement type, kiểm tra phạm vi app, quyền, stock type, special stock và cấu hình. Không dùng tài khoản có quyền rộng để thực hiện một luồng khác rồi kết luận kiểm thử thành công.

### 5.3. Mã đảo không phải quy trình trả hàng

Một reversal hủy tác động của chứng từ sai hoặc giao dịch cần đảo theo chức năng được hỗ trợ. Một returns stock transfer phản ánh hàng được gửi trả như một luồng nghiệp vụ có thể có đơn, delivery và hóa đơn/credit riêng.

Không áp một quy tắc số học “movement type cộng1” cho mọi trường hợp. Chọn chức năng đảo đúng chứng từ nguồn, đọc hậu quả và các chứng từ phụ thuộc. Nếu hàng đã nhận, đã xuất dùng hoặc đã billing, cần đánh giá chuỗi phụ thuộc trước khi đảo bước xuất đầu tiên.

Bài không yêu cầu học thuộc toàn bộ cặp đảo. Điều cần chứng minh là số lượng, trạng thái và giá trị được khôi phục đúng, có liên kết đến chứng từ gốc và có lý do được ghi nhận.

## 6. Chuyển storage location trong cùng plant

### 6.1. Tác động thông thường

Trong ca thông thường, cùng material, cùng plant/vùng định giá, không đổi valuation type và không có đặc thù khác, chuyển storage location làm đổi phân bố lượng trong plant; tổng lượng và tổng giá trị của plant không đổi chỉ vì thao tác chuyển.

SAP mô tả luồng storage location trong cùng plant thường được post không giá trị; khi split valuation có thay valuation type, có thể phát sinh chứng từ kế toán. Vì vậy, câu “chuyển cùng plant không bao giờ có FI” là quá rộng. Xem [SAP Help — Stock Transfers From Storage Location to Storage Location](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/a464bd534f22b44ce10000000a174cb4.html).

Cần kiểm tra stock type và special stock nguồn/đích. Không dùng311 của tồn thông thường như cách giải phóng hàng đang bị chất lượng giữ, thay chủ sở hữu hoặc nhận hàng mua ngoài.

### 6.2. Ví dụ một bước

Dữ liệu ca A:

- Company code C951.
- Plant/vùng định giá P951.
- Material CHUYEN-01, EA.
- S001 nguồn100 EA, S002 đích10 EA.
- Tổng plant110 EA, tổng giá trị11.000.000 VND.
- Giả định giá100.000/EA, không split/special stock, không giao dịch khác.
- Chuyển30 EA S001→S002 trong một bước.

| Mốc | S001 | S002 | Đang chuyển riêng | Tổng lượng plant | Giá trị plant |
|---|---:|---:|---:|---:|---:|
| Trước | 100 | 10 | 0 | 110 | 11.000.000 |
| Sau post một bước | 70 | 40 | 0 | 110 | 11.000.000 |

Có chứng từ vật tư phản ánh nguồn/đích theo cấu trúc của hệ thống. Trong điều kiện ca này, không kỳ vọng một bút toán mua ngoài hoặc AP. Không tạo GR101 thêm30 để “xác nhận đã nhận” sau khi transfer một bước đã làm S002 tăng30; làm vậy có thể tạo lượng trùng và sai quy trình.

Thực hiện vật lý vẫn phải được xác nhận theo quy trình kho. Một bước trong MM không thay mọi hoạt động nhặt, chuyển pallet hoặc xác nhận vị trí nếu hệ thống kho đang quản lý chúng.

### 6.3. Ví dụ hai bước

Khởi động lại đúng dữ liệu ca A, không nối tiếp số sau một bước. Bước đầu chuyển30 bằng quy trình hai bước.

| Mốc | Nguồn S001 dùng được | Đích S002 dùng được | Stock in transfer | Tổng plant |
|---|---:|---:|---:|---:|
| Ban đầu | 100 | 10 | 0 | 110 |
| Sau xuất/chuyển bước1,30 | 70 | 10 | 30 | 110 |
| Nhận đợt1,20 | 70 | 30 | 10 | 110 |
| Nhận đợt2,10 | 70 | 40 | 0 | 110 |

Stock in transfer không phải lượng dùng được ở đích. Tổng plant đã có phần này trong cơ sở theo dõi phù hợp; không cộng thêm lần nữa lên tổng110.

Tổng giá trị ca vẫn11.000.000 theo giả định. Nếu báo cáo chỉ hiển thị unrestricted ở S001/S002 sau bước1, nó có thể cho tổng80 EA; phần30 còn lại cần tìm ở trạng thái đang chuyển, không kết luận mất hàng.

### 6.4. Điều kiện nghiệm thu ca storage location

- Nguồn và đích cùng plant thực, không chỉ cùng tên.
- Lượng giảm/tăng đúng30 và đúng EA.
- Batch/serial/HU giữ đúng quan hệ nếu có.
- Không nhầm kho nguồn/đích.
- Một bước không để lại lượng đang chuyển ngoài dự kiến.
- Hai bước thể hiện đủ30→10→0 khi nhận20 rồi10.
- Tổng lượng plant được bảo toàn trong ca không thiếu/điều chỉnh.
- Giá trị plant không đổi theo giả định đã nêu.
- Không xuất hiện AP/AR hoặc bút toán ngoài quy trình chưa giải thích.
- Hệ thống kho và MM đã đồng bộ ở mốc kết luận.

Nếu có thay valuation type, stock owner hoặc trạng thái khác, lập ca riêng với kỳ vọng tương ứng. Không gộp vào ca thông thường rồi dùng tiêu chí “không FI” để kết luận sai.

## 7. Chuyển giữa plant trong cùng company code

### 7.1. Khác plant có thể là khác vùng định giá

Đổi plant không chỉ là đổi tên vị trí. Nó có thể thay phạm vi lập kế hoạch, dữ liệu vật tư, tồn và định giá.

Khi hai plant thuộc vùng định giá khác nhau, SAP mô tả giao dịch có cập nhật giá trị/tài khoản và tạo chứng từ kế toán. Quyền thực hiện một bước cũng phải phù hợp ở cả hai plant. Tài liệu còn nêu hạn chế của direct hai bước đối với split valuation tại đích trong thủ tục được mô tả. Xem [SAP Help — Stock Transfer From Plant to Plant](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/b664bd534f22b44ce10000000a174cb4.html).

Do đó, cần đọc valuation area, class, S/V, giá/price unit của cả hai đầu. Cùng company code không đủ kết luận chuyển không giá trị.

### 7.2. Ca B: một bước giữa hai plant dùng V

Dữ liệu ca B độc lập:

| Trường | Nguồn P951 | Đích P952 |
|---|---|---|
| Company code | C951 | C951 |
| Vùng định giá | P951 | P952 |
| Material | CHUYEN-01 | CHUYEN-01 đã mở rộng |
| Price control | V | V |
| Tồn trước | 100 EA | 10 EA |
| Giá trị trước | 10.000.000 | 1.200.000 |
| MAP trước | 100.000/EA | 120.000/EA |
| Chuyển | Giảm30 EA | Tăng30 EA |

Giả định thủ tục chuyển định giá theo nguồn100.000/EA, không chi phí phụ, cùng currency, không ML closing/revaluation xen giữa. Giá trị chuyển là30 ×100.000 =3.000.000.

Sau chuyển:

- Nguồn70 EA, giá trị7.000.000, MAP100.000/EA.
- Đích40 EA, giá trị1.200.000 +3.000.000 =4.200.000.
- MAP đích4.200.000/40 =105.000/EA.
- Tổng hai plant110 EA,11.200.000 như trước.
- Không phát sinh AP/AR do mua bán nội bộ trong ca direct cùng company code này.

Đối ứng giải thích là giảm tồn nguồn và tăng tồn đích3.000.000 theo mapping thật. Nếu hai plant dùng cùng tài khoản G/L, không vì tổng G/L ròng0 mà kết luận không có chứng từ hoặc không có giá trị. Cần đọc các dòng và chiều tổ chức liên quan.

### 7.3. Ca B hai bước: giá trị và lượng dùng được khác mốc

Dùng bộ dữ liệu đầu ca B. Sau bước xuất30, lượng nguồn dùng được giảm, nhưng đích chưa có thêm30 unrestricted. Phải theo dõi phần stock in transfer.

| Mốc | Nguồn dùng được | Đích dùng được | Stock in transfer đến P952 | Tổng lượng |
|---|---:|---:|---:|---:|
| Trước | 100 | 10 | 0 | 110 |
| Sau bước xuất30 | 70 | 10 | 30 | 110 |
| Đích nhận20 | 70 | 30 | 10 | 110 |
| Đích nhận10 | 70 | 40 | 0 | 110 |

Trong thủ tục chuẩn giả định của ca, tác động chuyển giá trị được ghi ở bước xuất; phần đang chuyển thuộc cơ sở định giá của bên nhận theo mô hình đó. Việc nhận/putaway sau làm đổi trạng thái lượng sang dùng được, không phải một lần mua mới thêm3.000.000.

Bởi vậy, ngay sau xuất có thể thấy giá trị đã chuyển mà lượng on-hand tại đích chưa tăng. Đọc tổng valued stock và phần đang chuyển để giải thích, không so giá trị của cả plant với riêng số unrestricted ở một storage location.

### 7.4. Nếu đích dùng S

Giữ nguyên giá trị chuyển theo nguồn nhưng đích dùng giá chuẩn khác có thể làm xuất hiện chênh lệch theo quy tắc định giá. Ví dụ một ca riêng có nguồn100.000/EA, đích chuẩn120.000/EA và chuyển30:

- Giá trị lấy từ nguồn trong giả định:3.000.000.
- Giá trị tồn nhận theo chuẩn đích:3.600.000.
- Khoảng600.000 cần được giải thích bởi đối ứng chênh lệch theo cấu hình/chứng từ.

Không tự kết luận600.000 là doanh thu hoặc lợi nhuận mua bán trong một direct transfer cùng company code. Không đổi lớp định giá để ép hai mức giá giống nhau. Kiểm tra S/V, currency, price unit và logic của thủ tục thực tế.

Đây là ví dụ phân tích nguyên nhân, không hướng dẫn cấu hình giá của đích. Khi kiểm thử, tính kỳ vọng từ dữ liệu hiện hữu và chứng từ do hệ thống tạo.

### 7.5. Dữ liệu ở đích phải sẵn sàng

Cùng mã material tồn tại tại nguồn chưa đủ chứng minh đích đã có đầy đủ:

- Dữ liệu plant và accounting/valuation.
- Đơn vị cơ sở và quy đổi.
- Valuation class và tài khoản.
- Price control và giá cần thiết.
- Batch/serial và điều kiện shelf life nếu áp dụng.
- Kho nhận và khả năng nhận stock type tương ứng.
- Dữ liệu warehouse/EWM cho putaway.
- Quyền người nhận.

Nếu nhận lỗi, sửa điều kiện đúng nguồn. Không dùng một material khác ở đích chỉ vì material gốc chưa được mở rộng; đó có thể trở thành transfer material-to-material hoặc một nghiệp vụ khác.

## 8. Chuyển giữa company code hoặc bằng Stock Transport Order

### 8.1. Khi khác company code

Hai plant thuộc hai company code là hai đơn vị kế toán độc lập. Không dùng ca direct cùng company code để đại diện cho luồng này.

Có thể có các lựa chọn, tùy thiết kế và sản phẩm:

- Direct plant-to-plant một hoặc hai bước với company code clearing.
- STO không delivery, theo dõi stock in transit.
- STO có delivery qua Shipping.
- STO có delivery và billing/invoice, trong đó bên giao và bên nhận có các chứng từ nội bộ tương ứng.
- Advanced Intercompany Stock Transfer với transfer of control, valuated stock in transit và quy trình invoice liên công ty nếu đã triển khai.

SAP mô tả direct chuyển giữa các plant khác company code tạo chứng từ kế toán và đối ứng company code clearing. STO có delivery và billing khác với STO định giá theo giá nguồn: giá có thể được xác định theo điều kiện giữa hai plant và tạo các chứng từ GI, GR, billing, IV theo luồng. Xem [SAP Help — Stock Transfer Procedure for Cross-Company-Code Stock Transfer](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/9993b853dcfcb44ce10000000a174cb4.html).

Không gọi company code clearing là phải trả nhà cung cấp. Đây là đối ứng nội bộ của chuyển tài sản giữa hai sổ kế toán; billing/invoice có thể tạo khoản phải thu/phải trả nội bộ trong một biến thể khác.

### 8.2. Ca C: direct một bước khác company code

Dữ liệu độc lập:

| Trường | Nguồn P951 | Đích P961 |
|---|---|---|
| Company code | C951 | C961 |
| Lượng trước | 100 EA | 0 EA |
| Giá trị nguồn | 10.000.000 | 0 |
| Giá nguồn | 100.000/EA | Theo quy tắc đích |
| Chuyển | 30 EA | Nhận30 EA |
| Giả định | Direct one-step, company code clearing, không billing | |

Kỳ vọng định lượng ở mức vật tư:

- P951 giảm30 EA và giảm giá trị nguồn tương ứng3.000.000.
- P961 tăng30 EA theo quy tắc định giá được hỗ trợ cho direct transfer.
- Có chứng từ kế toán ở các company code liên quan, và một hoặc nhiều dòng company code clearing theo cấu hình.
- Không có vendor invoice chỉ vì hai company code khác nhau trong ca này.
- Phải đối chiếu từng company code, currency và ledger; tổng quy đổi toàn tập đoàn có thể cần tỷ giá/loại tiền khác.

Không tự điền giá đích bằng giá nguồn nếu quy trình thực tế có điều kiện định giá khác. Nếu ca direct không hỗ trợ dữ liệu đích đang dùng, chuyển sang thiết kế STO phù hợp; không sửa chứng từ sau khi post.

### 8.3. STO không delivery

STO không delivery dùng Purchasing ở plant nhận và Inventory Management ở plant giao. Theo tài liệu SAP, quy trình này là hai bước: xuất bằng 351 đưa lượng vào stock in transit của plant nhận, rồi GR101 đưa lượng vào unrestricted-use ở plant nhận. Giá trị transfer được định giá theo giá của plant cung ứng trong mô hình chuẩn được mô tả.

Trình tự:

1. Plant nhận tạo STO với supplying plant và material, lượng, ngày giao.
2. Plant giao kiểm tra tồn và hạch toán GI.
3. Theo dõi lượng đang đi ở receiving plant; không cho sử dụng như unrestricted.
4. Khi hàng đến, plant nhận post GR tham chiếu STO.
5. Đối chiếu PO history, stock overview, material docs và FI docs.

Đơn STO mở không phải lượng đã xuất. GI351 thành công mới tạo trạng thái đang đi theo luồng này. GR101 không phải mua hàng từ vendor bên ngoài; nó hoàn tất chuyển nội bộ.

### 8.4. STO có delivery qua Shipping

STO có delivery thêm các bước delivery, picking/packing và GI qua Shipping. SAP mô tả luồng cùng company code thường dùng 641 khi GI qua delivery và 101 khi GR; biến thể một bước có thể có 647 theo cấu hình.

Điều kiện phải kiểm tra trước khi tạo:

- Document type STO có delivery type.
- Customer/plant receiving đã được duy trì nếu luồng yêu cầu.
- Shipping point determination.
- Material có dữ liệu shipping.
- Output/inbound delivery và tích hợp kho đã cấu hình.
- Người dùng có quyền tạo/đổi delivery, picking và post GI.
- Thời điểm GI và GR có thể nhận từng phần hay không.

Nếu thiếu shipping data, hệ thống có thể cảnh báo hoặc lỗi tùy cấu hình. Không hạ quy trình thành direct transfer chỉ để bỏ qua lỗi đó; hãy xác định delivery có thật sự nằm trong yêu cầu và sửa dữ liệu/config đúng phạm vi. Xem [SAP Help — Stock Transfer Using Stock Transport Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c5e66d2df826499d9b8c76b8355601c3/f060b6531de6b64ce10000000a174cb4.html).

### 8.5. STO có delivery và billing/invoice

Luồng có billing/invoice chỉ áp dụng cho trường hợp được hỗ trợ giữa các company code khác nhau trong tài liệu SAP. Giá transfer được xác định theo điều kiện/plant thay vì chỉ theo valuation price của plant giao. Chứng từ có thể gồm:

- STO và delivery.
- GI nguồn.
- Billing nội bộ.
- GR đích.
- Supplier invoice/intercompany invoice.
- Các chứng từ kế toán liên quan ở cả hai company code.

Không cộng giá PO, giá billing và giá invoice như ba lần tăng tài sản. Cần xác định chứng từ nào tạo doanh thu nội bộ, chứng từ nào tạo công nợ nội bộ và chứng từ nào chỉ chuyển hàng.

Tách các đối chiếu:

1. Số lượng: GI nguồn = lượng delivery, GR đích = lượng nhận theo dung sai.
2. Giá trị nguồn: stock giảm theo valuation của nguồn.
3. Giá nội bộ/billing: theo điều kiện thương mại nội bộ.
4. Công nợ: chỉ xuất hiện khi luồng billing/IV tạo nó.
5. Hàng đang đi: theo stock in transit hoặc stock in transit CC của quy trình.
6. Thuế/điều kiện pháp lý: theo quy trình intercompany được phê duyệt.

### 8.6. Advanced Intercompany Stock Transfer

Advanced Intercompany Stock Transfer là quy trình giữa plant thuộc company code khác, có processing purchase order, delivery, billing, invoice verification và goods movements. Nó dùng Monitor Value Chains và có các mốc transfer of control theo thiết kế. SAP mô tả goods issue/receipt giữa SIT của bên giao và bên nhận để ghi nhận chuyển kiểm soát, sau đó GR từ valuated stock in transit sang unrestricted ở bên nhận. Xem [SAP Help — Advanced Intercompany Stock Transfer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/136b810e1bf44faa991bd6b7bae14c50.html).

Không mở rộng ca direct hoặc STO truyền thống thành advanced process nếu môi trường chưa bật và cấu hình. Tài liệu SAP nêu default của chức năng này có thể là disabled; cần setup riêng. Xem [SAP Help — Setting Up Advanced Intercompany Stock Transfer](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/b6d480858e9042d2a2493c447637b2c6.html).

Khi phân tích, ghi:

- Planned và actual transfer of control date/time.
- GI, SIT giữa bên giao và bên nhận.
- GR vào unrestricted ở bên nhận.
- Billing và intercompany invoice.
- Vai trò TM/EWM nếu có.
- Currency, valuation và company code từng chứng từ.

Không dùng kết quả “hàng đã rời plant” để kết luận đã chuyển quyền kiểm soát nếu quy trình advanced yêu cầu mốc khác.

## 9. Stock in transfer, stock in transit và valuated stock in transit

### 9.1. Ba thuật ngữ

| Thuật ngữ | Ngữ cảnh thường gặp | Ý nghĩa |
|---|---|---|
| Stock in transfer | Direct two-step giữa storage location/plant | Đã rút ở nguồn, chưa đặt unrestricted ở đích |
| Stock in transit | STO, đặc biệt intra-company STO | Lượng đang đi được theo dõi trên receiving plant |
| Valuated stock in transit | Quy trình giữ cả lượng và giá trị trong transit | Phục vụ minh bạch quyền/giá trị theo thiết kế |
| Stock in transit CC | Một số luồng intercompany/billing | Trạng thái động cho hàng giữa company code |

SAP mô tả stock in transfer cấp plant/storage location và stock in transit của STO bằng các trường/báo cáo riêng; không cộng hai loại này vào nhau. Xem [SAP Help — Stock in Transfer x Stock in Transit](https://help.sap.com/docs/nullSUPPORT_CONTENT/erpscm/3362168094.html).

### 9.2. Kiểm tra lượng đang đi

Khi báo cáo “nguồn đã giảm nhưng đích chưa tăng”, kiểm tra theo thứ tự:

1. GI hoặc bước xuất nguồn có post thành công không?
2. Luồng là direct hai bước hay STO?
3. Lượng đang đi nằm ở cấp storage location, plant hay STO?
4. Có GR một phần chưa, có lượng còn lại đúng không?
5. Có reversal, return hoặc adjustment nào không?
6. Delivery/inbound delivery có status hoàn tất?
7. Batch/serial/HU ở transit có khớp?
8. Kỳ và ngày hạch toán của GI/GR có khác không?
9. Hệ thống kho đã xác nhận task nhưng MM chưa post hay ngược lại?
10. Có giao dịch cùng STO khác chen vào không?

Không sửa bằng một GR không tham chiếu hoặc một positive adjustment. Nếu lượng nằm trong transit hợp lệ, hoàn tất bước đích. Nếu chứng từ bị kẹt, xử lý lỗi theo số chứng từ và quy trình phục hồi.

### 9.3. Tồn và giá trị có thể khác mốc

Tùy quy trình, stock in transit có thể được quản lý trên receiving plant và có giá trị trước khi hàng xuất hiện ở unrestricted stock. SAP đưa ví dụ hàng đang đi có thể làm receiving plant có giá trị trong khi on-hand physical quantity vẫn là 0. Vì vậy, báo cáo “tồn vật lý = 0” không đủ kết luận “không có giá trị ở đích”. Xem [SAP Help — Stock in Transit](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6ab33fdcdccc4be6bb7ce69e8e87fff4/e5827926def64b47bab59f868bff98db.html).

Khi đối chiếu, đặt cạnh nhau:

- Unrestricted-use.
- Stock in transfer/transit.
- Quality/blocked/restricted stock.
- Valuated stock and value by plant/valuation area.
- Company code clearing hoặc tài khoản nội bộ.
- PO/delivery history.

Không cộng “unrestricted + transit” rồi lại cộng report total đã chứa transit. Xác định rõ báo cáo nào đã bao gồm trường đó.

### 9.4. Khắc phục lượng pending

Nếu stock in transfer/in transit còn treo:

- Kiểm tra chứng từ gốc và bên chịu trách nhiệm.
- Xác nhận hàng đã đến hay chưa.
- Nếu đã đến, post GR/placement đúng tham chiếu.
- Nếu mất/hỏng/thiếu, xử lý exception, return, scrap hoặc adjustment theo phê duyệt.
- Nếu chứng từ lỗi/timeout, dùng chức năng khắc phục được hỗ trợ.
- Không xóa record kỹ thuật hoặc tạo số dương/âm tùy ý.

Các KBA/SAP Help có thể nêu transaction hoặc movement type khắc phục theo release. Chỉ dùng khi đã xác nhận đúng loại stock và quyền. Bài không khuyến khích thao tác trực tiếp bảng MARC/MARD hoặc xóa pending bằng SQL.

## 10. Đối chiếu giá trị và chứng từ kế toán

### 10.1. Chuyển trong cùng valuation area

Ca storage location trong cùng plant, không split/type đổi, thường không tạo bút toán FI vì giá trị tổng plant không đổi. Nhưng vẫn có material document và thay đổi phân bố lượng. Nếu báo cáo FI không có dòng, đó là kết quả cần kiểm tra, không phải bỏ qua chứng từ MM.

Ca plant-to-plant khác valuation area có thể tạo tài khoản stock ở hai bên, company code clearing hoặc chênh lệch theo price control. Tài khoản cụ thể do mapping thật quyết định.

### 10.2. Mô hình direct plant-to-plant cùng company code

Giả định ca B:

- Nguồn P951 giảm30 EA ở giá100.000/EA.
- Đích P952 tăng30 EA được định giá theo giá chuyển nguồn.
- Không billing, không AP/AR.

Bảng kinh tế tối giản:

| Sự kiện | Tác động lượng | Tác động giá trị |
|---|---|---|
| GI/chuyển nguồn | Nguồn −30 | Nguồn −3.000.000 |
| Nhận đích | Đích +30 | Đích +3.000.000 |
| Ròng company code | Không đổi tổng lượng | Không đổi tổng tồn, nhưng phân bố theo plant đổi |

Nếu tài khoản tồn nguồn và đích khác nhau, các dòng FI có thể vẫn cân ròng. Nếu cùng tài khoản, chứng từ vẫn cần tồn tại để ghi chiều plant/valuation. Đọc profit center/segment nếu cấu hình yêu cầu.

### 10.3. Mô hình cross-company clearing

Trong ca direct khác company code không billing, tài khoản stock ở C951 và C961 được đối ứng với company code clearing theo cấu hình. Mỗi company code phải cân theo ledger/currency của mình.

Không gọi company code clearing là “GR/IR nhà cung cấp”. GR/IR thuộc chu trình mua/nhận hóa đơn; clearing liên công ty là đối ứng chuyển nội bộ. Nếu có billing/IV, công nợ nội bộ mới xuất hiện theo luồng.

### 10.4. Mô hình STO có billing

Nếu có billing:

- GI nguồn có thể ghi giảm tồn và giá trị đang đi.
- Billing tạo doanh thu nội bộ/receivable của bên giao.
- GR nhận tăng tồn bên nhận.
- Invoice verification tạo payable nội bộ theo invoice.
- Clearing/GRIR và chênh lệch phụ thuộc mô hình.

Không làm một bảng tổng kiểu “giá nguồn + billing + invoice = tổng tồn”. Hãy xây flow document theo từng công ty code và xác định account type.

### 10.5. Giá nguồn và giá đích khác nhau

Trong direct cross-plant, giá chuyển thường dựa trên valuation price nguồn trong thủ tục chuẩn. Trong STO billing, pricing có thể dựa điều kiện plant; trong Advanced Intercompany, có transfer of control và valuated SIT. Do đó, một lệch giá giữa nguồn và đích có thể đúng theo thiết kế hoặc là sai mapping.

Cần lưu:

- Price control/class/price unit tại nguồn và đích.
- Giá trên STO/condition/billing.
- Currency và tỷ giá.
- Ngày giá và ngày hạch toán.
- Tài khoản chênh lệch hoặc clearing.
- Chứng từ giá trị của GI/GR/billing/IV.

Không giải thích chênh giá bằng câu “đích dùng giá thị trường” nếu chưa có điều kiện pricing/valuation được cấu hình và phê duyệt.

## 11. Kiểm thử từ đầu đến cuối

### 11.1. Bảng tiền kiểm

| Hạng mục | Điều cần xác nhận |
|---|---|
| Material | Đã mở rộng ở nguồn/đích, đúng base UoM |
| Plant/storage | Mã, company code, valuation area |
| Stock type | Unrestricted/QI/blocked/restricted/special stock |
| Batch/serial | Dữ liệu và quy tắc bảo toàn |
| Số lượng | Tồn khả dụng và dung sai |
| Chọn quy trình | Direct/STO, một/hai bước, delivery/billing |
| Pricing | Giá nguồn/đích, price unit, currency, điều kiện |
| Shipping | Delivery type, shipping point, customer/plant data |
| Kho | WM/EWM task, HU, bin, tích hợp |
| Accounting | Mapping, clearing, GRIR/billing/IV |
| Phân quyền | Người GI, GR, delivery, picking, billing, IV |
| Kỳ | Open posting period ở nguồn và đích |
| Reversal | Cách đảo được duyệt nếu ca lỗi |

Chỉ chạy sau khi tất cả điều kiện bắt buộc đã có bằng chứng. Nếu một điều kiện thiếu, đánh dấu BLOCKED chứ không sửa kịch bản bằng một transaction khác.

### 11.2. Ca A — storage location cùng plant, một bước

1. Chọn CHUYEN-01, P951/S001→S002, 30 EA.
2. Đọc tồn trước.
3. Tạo transfer posting một bước theo app được phép.
4. Lưu material document.
5. Đọc S001, S002 và tổng plant.
6. Kiểm tra không phát sinh lượng transit.
7. Đọc FI: theo giả định không split/type đổi, không có bút toán giá trị.
8. Kiểm tra WM/EWM nếu có task vật lý.

Kỳ vọng: S001 −30, S002 +30, tổng110 EA, giá trị plant không đổi.

### 11.3. Ca A2 — storage location cùng plant, hai bước

Khôi phục dữ liệu ca A trước khi chạy. Thực hiện bước1 30 EA, xác nhận stock in transfer30. Nhận20, xác nhận còn10. Nhận10, xác nhận transit0. Không dùng ca A một bước làm dữ liệu nền.

### 11.4. Ca B — plant cùng company code

Chạy direct301 hoặc303/305 tùy yêu cầu:

- Đúng P951→P952, C951→C951.
- Nếu one-step, kiểm tra quyền ở cả hai plant.
- Nếu two-step, kiểm tra phần đang đi.
- Đọc giá trị nguồn/đích, class, S/V, price unit.
- Đối chiếu tổng plant.
- Kiểm tra không có vendor/AP/AR không thuộc quy trình.

Nếu dùng STO, kiểm tra PO history và status release. Không tạo direct transfer trên cùng dữ liệu STO đã post GI.

### 11.5. Ca C — khác company code

Chọn biến thể được doanh nghiệp phê duyệt. Đối chiếu từng công ty:

- GI nguồn.
- Stock in transit/valuated SIT.
- GR đích.
- Company code clearing hoặc billing/IV.
- Currency/ledger và kỳ.
- Tài khoản nội bộ.

Nếu có billing, kiểm tra giá điều kiện và invoice không bị ghi trùng. Nếu có Advanced Intercompany, kiểm tra transfer of control date/time và Monitor Value Chains.

### 11.6. Ca lỗi timeout

Sau khi nhấn post GI/GR, nếu ứng dụng không trả kết quả:

1. Không nhấn lại ngay.
2. Tra material document, delivery/STO history và log.
3. Kiểm tra tồn nguồn, transit, đích và FI.
4. Xác định commit/rollback.
5. Chỉ tiếp tục bước còn thiếu.
6. Nếu có chứng từ trùng, dừng và xử lý theo quy trình đảo/điều chỉnh.

Một timeout không phải bằng chứng giao dịch thất bại. Bằng chứng phải là trạng thái backend/chứng từ.

### 11.7. Ca thiếu hoặc nhận một phần

Nếu GI30 nhưng đích chỉ nhận20:

- Transit còn10.
- Không post thêm20 để làm tổng đích đủ30.
- Xác nhận hàng còn lại, điều chỉnh delivery/STO hoặc xử lý thiếu theo chính sách.
- Nếu nhận thêm10, transit về0.
- Nếu chấm dứt10, xử lý return/scrap/shortage theo quyết định, giữ lịch sử.

Một dung sai giao hàng cho phép nhận khác số đặt phải được đọc từ cấu hình/PO và phê duyệt. Không coi khả năng nhập số lượng lớn hơn là quyền nhận.

### 11.8. Ca đảo

Đảo theo thứ tự phụ thuộc:

- Nếu chưa GR, xử lý đảo GI/delivery theo chức năng cho phép.
- Nếu đã GR và đã xuất dùng tại đích, đánh giá hoàn trả/đảo đích trước khi đảo nguồn.
- Nếu có billing/IV, xử lý chứng từ thương mại và công nợ trước/sau theo luồng được duyệt.
- Lưu liên kết reversal với chứng từ gốc.
- Sau đảo, đối chiếu lại nguồn, transit, đích và tài khoản.

Không dùng một positive transfer để bù cho movement âm sai. Không đảo một bước rồi chạy tiếp bước hai của chứng từ cũ.

## 12. Ma trận kiểm thử và bằng chứng

| Mã ca | Câu hỏi | Kết quả kỳ vọng | Bằng chứng cần lưu |
|---|---|---|---|
| ST-01 | Nguồn/đích thuộc cấp nào? | Đúng storage location, plant, company code, valuation area | Bảng ánh xạ và dữ liệu tổ chức |
| ST-02 | S001→S002 cùng plant một bước | −30/+30, transit0, tổng plant bảo toàn | Material document, tồn trước/sau |
| ST-03 | S001→S002 hai bước | Transit30 rồi10 rồi0 | Hai material docs và trạng thái stock |
| ST-04 | Plant cùng company code một bước | Lượng chuyển ngay; giá trị theo luồng nguồn/đích | FI/MM docs, quyền hai plant |
| ST-05 | Plant cùng company code hai bước | Transit thể hiện đúng đến khi nhận | GI/GR, MMBE/stock report |
| ST-06 | STO không delivery | STO, GI351, transit, GR101 | PO history, material docs |
| ST-07 | STO delivery cùng company code | Delivery/picking/GI641/GR101 theo cấu hình | Delivery flow và trạng thái kho |
| ST-08 | Khác company code direct | Clearing và chứng từ từng company code cân | FI docs, company code clearing |
| ST-09 | STO billing | Giá điều kiện, billing, IV và công nợ nội bộ đúng | STO, billing, invoice, FI |
| ST-10 | Material split valuation | Type nguồn/đích hợp lệ; không sai quy trình hai bước | Type, stock, movement và FI |
| ST-11 | Batch/serial/HU | Theo dõi đúng từ nguồn đến đích | Dòng batch/serial/HU và task kho |
| ST-12 | Thiếu hàng | Transit còn đúng lượng; không nhận trùng | PO/delivery history, stock report |
| ST-13 | Timeout | Có/không commit được xác nhận backend | Log, số chứng từ, tồn và FI |
| ST-14 | Đảo GI/GR | Số lượng/giá trị trở về đúng và liên kết reversal | Chứng từ gốc/đảo, stock/FI |
| ST-15 | Kỳ đóng | Hệ thống chặn hoặc xử lý ngày theo quy trình được duyệt | Thông báo, kỳ, posting date |
| ST-16 | Mapping thiếu | Không post ngoài tài khoản được phê duyệt | Lỗi xác định tài khoản và cấu hình |
| ST-17 | Quyền một bước | Chỉ người có quyền ở nguồn/đích thực hiện | Role, user, audit log |
| ST-18 | EWM/WMS | MM post và warehouse task đồng bộ | Delivery/task/status |
| ST-19 | Stock in transit pending | Pending được truy đến STO/delivery và có chủ xử lý | MB5T/MMBE/log/owner |
| ST-20 | Advanced intercompany | Transfer of control và value chain đúng | Monitor Value Chains, dates, GI/GR/billing/IV |

“PASS” chỉ có ý nghĩa khi kết quả thực tế và kỳ vọng cùng phạm vi. Nếu một bước không chạy do thiếu quyền, ghi BLOCKED; nếu hệ thống post sai loại hoặc sai lượng sau khi điều kiện đã hợp lệ, ghi FAIL. Không ghi PASS vì giao dịch có số chứng từ nhưng chưa đối chiếu nguồn, transit, đích và FI.

### 12.1. Mẫu bản ghi ca transfer

| Trường | Nội dung |
|---|---|
| Mã ca | ST-06 |
| Môi trường | System/release/client/tenant |
| Chủ thể | Người tạo STO, người GI, người GR |
| Nguồn/đích | Company code/plant/storage location |
| Material/stock | Mã, base UoM, batch/serial/type |
| Phương thức | STO không delivery, GI351/GR101 |
| Trạng thái trước | Nguồn, đích, transit, giá trị |
| Đầu vào | Lượng30, ngày giao, price/currency |
| Kết quả GI | Số material document, trạng thái transit |
| Kết quả GR | Số document, lượng đã nhận |
| FI | Chứng từ, clearing, G/L theo từng company code |
| Sai lệch | Lượng/giá trị/thời gian khác kỳ vọng |
| Kết luận | PASS/FAIL/BLOCKED và owner xử lý |

### 12.2. Bằng chứng theo mốc

Lưu ảnh/chụp hoặc report với:

1. Dữ liệu tổ chức trước giao dịch.
2. Tồn nguồn/đích trước.
3. STO/delivery/reservation trước khi post.
4. GI và trạng thái transit.
5. GR/placement và trạng thái đích.
6. FI docs và clearing/billing/IV nếu có.
7. Tồn sau hoàn tất, gồm mọi stock type.
8. Log tích hợp/EWM nếu có.
9. Chứng từ đảo hoặc điều chỉnh nếu phát sinh.
10. Kết luận và người duyệt.

Không lưu ảnh thiếu plant/company code hoặc che số chứng từ đến mức không thể truy lại. Dữ liệu nhạy cảm ngoài phạm vi có thể ẩn theo chính sách, nhưng phải giữ thông tin liên kết cần thiết.

## 13. Chẩn đoán sai lệch

| Hiện tượng | Kiểm tra đầu tiên | Phân tích tiếp |
|---|---|---|
| Nguồn giảm, đích không tăng | Có phải hai bước không; transit ở đâu | GI/GR status, delivery, pending owner |
| Tổng plant giảm sau storage transfer | Báo cáo bỏ transit hay post sai kho | Material docs, stock types, filters |
| Có AP sau chuyển cùng company code | Có lỡ dùng billing/IV hoặc vendor item không | Document flow, accounting docs |
| Hai plant cùng company nhưng giá trị khác kỳ vọng | Valuation area, S/V, price unit, class | Giá nguồn/đích và mapping |
| GI351 thành công nhưng không thấy transit | Đang xem report sai loại hoặc STO khác plant | MMBE/MB5T/PO history |
| GR101 bị chặn | STO, material, receiving stock type, posting period | Dữ liệu đích, inbound delivery, quyền |
| Transit còn10 sau nhận đủ theo lời kho | Nhận một phần, duplicate STO, reversal | Chứng từ từng lượng và status |
| Transit âm hoặc tăng bất thường | Nhập lại sau timeout, đảo sai thứ tự | Log commit, reversal và quantity |
| Cross-company không cân | Clearing/billing/currency/ledger | FI theo từng company code |
| Đích có giá nhưng chưa có hàng vật lý | Valuated SIT/stock in transit đúng hay sai | Transfer of control, report definitions |
| Delivery không tạo được | Shipping data, customer receiving plant, output | Cấu hình STO/delivery đúng release |
| 311 tạo FI unexpectedly | Split valuation/type đổi hoặc stock type khác | Material valuation và movement details |
| 303/305 không phù hợp split valuation | Hạn chế thủ tục và type ở đích | Chuyển one-step/STO được hỗ trợ |
| Warehouse task hoàn tất nhưng MM chưa post | Integration/status timing | EWM/ERP document flow |
| Đảo GI không cho phép | GR, billing, IV hoặc xuất dùng đã đi sau | Xử lý phụ thuộc theo process owner |
| Một bước cho phép người sai quyền | Authorization ở cả nguồn/đích hoặc app | Role trace và tách quyền |
| Dùng mã movement khác để chạy được | Ca đã đổi nghiệp vụ hay chỉ né lỗi | Dừng, xác định yêu cầu và chọn lại quy trình |

### 13.1. Cách báo cáo một lỗi tốt

Ví dụ không đủ:

> Chuyển kho bị treo.

Ví dụ đủ:

> ST-06, STO 4500001234 từ P951/C951 đến P952/C951, material CHUYEN-01, 30 EA. GI351 ngày 12/06 đã post, nguồn giảm30; receiving plant hiển thị transit30, chưa có GR101. Delivery không áp dụng theo thiết kế. Owner kho đích cần xác nhận hàng; không post lại GI. FI document [số] có giá trị3.000.000 theo valuation price nguồn. Kết luận: BLOCKED vì chưa xác nhận vật lý, không phải lỗi mất hàng.

Báo cáo phải nêu loại stock đang xem, giá trị, mốc thời gian và chứng từ. Không dùng “warehouse đã nhận” thay cho số GR hoặc trạng thái backend.

## 14. Tình huống phân tích và bài tập

### Bài 1 — Cùng plant hay cùng kho?

Nhân viên nói S001 và S002 là hai valuation area vì tên kho khác nhau. Cả hai thực sự thuộc P951, không split valuation. Chuyển30 EA một bước.

Hãy nêu phạm vi định giá, kỳ vọng lượng sau chuyển và vì sao không tạo một giá mới cho S002.

### Bài 2 — Hai bước storage location

Từ S001 có100 EA, S002 có10 EA, chuyển30 theo hai bước. Sau GI nguồn, nhận20 rồi nhận10.

Hãy lập bảng S001, S002, stock in transfer ở ba mốc. Có được cộng S001 + S002 sau GI để kết luận chỉ còn80 EA trong plant không?

### Bài 3 — Plant cùng company code

P951 có100 EA giá100.000, P952 có10 EA giá120.000. Chuyển30 theo direct một bước, định giá theo nguồn.

Tính lượng và giá trị kỳ vọng của hai plant sau chuyển trong giả định bài. Vì sao tổng giá trị hai plant không thay dù MAP đích thay đổi?

### Bài 4 — STO không delivery

Plant nhận tạo STO100 EA. Plant giao post GI351 60 EA. Chưa có GR. Sau đó nhận40 EA rồi30 EA.

Hãy xác định transit sau mỗi mốc, lượng đã nhận và lỗi nào nếu người dùng post GR70 ngay sau GI60.

### Bài 5 — Cùng company code nhưng có billing

Một nhóm chọn STO có billing/invoice cho hai plant cùng company code vì muốn “có chứng từ rõ hơn”. Hãy chỉ ra những câu hỏi cần trả lời trước khi dùng. Có thể phát sinh công nợ nội bộ không?

### Bài 6 — Khác company code

C951 chuyển30 EA sang C961. Người dùng muốn dùng direct transfer nhưng không biết có clearing hay billing. Hãy lập danh sách tối thiểu dữ liệu và quyết định cần phê duyệt.

### Bài 7 — Stock in transfer và transit

Một báo cáo cho thấy MARC-UMLMC30, một báo cáo khác cho thấy MARC-TRAME30. Có nên cộng thành60 đang đi không? Cần kiểm tra nguồn của hai số?

### Bài 8 — Split valuation

Vật tư split valuation tại đích. Người dùng muốn dùng direct303/305 vì quen quy trình hai bước. Hãy nêu rủi ro và cách chọn thủ tục thay thế theo tài liệu/cấu hình hỗ trợ.

### Bài 9 — Timeout

Sau khi post GI, màn hình quay lâu. Nhân viên nhấn lại và hệ thống báo đã tạo hai document. Hãy nêu việc cần làm và cách xác định lượng transit thực.

### Bài 10 — Thiếu hàng

GI30, GR20, 10 còn lại bị mất trong vận chuyển. Hãy mô tả các trạng thái cần giữ, chứng từ không được tạo tùy ý và hướng xử lý cần phê duyệt.

### Bài 11 — Giá đích khác

Direct plant transfer30 EA, giá nguồn100.000, giá chuẩn đích120.000. Theo giả định phân tích, giá nguồn là cơ sở chuyển và đích ghi nhận theo chuẩn.

Tính giá trị nguồn giảm, giá trị đích tăng và phần chênh cần giải thích. Có được gọi phần chênh là lợi nhuận nội bộ ngay không?

### Bài 12 — Advanced Intercompany

Quy trình Advanced Intercompany Stock Transfer có planned/actual transfer of control, GI/GR giữa SIT, billing và invoice. Người dùng kết luận “GI đã post nên bên nhận đã sở hữu”.

Hãy liệt kê dữ liệu cần đọc trước khi kết luận transfer of control đã xảy ra.

## 15. Gợi ý đáp án

### Đáp án 1

Valuation area là P951 trong giả định; S001/S002 là storage location cùng plant. Sau chuyển một bước, S001 giảm30, S002 tăng30, tổng plant giữ nguyên. Không tạo giá mới chỉ vì kho con đổi; cùng valuation data của plant vẫn áp dụng. Nếu split/type hoặc stock type đổi thì cần ca riêng.

### Đáp án 2

| Mốc | S001 | S002 | Transit |
|---|---:|---:|---:|
| Trước | 100 | 10 | 0 |
| Sau GI30 | 70 | 10 | 30 |
| Nhận20 | 70 | 30 | 10 |
| Nhận10 | 70 | 40 | 0 |

Tổng plant vẫn110 nếu tính cả transit. Chỉ cộng hai unrestricted sau GI sẽ ra80 và bỏ sót30 đang chuyển.

### Đáp án 3

Nguồn sau chuyển:70 EA/7.000.000. Đích:40 EA/4.200.000 theo giá chuyển nguồn100.000/EA. Tổng110 EA/11.200.000. MAP đích mới105.000/EA vì có giá trị mở đầu1.200.000 +3.000.000. Tổng không đổi; giá đích riêng thay do lượng/giá trị bình quân.

### Đáp án 4

Sau GI60 transit60; sau GR40 transit20 và đã nhận40; sau GR30 transit âm nếu không có lượng khác, nên không được post GR70 tham chiếu như thể GI đủ. Chỉ nhận tối đa lượng đang đi hợp lệ hoặc xử lý GI bổ sung theo quy trình. Không dùng GR vượt để chữa thiếu GI.

### Đáp án 5

Trong thủ tục STO truyền thống được tài liệu dẫn mô tả, luồng có delivery và billing/invoice chỉ dùng giữa plant thuộc company code khác nhau. Hai plant cùng company code cần chọn luồng cùng công ty phù hợp, có thể có delivery để có picking/packing và lịch sử rõ ràng; không thêm billing chỉ để tăng số chứng từ. Chỉ khi thật sự dùng mô hình mua bán nội bộ được hỗ trợ giữa các company code khác nhau mới xét receivable/payable theo luồng billing/IV.

### Đáp án 6

Cần biết company code/plant/valuation area, material/stock type, giá/class/S/V, quy trình direct hay STO, có delivery/billing không, currency/ledger, clearing hoặc công nợ, tax/intercompany policy, quyền và kỳ. Chủ nghiệp vụ/kế toán phải phê duyệt lựa chọn; không chọn clearing hay billing theo thói quen.

### Đáp án 7

Không cộng mặc định. UMLMC là stock in transfer plant/storage location trong direct two-step; TRAME là stock in transit của intra-company STO theo tài liệu tham khảo. Có thể là hai giao dịch khác hoặc báo cáo khác scope. Truy chứng từ, material, plant, STO, movement type và thời điểm trước khi tổng hợp.

### Đáp án 8

Tài liệu SAP nêu direct two-step có hạn chế kỹ thuật với vật tư split valuation tại receiving point trong thủ tục được mô tả. Không ép chạy303/305. Kiểm tra type, valuation area và chọn one-step hoặc STO được hỗ trợ, có test riêng và phê duyệt.

### Đáp án 9

Dừng nhập lại; tra document numbers, log, tồn nguồn/transit/đích, STO/delivery history và FI. Xác định GI nào commit, reversal/duplicate nào có. Transit thực bằng lượng GI hợp lệ trừ GR hợp lệ theo cùng chứng từ; xử lý duplicate bằng reversal/điều chỉnh được duyệt, không xóa record.

### Đáp án 10

Sau GI, transit10 và phải giữ lịch sử thiếu. Không tạo GR30 hoặc positive adjustment không tham chiếu. Owner vận chuyển/kho lập biên bản, xử lý shortage/claim/return/scrap theo chính sách, sau đó đóng transit bằng nghiệp vụ được duyệt. AP/AR/billing chỉ xử lý theo luồng đang dùng.

### Đáp án 11

Nguồn giảm30 ×100.000 =3.000.000. Đích ghi theo chuẩn30 ×120.000 =3.600.000. Chênh600.000 cần đối chiếu theo price control, mapping và chứng từ transfer; không gọi ngay là lợi nhuận nội bộ. Có thể là chênh lệch định giá/clearing theo cấu hình.

### Đáp án 12

Đọc planned/actual transfer of control date/time, Incoterm/TM event nếu có, outbound/inbound delivery, GI vào SIT, GR giữa SIT, valuated stock in transit của hai bên, billing, supplier invoice và Monitor Value Chains. GI vật lý rời plant không tự chứng minh mốc kiểm soát nội bộ đã xảy ra.

## 16. Tài liệu tham khảo

- [SAP Help — Transfer Postings and Stock Transfers: Overview](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/9e64bd534f22b44ce10000000a174cb4.html): cấp chuyển storage location, plant, company code và một/hai bước.
- [SAP Help — Stock Transfer Using a Stock Transport Order](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/5213b953495bb44ce10000000a174cb4.html): so sánh direct transfer và các biến thể STO, movement type và clearing.
- [SAP Help — Stock Transfers From Storage Location to Storage Location](https://help.sap.com/docs/SAP_ERP_SPV/96bf9ad642cf4b26a29595e3d573fb8c/a464bd534f22b44ce10000000a174cb4.html): phạm vi cùng plant và ngoại lệ split valuation.
- [SAP Help — Stock Transfer From Plant to Plant](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/b664bd534f22b44ce10000000a174cb4.html): tác động kế toán, vùng định giá, quyền hai plant và hạn chế split.
- [SAP Help — Stock in Transfer x Stock in Transit](https://help.sap.com/docs/nullSUPPORT_CONTENT/erpscm/3362168094.html): phân biệt loại tồn đang chuyển và nơi theo dõi.
- [SAP Help — Stocks in the Material Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/fc62bd534f22b44ce10000000a174cb4.html): ý nghĩa stock in transfer, stock in transit và stock type.
- [SAP Help — Stock in Transit](https://help.sap.com/docs/SAP_S4HANA_CLOUD/6ab33fdcdccc4be6bb7ce69e8e87fff4/e5827926def64b47bab59f868bff98db.html): lượng/giá trị trong transit và đối chiếu tại receiving plant.
- [SAP Help — Stock Transfer Procedure for Cross-Company-Code Stock Transfer](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/9993b853dcfcb44ce10000000a174cb4.html): clearing, delivery/billing và cross-company.
- [SAP Help — Advanced Intercompany Stock Transfer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/136b810e1bf44faa991bd6b7bae14c50.html): quy trình advanced, SIT và transfer of control.
- [SAP Help — Setting Up Advanced Intercompany Stock Transfer](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/b6d480858e9042d2a2493c447637b2c6.html): điều kiện setup và phạm vi tính năng.
- [SAP Help — How to Manage Authorizations for Movement Types](https://help.sap.com/docs/SAP_S4HANA_CLOUD/32da8359c8ee4e8b8e8c5e15cacba5aa/c9d9e2576941bf12e10000000a4450e5.html): quan hệ movement type và phân quyền trong ứng dụng.
- [SAP Help — Stock Transport Order with Delivery and Billing Document/Invoice](https://help.sap.com/docs/SAP_ERP/00b86df2555f4c83b47b97a5c1223904/307ec1536ca9b54ce10000000a174cb4.html): giá điều kiện và chứng từ billing/invoice trong cross-company STO.

Khi chuyển bài thành kịch bản dự án, giữ từng nhánh độc lập, thay mã minh họa bằng dữ liệu được phê duyệt và lưu các số chứng từ thực. Không dùng ví dụ direct cùng company code để nghiệm thu một quy trình STO billing hoặc Advanced Intercompany chưa được thiết kế.
