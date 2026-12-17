# Material master theo các view mua hàng, kho, kế toán, bán hàng và sản xuất

Một vật tư có mã trong SAP chưa đồng nghĩa có thể mua, nhận kho, định giá, bán và đưa vào sản xuất ở mọi đơn vị. Material master được tổ chức thành các nhóm dữ liệu phục vụ từng lĩnh vực và từng cấp tổ chức. Khi một phần thiếu hoặc mâu thuẫn, quy trình có thể dừng ở bước sau dù bước trước đã thực hiện được.

Trong vai trò SAP functional, bạn cần đọc material master như một đối tượng liên phân hệ: **thuộc tính nào phục vụ quyết định nghiệp vụ nào, có hiệu lực ở đâu và làm thay đổi chứng từ hoặc bút toán ra sao**. Cách đọc này giúp cấu hình, chuẩn bị dữ liệu và xác định nguyên nhân sai lệch giữa mua hàng, kho, kế toán, bán hàng, kế hoạch và sản xuất.

Bài học sử dụng mô hình material master của SAP S/4HANA. Một số ứng dụng dùng tên product master hoặc trình bày theo nhóm dữ liệu thay vì đúng các tab quen thuộc; phải chọn tài liệu theo edition, phiên bản và giao diện đang dùng. Không áp nguyên danh sách view này cho item master của SAP Business One.

## 1. View là cách chia dữ liệu theo mục đích

Material master là dữ liệu chủ tập trung của một mã vật tư. Các view giúp những bộ phận khác nhau duy trì phần dữ liệu thuộc trách nhiệm của họ, trong khi quy trình tích hợp vẫn dùng chung cùng đối tượng.

SAP mô tả các nhóm dữ liệu như Basic Data, Purchasing, Storage, Accounting, Sales và MRP cùng mục đích sử dụng. Những nhóm được phép duy trì và điều kiện đầy đủ dữ liệu còn phụ thuộc loại vật tư và quy trình. [Nguồn: SAP Learning — Creating Material Master Records for Purchasing](https://learning.sap.com/courses/purchasing-in-sap-s-4hana/creating-material-master-records-for-purchasing).

Không xem mỗi view như một vật tư độc lập. Một đơn vị cơ sở sai trong dữ liệu chung có thể ảnh hưởng nhiều view; một thay đổi loading group ở phạm vi plant có thể làm thay đổi xác định shipping point trên đơn bán mới; một dữ liệu kế toán thiếu có thể ngăn ghi nhận giá trị khi nhập kho.

### 1.1. Material type, view và trạng thái có vai trò khác nhau

| Khái niệm | Ý nghĩa | Không tự suy |
|---|---|---|
| Material type | Phân loại vật tư và tham gia kiểm soát những dữ liệu/hành vi được phép theo cấu hình | Mọi vật tư cùng loại có mọi giá trị giống nhau |
| View/nhóm dữ liệu | Tập thuộc tính phục vụ lĩnh vực hoặc chức năng | Có mã vật tư là mọi view đã đầy đủ |
| Cấp tổ chức | Phạm vi có hiệu lực của thuộc tính | Dữ liệu đúng tại P100 tự đúng tại P200 |
| Trạng thái vật tư | Kiểm soát sử dụng theo phạm vi và quy tắc áp dụng | Ghi chữ “khóa” trong mô tả sẽ chặn giao dịch |
| Cờ/xử lý xóa | Thông tin quản lý vòng đời theo thiết kế | Đánh dấu là dữ liệu và chứng từ lịch sử đã bị xóa |

Không chọn loại vật tư chỉ để có thêm tab hoặc để bỏ một trường bắt buộc. Trước hết xác định bản chất hàng hóa/dịch vụ và cách dùng trong quy trình, sau đó chọn loại cùng quy tắc phù hợp.

## 2. Đọc mỗi thuộc tính cùng cấp tổ chức

Một mã có phần dữ liệu chung và nhiều phần dữ liệu theo phạm vi. SAP mô tả sự phụ thuộc giữa bộ phận sử dụng và cấp tổ chức, ví dụ kế toán theo valuation area, MRP hoặc work scheduling theo plant, sales data theo sales organization/distribution channel cùng các phần plant liên quan. [Nguồn: SAP Help — Interdependency of User Department and Organizational Levels](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f7fddfe4caca43dd967ac4c9ce6a70e4/b714c453f57eb44ce10000000a174cb4.html?locale=en-US&state=PRODUCTION&version=2023.latest).

Bảng dưới dùng để định hướng đọc; cấp chính xác của từng trường phải kiểm tra trong tài liệu và hệ thống cụ thể.

| Nhóm | Phạm vi thường cần xác nhận | Ví dụ câu hỏi |
|---|---|---|
| Basic Data | Dữ liệu chung của vật tư | Đơn vị cơ sở và mô tả có dùng chung không? |
| Purchasing | Dữ liệu chung và/hoặc plant tùy trường | Đơn vị đặt mua, nhóm mua và dung sai có hiệu lực ở đâu? |
| Storage/plant data | Plant, storage location tùy phần | Lượng và thuộc tính lưu trữ thuộc tổ hợp nào? |
| Accounting | Valuation area; thêm valuation type nếu áp dụng | Giá và valuation class đang đọc ở phạm vi nào? |
| Sales organization data | Sales organization + distribution channel theo thiết kế | Vật tư đã có dữ liệu bán tại kênh này chưa? |
| Sales general/plant data | Dữ liệu chung và plant theo trường | Loading group dùng cho plant giao nào? |
| MRP và Work Scheduling | Plant, cùng phạm vi kế hoạch chi tiết nếu áp dụng | Cách bổ sung vật tư và dữ liệu thực hiện có hiệu lực ở đâu? |
| Costing | Plant và các điều kiện costing liên quan | Giá thành được tính theo dữ liệu cùng phiên bản nào? |

### Ví dụ một mã dùng ở hai plant

VT01 có đơn vị cơ sở là chiếc. Tại P100 vật tư được mua ngoài; tại P200 có thể có phương án bổ sung hoặc tham số kế hoạch khác theo thiết kế. Dữ liệu P100 không được sửa nhằm thay đổi hành vi P200.

Khi người dùng báo “VT01 bị sai procurement type”, phải hỏi plant hoặc phạm vi kế hoạch. Chỉ mã VT01 chưa đủ để biết đang xem đúng dữ liệu hay không.

## 3. Basic Data: nền tảng cho mọi view

Những dữ liệu chung thường cần chú ý:

- Mã và mô tả nhận diện đúng vật tư; các ngôn ngữ cần dùng.
- Đơn vị cơ sở và các đơn vị thay thế có quan hệ quy đổi rõ ràng.
- Trọng lượng, thể tích và đơn vị đi kèm khi quy trình dùng đến.
- Nhóm phân loại hoặc thuộc tính chung có liên quan.
- Trạng thái và hiệu lực sử dụng theo phạm vi áp dụng.

### 3.1. Đơn vị không chỉ là nhãn hiển thị

Giả sử đơn vị cơ sở là chiếc, mua theo thùng, 1 thùng = 10 chiếc. Một dòng đơn mua 12 thùng tương ứng 120 chiếc. Nếu tỷ lệ bị nhập thành 12 chiếc/thùng, cùng số lượng 12 thùng sẽ được hiểu là 144 chiếc.

Cần xác nhận chiều tỷ lệ, số lượng đơn vị và cách làm tròn. Không dựa vào hai số tử/mẫu nhìn trên màn hình mà bỏ qua ý nghĩa của phương trình:

```text
1 thùng = 10 chiếc.
12 thùng = 120 chiếc.
```

Nếu giá là 1.000.000 VND/thùng theo tỷ lệ này, chi phí mua quy đổi là 100.000 VND/chiếc. Không so số 1.000.000 với 100.000 rồi kết luận chênh lệch giá mà chưa đưa về cùng đơn vị giá.

### 3.2. Thay đổi đơn vị cơ sở cần đánh giá riêng

Đơn vị đã được dùng trong tồn, chứng từ, BOM hoặc tích hợp có thể bị giới hạn khi thay đổi. Không sửa đơn vị cơ sở chỉ để khớp một file đầu vào. Cần kiểm tra điều kiện hệ thống, lịch sử và cách xử lý dữ liệu liên quan.

Tương tự, thay tỷ lệ quy đổi không tự chứng minh các chứng từ đang mở hoặc đã ghi sổ được diễn giải lại đúng. Xác định khi nào hệ thống giữ dữ liệu đã lưu, khi nào xác định lại từ dữ liệu chủ.

## 4. View mua hàng: điều kiện để mua đúng vật tư

Nhóm Purchasing có thể chứa đơn vị đặt mua, nhóm mua phụ trách, các dung sai và chỉ báo kiểm soát phục vụ mua hàng theo thiết kế.

Khi đọc, nối mỗi trường với một hành vi:

| Thuộc tính | Câu hỏi nghiệp vụ | Bằng chứng kiểm tra |
|---|---|---|
| Đơn vị đặt mua | Đơn mua dùng chiếc hay thùng? | Dòng mua, tỷ lệ quy đổi và lượng nhận cơ sở |
| Nhóm mua | Ai phụ trách vận hành mua? | Giá trị trên chứng từ và quy tắc mặc định |
| Dung sai giao | Chấp nhận thiếu/thừa theo điều kiện nào? | Ca tại giới hạn và ngoài giới hạn đã thống nhất |
| Chỉ báo kiểm soát liên quan | Bước nào phải tham chiếu, xác nhận hoặc kiểm tra? | Hành vi trên loại chứng từ cụ thể |
| Thời gian phục vụ kế hoạch mua | Nhu cầu cần được bổ sung vào thời điểm nào? | Kết quả kế hoạch và lịch chứng từ |

Không gộp nhóm mua với purchasing organization. Đó là các đối tượng khác nhau, và một trường nhóm mua không tạo quan hệ tổ chức giữa purchasing organization với plant.

### 4.1. Đơn giá mua không chỉ nằm trong material master

Giá theo nhà cung cấp, điều kiện mua hoặc nguồn cung có thể đến từ purchasing info record, hợp đồng, điều kiện hoặc giá đã được nhập trên chứng từ theo thiết kế. Đừng sửa giá trị định giá ở Accounting view để làm giá trên đơn mua thay đổi.

Cần phân biệt:

```text
Giá mua thỏa thuận → căn cứ thương mại trên đơn mua.
Giá định giá vật tư → căn cứ xử lý giá trị theo price control và thiết kế.
Giá bán → căn cứ tính tiền khách hàng trong quy trình bán.
```

Ba giá có thể khác nhau hợp lệ. Muốn giải thích sai giá mua, lần theo nguồn xác định giá của chính dòng mua.

### 4.2. Có Purchasing view chưa đủ cho mua có định giá

Nhận hàng có giá trị còn cần dữ liệu kế toán/định giá, dữ liệu tổ chức, đối tác, tài khoản và điều kiện khác. Có thể tạo được một phần chứng từ nhưng dừng khi ghi sổ nếu các phần liên quan chưa đủ.

Kiểm tra bằng một ca mua–nhận–hóa đơn phù hợp, không chỉ nhìn view có thể mở.

## 5. View kho: tổ chức lượng và điều kiện lưu trữ

Nhóm Storage hoặc General Plant Data/Storage tập hợp các thuộc tính lưu trữ theo giao diện. Cần phân biệt phần dữ liệu mô tả và tồn được tạo ra từ giao dịch.

| Nội dung | Ý nghĩa cần làm rõ |
|---|---|
| Plant/storage location | Phạm vi lượng tồn và dữ liệu địa điểm |
| Đơn vị xuất | Cách lượng được trình bày hoặc mặc định cho nghiệp vụ phù hợp |
| Điều kiện lưu trữ | Thuộc tính được quy trình xác định hoặc kiểm tra sử dụng như thế nào |
| Dữ liệu thời hạn nếu dùng | Căn cứ kiểm tra và nghiệp vụ áp dụng |
| Yêu cầu lô/số sê-ri nếu có | Mức truy vết và thời điểm bắt buộc nhập |
| Dữ liệu warehouse management | Phần cần bổ sung khi quy trình dùng quản lý kho chuyên sâu |

Không tạo tồn bằng cách gõ một số vào ghi chú hoặc xem giá trị dữ liệu chủ là số lượng sổ sách. Lượng tồn phải có nguồn từ nghiệp vụ hoặc phương án số dư đầu được phép.

Một trường mô tả vị trí không tự tạo cấu trúc bin hoặc tác vụ kho EWM/WMS. Nếu quy trình dùng quản lý kho chuyên sâu, cần các nhóm dữ liệu và ánh xạ bổ sung đúng phạm vi.

### Ca kiểm tra cơ bản

Nhận 100 chiếc vào P100/S001, chuyển 20 chiếc sang P100/S002 trong cùng plant theo quy trình không đổi căn cứ định giá:

```text
S001 = 80 chiếc.
S002 = 20 chiếc.
Tổng P100 = 100 chiếc.
```

Đặt tên S002 là “Cấp phát” không tự ghi nhận tiêu hao. Chỉ khi có nghiệp vụ xuất dùng hoặc cấp phát phù hợp mới giảm tổng tồn và tạo tác động chi phí theo thiết kế.

## 6. View kế toán: định giá và xác định tài khoản

Những dữ liệu cần đọc cùng nhau gồm valuation area, valuation class, price control, valuation price, price unit và các thuộc tính định giá bổ sung nếu áp dụng.

### 6.1. Valuation class không phải số tài khoản

Valuation class giúp phân loại vật tư để tham gia xác định tài khoản theo quy tắc. Tài khoản thực tế còn phụ thuộc các thành phần cấu hình như hệ thống tài khoản, phạm vi và loại nghiệp vụ có liên quan.

Không ghi trong đặc tả “valuation class X luôn là tài khoản Y” nếu chưa kèm phạm vi và quy tắc. Hai loại nghiệp vụ của cùng vật tư có thể dùng tài khoản đối ứng khác nhau dù valuation class giữ nguyên.

### 6.2. Price control và giá

SAP phân biệt standard price và moving average price trong điều khiển giá vật tư. Price control là một thuộc tính kế toán quan trọng; nó không phải giá thương mại bán cho khách hàng. [Nguồn: SAP Learning — Considering the Material Prices](https://learning.sap.com/courses/configuring-core-product-cost-planning/considering-the-material-prices_f131a046-260e-4b89-9ee5-df0091c02ad9).

| Cách định giá ở mức khái niệm | Điểm cần hiểu | Điều cần kiểm tra thêm |
|---|---|---|
| Standard price | Dùng giá chuẩn trong xử lý định giá theo thiết kế; chênh lệch mua có thể được xử lý riêng | Giá chuẩn, price unit, tài khoản chênh lệch và các quy tắc liên quan |
| Moving average price | Giá bình quân có thể thay đổi qua các nghiệp vụ giá trị theo điều kiện xử lý | Tồn và giá trị trước nghiệp vụ, hóa đơn, thời điểm và giới hạn liên quan |

Không dùng một ví dụ bình quân đơn giản để khẳng định mọi hóa đơn chênh lệch luôn cập nhật toàn bộ giá tồn. Trạng thái tồn, loại nghiệp vụ, cấu hình và xử lý giá trị bổ sung có thể làm kết quả khác.

### 6.3. Đọc price unit trước khi tính

Giá 100.000 VND với price unit 1 có ý nghĩa khác giá 100.000 VND với price unit 100. Cần đưa về giá một đơn vị cơ sở trước khi so sánh.

```text
100.000 VND cho 100 chiếc → 1.000 VND/chiếc.
100.000 VND cho 1 chiếc   → 100.000 VND/chiếc.
```

Không đổi giá hoặc price control trên vật tư đang có tồn như một cách xử lý nhanh cho sai lệch. Cần đánh giá điều kiện thay đổi, tác động số dư và phương án nghiệp vụ được phép.

## 7. View bán hàng: đủ phạm vi và dữ liệu để xử lý đơn

Dữ liệu bán được quản lý theo sales organization/distribution channel cùng các phần dữ liệu chung hoặc plant liên quan. SAP mô tả các cấp này và yêu cầu chọn đúng tổ chức khi xem hoặc thay đổi dữ liệu. [Nguồn: SAP Help — Organizational Structure of the Material Master Record](https://help.sap.com/docs/SAP_ERP/a428aae377ba4a1199c3ecc8b7f5f33d/048bc95360267214e10000000a174cb4.html?locale=en-US).

Các thuộc tính cần đọc theo mục đích:

| Thuộc tính/nhóm | Hành vi liên quan |
|---|---|
| Đơn vị bán và quy đổi | Số lượng thương mại và lượng xuất theo đơn vị cơ sở |
| Item category group | Tham gia xác định cách xử lý dòng theo cấu hình |
| Loading group | Tham gia xác định shipping point trong quy tắc áp dụng |
| Availability checking group | Tham gia cách kiểm tra khả năng đáp ứng với các điều kiện khác |
| Dữ liệu phân loại thuế liên quan | Tham gia xác định thuế cùng dữ liệu đối tác, tổ chức và quy tắc |
| Dữ liệu gán nhóm phục vụ tài khoản bán | Tham gia xác định tài khoản doanh thu theo thiết kế |
| Trạng thái theo distribution chain | Kiểm soát sử dụng trong phạm vi bán cụ thể |

### 7.1. Mở rộng sang kênh khác không chỉ sao chép mô tả

VT01 dùng được tại S100/10 chưa chứng minh dùng được tại S100/20. Cần dữ liệu bán đúng phạm vi, quan hệ tổ chức, khách hàng, nguồn giá và các điều kiện quy trình liên quan.

Nếu dùng common distribution channel hoặc cơ chế chia sẻ dữ liệu, phải xác nhận thiết kế. Không tự nhân bản dữ liệu khi hệ thống đã có quy tắc dùng chung, cũng không tự mặc định hai kênh dùng chung.

### 7.2. Giá bán không tự lấy từ giá kế toán

Giá bán thường được xác định từ các điều kiện thương mại của quy trình. Cần kiểm tra nguồn giá, hiệu lực, đơn vị và tiền tệ trên đơn bán. Không giả định ô giá trong một ứng dụng vật tư thay thế được mọi bản ghi điều kiện giá bán.

Giá vốn khi xuất và doanh thu khi lập hóa đơn là hai kết quả khác nhau. Material master cùng các thiết lập liên quan giúp xử lý hai phía, nhưng không làm chúng trở thành một giá.

## 8. View sản xuất và kế hoạch: vật tư được bổ sung bằng cách nào?

Các nhóm liên quan thường gồm MRP, Work Scheduling và Costing. Không phải vật tư nào cũng cần mọi nhóm; phụ thuộc cách sử dụng và loại vật tư.

### 8.1. MRP

Cần đọc ít nhất:

- MRP type và điều kiện vật tư được lập kế hoạch.
- Người phụ trách và phạm vi kế hoạch.
- Procurement type cùng special procurement nếu áp dụng.
- Cỡ lô, thời gian bổ sung và các thông số lượng/ngày liên quan.
- Các dữ liệu an toàn hoặc chính sách tồn nếu quy trình dùng đến.

SAP mô tả procurement type để phân biệt sản xuất nội bộ, mua ngoài hoặc kết hợp theo điều kiện; special procurement có thể xác định chi tiết cách bổ sung. [Nguồn: SAP Help — Procurement Type and Special Procurement Type](https://help.sap.com/docs/SAP_ERP_SPV/85d3fce10e264972a0155c8b46ecf93b/8d1eba53422bb54ce10000000a174cb4.html).

Đọc giá trị cùng mã và mô tả trong môi trường. Không chọn mua ngoài cho mọi vật tư chỉ để đơn mua tạo được nếu kế hoạch cần sản xuất nội bộ.

### 8.2. Work Scheduling

Nhóm này chứa dữ liệu hỗ trợ thực hiện sản xuất theo plant và thiết kế đang dùng. Các thuộc tính có thể phục vụ điều khiển thực hiện, thời gian, hồ sơ hoặc người phụ trách.

Có Work Scheduling view không tự tạo BOM, routing, work center hoặc production version cần cho quy trình. Những đối tượng đó phải được chuẩn bị và liên kết đúng hiệu lực, phạm vi cùng điều kiện.

### 8.3. Costing

Nhóm Costing có thể chứa các chỉ báo và tham số phục vụ tính giá thành, chẳng hạn cách sử dụng quantity structure, costing lot size, nguồn gốc hoặc các nhóm phục vụ tính toán theo thiết kế.

Không xem kết quả giá thành của một lần tính là thuộc tính bất biến. Cần biết phiên bản, ngày hiệu lực, BOM/routing hoặc nguồn giá nào đã được dùng. Cũng không coi một giá kế hoạch đã có là bằng chứng lệnh sản xuất thực tế sẽ không có chênh lệch.

### 8.4. Bộ đối tượng bổ sung

Một vật tư sản xuất có thể cần:

```text
Material master đủ dữ liệu theo plant
+ BOM và lượng thành phần đúng hiệu lực
+ routing/công đoạn và nguồn lực theo quy trình
+ production version hoặc liên kết lựa chọn phù hợp
+ dữ liệu giá/thời gian và thiết lập chi phí
→ có thể kiểm thử kế hoạch, thực hiện và giá trị sản xuất
```

Đây là danh sách khảo sát, không khẳng định mọi loại hình sản xuất đều dùng cùng tập đối tượng hoặc cùng cách lựa chọn.

## 9. Duy trì và mở rộng material master có kiểm soát

Trước tạo mới hoặc mở rộng, lập phiếu dữ liệu:

```text
Mã và mục đích vật tư:
Loại vật tư:
Các quy trình sẽ dùng:
Đơn vị cơ sở và thay thế:
Plant/storage location:
Sales organization/distribution channel:
Valuation area và quy tắc định giá:
Các view/nhóm cần có:
Nguồn giá thương mại và dữ liệu sản xuất liên quan:
Người xác nhận từng nhóm:
Ca kiểm thử chấp nhận:
```

Trình tự thực hiện:

1. Xác nhận đúng môi trường, mã chưa bị tạo trùng và phạm vi được giao.
2. Chọn loại vật tư cùng nhóm dữ liệu cần thiết theo quy trình.
3. Nhập đúng cấp tổ chức trước khi điền thuộc tính.
4. Nếu sao chép từ mẫu, rà lại từng nhóm được mang sang; không giữ nguyên giá, trạng thái hoặc đơn vị chỉ vì đã có sẵn.
5. Lưu, mở lại theo từng phạm vi và kiểm tra dữ liệu thực sự đã được duy trì.
6. Chạy ca giao dịch đại diện, đối chiếu lượng, giá trị và tham chiếu.
7. Ghi điểm còn thiếu cùng người phụ trách trước khi dùng rộng hơn.

Với môi trường có chức năng MM01/MM02/MM03 tương ứng, cần phân biệt tạo/mở rộng, thay đổi và xem. Ứng dụng quản lý product master khác có thể trình bày cách mở rộng khác; dùng chức năng được tài liệu lớp học xác nhận.

Mở rộng cùng mã sang plant mới không đồng nghĩa tạo một mã vật tư mới. Tạo thêm mã có thể làm phân tán tồn, lịch sử và quan hệ nguồn cung nếu thực tế vẫn là cùng một đối tượng.

## 10. Tình huống tích hợp: mua và bán một vật tư thương mại

### 10.1. Dữ liệu

| Dữ kiện | Giá trị |
|---|---|
| Vật tư | VT01, loại vật tư được thiết kế cho mua và bán hàng tồn |
| Plant/storage location | P100/S001 |
| Phạm vi bán | S100/10 cùng dữ liệu liên quan đã được cấp |
| Đơn vị cơ sở | Chiếc |
| Đơn vị mua | Thùng, 1 thùng = 10 chiếc |
| Đơn vị bán | Chiếc |
| Price control | Standard price theo giả định bài |
| Giá chuẩn và price unit | 100.000 VND cho 1 chiếc |
| Giá mua | 1.000.000 VND/thùng |
| Giá bán | 150.000 VND/chiếc, từ dữ liệu giá thương mại được chuẩn bị riêng |
| Lượng mua | 10 thùng |
| Lượng bán | 20 chiếc |

Giả định không tồn đầu, thuế, phí, ngoại tệ, chênh lệch giá, trả hàng, xuất dùng hoặc giao dịch khác; toàn bộ hàng mua được nhận và lập hóa đơn. Giá vốn giữ bằng giá chuẩn; các tổ chức, đối tác, tài khoản cùng điều kiện giao hàng đều hợp lệ. Chưa thanh toán hoặc thu tiền.

### 10.2. Kiểm từng nhóm qua giao dịch

| Nhóm dữ liệu | Phép kiểm | Kết quả cần thấy |
|---|---|---|
| Basic Data/đơn vị | Tạo mua 10 thùng | Quy đổi đúng 100 chiếc |
| Purchasing | Tạo dòng mua theo dữ liệu được giao | Đúng đơn vị và các chỉ báo liên quan |
| Storage | Nhận vào P100/S001 | 100 chiếc ở đúng phạm vi |
| Accounting | Ghi nhận hàng mua | Giá trị tồn 10.000.000 VND, tài khoản theo thiết kế |
| Sales | Đặt/giao 20 chiếc | Đúng phạm vi bán, nguồn giao và dữ liệu dòng |
| Accounting + Sales | Xuất và hóa đơn | Giá vốn khác doanh thu nhưng cùng đúng lượng và tham chiếu |

Bút toán minh họa theo chức năng:

| Sự kiện | Nợ | Có |
|---|---|---|
| Nhận mua 100 chiếc | Hàng tồn 10.000.000 | GR/IR 10.000.000 |
| Hóa đơn mua | GR/IR 10.000.000 | Phải trả 10.000.000 |
| Xuất bán 20 chiếc | Giá vốn 2.000.000 | Hàng tồn 2.000.000 |
| Hóa đơn bán 20 chiếc | Phải thu 3.000.000 | Doanh thu 3.000.000 |

Kết quả cuối:

```text
Tồn = 100 - 20 = 80 chiếc.
Giá trị tồn = 80 × 100.000 = 8.000.000 VND.
GR/IR của chuỗi = 0.
Phải trả chưa thanh toán = Có 10.000.000 VND.
Phải thu chưa thu tiền = Nợ 3.000.000 VND.
```

Chọn material master đúng là điều kiện cần, nhưng bút toán còn phụ thuộc cấu hình và loại nghiệp vụ. Nếu số liệu sai, phải lần từ dòng chứng từ, đơn vị, giá thực tế và sự kiện đã ghi sổ; không mặc định mọi nguyên nhân đều nằm trong material master.

## 11. Tình huống sản xuất độc lập: đủ view chưa đủ toàn bộ dữ liệu

Bộ này độc lập với VT01, không cộng dồn tồn hoặc giá trị phần 10.

- RM01 mua ngoài, đơn vị chiếc, giá chuẩn 20.000 VND/chiếc; đã có 100 chiếc trị giá 2.000.000 VND.
- FG01 sản xuất nội bộ, đơn vị chiếc, giá chuẩn 50.000 VND/chiếc; tồn đầu bằng không.
- BOM và quy trình được chuẩn bị cho 1 FG01 cần 2 RM01.
- Chi phí chuyển đổi của 10 FG01 trong mô hình là 100.000 VND; không có hao hụt, sai lệch hoặc nghiệp vụ khác.
- Nhập đủ 10 FG01 sau thực hiện. Các quan hệ sản xuất và chi phí được thiết lập phù hợp giả định.

Các phép đối chiếu:

```text
RM01 tiêu dùng = 10 × 2 = 20 chiếc.
Giá trị vật tư vào sản xuất = 20 × 20.000 = 400.000 VND.
Chi phí chuyển đổi giả định = 100.000 VND.
Tổng chi phí lệnh trong mô hình = 500.000 VND.

FG01 nhập = 10 chiếc.
Giá trị nhập theo chuẩn = 10 × 50.000 = 500.000 VND.
RM01 còn = 80 chiếc, giá trị 1.600.000 VND.
```

Cần kiểm tra procurement type và dữ liệu MRP/Work Scheduling/Costing của FG01, dữ liệu component RM01, BOM, lựa chọn quy trình sản xuất, phạm vi plant cùng hiệu lực. Nếu thiếu BOM, không xử lý bằng cách điền thêm một trường giá kế toán rồi coi dữ liệu sản xuất đã đủ.

Phần 100.000 VND là dữ kiện chi phí chuyển đổi của mô hình, không phải yêu cầu ghi một khoản phải trả mới. Nguồn và bút toán chi phí có thể đến từ xác nhận hoạt động hoặc cơ chế khác theo thiết kế. Khi kiểm thử thực tế, phải dùng đúng cơ chế đó và kiểm tra chi phí trên lệnh cùng đối tượng liên quan.

## 12. Phân tích thiếu hoặc sai view bằng triệu chứng

| Triệu chứng | Những phần cần kiểm tra | Không nên làm ngay |
|---|---|---|
| Có mã nhưng không dùng được trong plant | Phần dữ liệu plant, trạng thái, loại vật tư và quyền | Tạo mã vật tư thứ hai |
| Tạo mua được nhưng nhận có định giá lỗi | Accounting, valuation area/class, tài khoản và kỳ | Sửa giá bán |
| Lượng mua/nhận chênh gấp 10 | Đơn vị, tỷ lệ, đơn vị giá và dữ liệu dòng | Điều chỉnh lượng tồn trực tiếp để khớp báo cáo |
| Bán được ở kênh 10, kênh 20 lỗi | Dữ liệu phạm vi bán và quan hệ tổ chức | Sao chép mọi dữ liệu không kiểm tra |
| Shipping point không đúng | Plant, shipping conditions, loading group và quy tắc | Chỉ sửa tên storage location |
| Giá vốn khác giá mua | Price control, giá chuẩn/bình quân, price unit và các yếu tố giá trị | Kết luận kế toán sai chỉ từ chênh lệch hai mức giá |
| MRP đề xuất sai cách bổ sung | Procurement type, special procurement, MRP và nguồn cung | Đổi mọi vật tư sang mua ngoài |
| Không tạo được lệnh phù hợp | Dữ liệu sản xuất, BOM/routing/version và điều kiện lựa chọn | Coi MRP view tồn tại là đã đủ |
| Dữ liệu thay đổi nhưng chứng từ cũ không đổi | Cơ chế sao chép/xác định lại, thời điểm và trạng thái | Sửa hàng loạt chứng từ lịch sử |

Trong điều tra, giữ đúng material + phạm vi + thời điểm. Cùng một mã có thể hợp lệ tại một plant nhưng chưa đủ dữ liệu tại plant khác mà không có lỗi toàn cục.

## 13. Quản lý trách nhiệm và thay đổi

| Nhóm | Người thường cần xác nhận nội dung | Tác động phải trao đổi |
|---|---|---|
| Nhận diện/đơn vị | Người quản lý dữ liệu cùng các bên dùng vật tư | Mọi luồng lượng, quy đổi và giao tiếp |
| Purchasing | Mua hàng | Nguồn mua, đơn vị, thời gian và kiểm soát |
| Storage | Kho/logistics | Địa điểm, truy vết và điều kiện lưu trữ |
| Accounting | Tài chính/kế toán vật tư | Định giá, tài khoản và số dư |
| Sales | Bán hàng/logistics bán | Phạm vi bán, xử lý dòng và dữ liệu giao |
| MRP/Work Scheduling | Kế hoạch/sản xuất | Nguồn cung, thời gian và thực hiện |
| Costing | Kiểm soát chi phí cùng sản xuất | Căn cứ giá thành và giải thích chênh lệch |

Một thuộc tính có thể do một bên duy trì nhưng ảnh hưởng nhiều bên. Thay đơn vị, price control, procurement type hoặc trạng thái cần đánh giá các chứng từ đang mở, tồn, kế hoạch, báo cáo và tích hợp có liên quan.

Giữ dấu vết trước/sau, thời điểm hiệu lực và căn cứ quyết định. Không sửa dữ liệu chủ để che một sai lệch chứng từ mà chưa xác định nguyên nhân.

## 14. Bài tập tự đối chiếu

Dùng một vật tư thương mại VT02 độc lập:

- Đơn vị cơ sở chiếc; mua theo hộp, 1 hộp = 8 chiếc.
- Giá mua 400.000 VND/hộp.
- Giá chuẩn 50.000 VND/chiếc, price unit 1.
- Nhận và lập hóa đơn 15 hộp, sau đó bán/xuất/lập hóa đơn 30 chiếc với giá 75.000 VND/chiếc.
- Tồn đầu bằng không; cùng giả định không thuế/phí/chênh lệch và chưa thu/chi tiền.

Hãy trả lời trước khi xem phần đối chiếu:

1. Cần những nhóm view và phạm vi nào để chạy chuỗi?
2. Tính lượng mua theo đơn vị cơ sở, giá trị nhận và tồn cuối.
3. Tính giá vốn, doanh thu/phải thu và phải trả.
4. Nếu giá chuẩn đúng nhưng đơn mua lấy sai giá, có nên sửa Accounting view để đổi giá mua không?
5. Nếu đưa VT02 vào sản xuất nội bộ tại plant khác, chỉ sao chép Purchasing view có đủ không?

### Tự đối chiếu

Cần dữ liệu chung/đơn vị, mua, kho, kế toán theo valuation area và bán theo phạm vi sales/plant liên quan, cùng các dữ liệu tổ chức, đối tác và điều kiện giá riêng phù hợp.

```text
Lượng nhận = 15 × 8 = 120 chiếc.
Giá trị nhận/hóa đơn mua = 15 × 400.000 = 6.000.000 VND.
Lượng tồn cuối = 120 - 30 = 90 chiếc.
Giá trị tồn cuối = 90 × 50.000 = 4.500.000 VND.

Giá vốn = 30 × 50.000 = 1.500.000 VND.
Doanh thu/phải thu = 30 × 75.000 = 2.250.000 VND.
Phải trả chưa thanh toán = Có 6.000.000 VND.
```

Nếu giá mua sai, lần theo nguồn điều kiện/giá trên dòng mua, hiệu lực, đơn vị và đơn vị giá. Không sửa giá chuẩn chỉ để ép một giá thương mại khác.

Sản xuất nội bộ ở plant khác cần đánh giá dữ liệu MRP, thực hiện, định giá/giá thành và các đối tượng BOM/routing/version phù hợp quy trình. Có Purchasing view không tự tạo đủ điều kiện đó.

## 15. Tiêu chí xác nhận material master đủ dùng

Vật tư đủ dùng cho một phạm vi khi các nhóm dữ liệu cần thiết đã có đúng cấp tổ chức, giá trị giữa chúng nhất quán và ca giao dịch đại diện tạo đúng kết quả. Không đánh dấu “đầy đủ toàn bộ” nếu mới kiểm mua tại một plant nhưng chưa kiểm bán hoặc sản xuất ở phạm vi được yêu cầu.

Bằng chứng cần nối từ thuộc tính dữ liệu chủ đến dòng chứng từ, lượng tồn, giá trị và đối tượng kế toán/chi phí liên quan. Khi mối nối này rõ ràng, functional có thể xác định chính xác phần dữ liệu cần bổ sung hoặc sửa, đồng thời giải thích được tác động của một thay đổi đến các phân hệ sử dụng cùng mã vật tư.