# Liên kết shipping point với hoạt động giao hàng

Một đơn bán có đúng khách hàng, vật tư và lượng tồn vẫn có thể chưa tạo được giao hàng nếu hệ thống không xác định được đơn vị phụ trách xuất hàng. Ngược lại, giao hàng tạo được nhưng dùng shipping point không phù hợp có thể dẫn đến lịch chuẩn bị, cách gom giao hoặc phạm vi xử lý kho khác yêu cầu.

SAP functional cần nối được **cấu trúc tổ chức, dữ liệu xác định shipping point và kết quả thực hiện giao hàng**. Việc này giúp phân biệt lỗi quan hệ plant, lỗi dữ liệu chủ, lỗi quy tắc xác định và vấn đề ở bước thực thi kho hoặc ghi nhận xuất kho.

Bài học sử dụng bối cảnh SAP S/4HANA và một quy trình bán hàng từ tồn kho. Các mã và số liệu là giả định học tập. Cách cấu hình, trường dữ liệu và đường dẫn cần đối chiếu với edition, phiên bản cùng môi trường đang dùng; không áp nguyên hướng dẫn này cho SAP Business One hoặc một nền tảng khác.

## 1. Shipping point chịu trách nhiệm gì?

Shipping point là đơn vị tổ chức xử lý và theo dõi hoạt động giao hàng/xuất hàng. Nó có thể đại diện cho một bộ phận xuất hàng, nhóm xử lý có yêu cầu riêng hoặc phạm vi vận hành phù hợp thiết kế, không nhất thiết là một cửa kho duy nhất.

Trong mô hình được SAP mô tả, một plant có thể liên kết với nhiều shipping point và một shipping point có thể phục vụ nhiều plant. Mỗi outbound delivery được xử lý bởi một shipping point. [Nguồn: SAP Learning — tổ chức phục vụ delivery processing](https://learning.sap.com/courses/configuring-delivery-processing-in-sap-s-4hana-sales/maintaining-the-organizational-units-for-delivery-processing_d4f1e693-5e4f-4dce-9f22-ba50d7d12ca6).

Một plant có thể cần hai shipping point vì hàng thông thường và hàng cần thiết bị nâng riêng có cách chuẩn bị hoặc lịch làm việc khác nhau. Ngược lại, hai plant ở gần nhau có thể dùng chung một bộ phận xuất hàng nếu thiết kế cho phép và quy trình thực tế đáp ứng.

Không tạo thêm shipping point chỉ để đổi tên trên phiếu in. Trước hết xác định sự khác biệt cần kiểm soát và các hệ quả đến lịch, quyền, giao hàng, tích hợp cùng vận hành.

## 2. Phân biệt với plant, storage location, route và loading point

| Đối tượng | Câu hỏi chính | Không tự suy |
|---|---|---|
| Plant giao hàng | Hàng được cung ứng từ đơn vị vận hành nào? | Plant và shipping point luôn có cùng mã hoặc quan hệ một-một |
| Storage location | Lượng tồn được ghi nhận ở phần nào của plant? | Shipping point giữ tồn riêng như một storage location |
| Shipping point | Đơn vị nào tổ chức và xử lý xuất hàng? | Chọn shipping point tự đổi quyền sở hữu hàng |
| Loading point | Phân chia điểm xếp hàng trong shipping point theo thiết kế | Mọi loading point cần trở thành shipping point riêng |
| Loading group | Vật tư cần cách/thiết bị xếp hàng nào để phục vụ xác định? | Đây là nơi lưu tồn vật lý |
| Shipping conditions | Yêu cầu giao hàng nào được dùng trong chứng từ? | Luôn lấy từ cùng một vai trò đối tác trong mọi hệ thống |
| Route | Tuyến và dữ liệu vận chuyển liên quan | Có cùng shipping point thì mọi tuyến đều giống nhau |

Shipping point không phải đơn vị định giá hàng tồn. Khi có bút toán xuất kho, tài khoản và giá trị còn phụ thuộc vật tư, phạm vi định giá, loại nghiệp vụ và cấu hình kế toán liên quan. Không giải thích mọi sai tài khoản bằng mã shipping point.

## 3. Hai quan hệ cấu hình cần tách biệt

### 3.1. Quan hệ tổ chức: shipping point được phép phục vụ plant nào?

Ví dụ:

```mermaid
flowchart LR
    P[P100 - plant giao hàng] --> S1[SP01 - xuất hàng thông thường]
    P --> S2[SP02 - xuất hàng cần cẩu]
    P2[P200 - plant khác] --> S3[SP03 - xuất hàng P200]
```

Quan hệ này xác định tổ hợp tổ chức được phép. Nó chưa nói với một dòng đơn bán cụ thể rằng phải chọn SP01 hay SP02.

### 3.2. Quy tắc xác định: dòng đơn được đề xuất shipping point nào?

Trong một thiết kế thường gặp, hệ thống dùng tổ hợp:

```text
Plant giao hàng của dòng
+ shipping conditions có hiệu lực trên đơn
+ loading group có hiệu lực của vật tư
→ shipping point được đề xuất
```

SAP mô tả các tiêu chí này và hoạt động cấu hình Assign Shipping Points. Nguồn shipping conditions có thể phụ thuộc thiết lập loại chứng từ và vai trò đối tác; cần kiểm tra giá trị thực tế trên đơn. [Nguồn: SAP Learning — Determining Shipping Data](https://learning.sap.com/courses/configuring-supply-chain-business-scenarios-in-sap-s4hana-cloud-public-edition/determining-shipping-data_e5cff2ff-9cb7-4fa5-84a7-9632877d83c5).

Không xem đây là công thức duy nhất không thể thay đổi. Tài liệu sản phẩm cũng mô tả khả năng xác định theo plant và các cách dùng tiêu chí khác theo cấu hình. Mục tiêu functional là hiểu quy tắc của môi trường thực tế rồi kiểm thử đúng quy tắc đó. [Nguồn: SAP — Shipping Points](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/5d1bbf53d25ab64ce10000000a174cb4.html?locale=en-US).

### Vì sao phải kiểm tra cả hai?

Có SP02 trong danh sách shipping point chưa chứng minh SP02 đã liên kết đúng plant P100. Có liên kết P100/SP02 cũng chưa chứng minh tổ hợp dữ liệu của VT02 sẽ đề xuất SP02.

Khi dòng đơn không có shipping point, hãy ghi plant, shipping conditions và loading group thực tế rồi đối chiếu với quy tắc. Không thêm ngẫu nhiên một dòng cấu hình chỉ vì tên shipping point trông phù hợp.

## 4. Lần theo nguồn dữ liệu đầu vào

| Đầu vào | Cần kiểm tra | Sai lệch thường gặp |
|---|---|---|
| Plant giao hàng | Giá trị thực tế trên dòng và lý do được chọn | Dòng lấy plant khác với plant functional đang kiểm tra cấu hình |
| Shipping conditions | Giá trị trên đầu đơn, nguồn mặc định và phần ghi đè nếu có | Dữ liệu đối tác hiện tại khác dữ liệu đã lưu trên đơn |
| Loading group | Thuộc tính vật tư trong phạm vi liên quan | Vật tư thiếu nhóm hoặc dùng nhóm không phù hợp thiết bị |
| Loại chứng từ/quy trình | Quy tắc có áp dụng cho dòng này không? | Đang xét một loại dòng hoặc luồng có cách xử lý riêng |
| Quy tắc đề xuất/thay thế | Shipping point chính và các lựa chọn được phép | Có đề xuất đúng nhưng người dùng chọn thay thế không phù hợp |

### 4.1. Đọc chứng từ trước rồi so với dữ liệu chủ

Dữ liệu chủ là nguồn quan trọng, nhưng không tự đại diện cho giá trị đã được lưu trong một đơn cũ. Khi đối chiếu:

1. Xem giá trị thực tế trên dòng/đầu chứng từ.
2. Xác định nguồn và thời điểm giá trị được đưa vào.
3. So với dữ liệu chủ, cấu hình và lịch sử thay đổi có liên quan.
4. Xác định khi nào hệ thống xác định lại, khi nào giữ giá trị đã lưu.

Sửa dữ liệu chủ không tự chứng minh các đơn đang mở đã được cập nhật. Cần kiểm tra hoặc xử lý chúng theo thiết kế.

### 4.2. Giữ đúng mức dòng

Plant và shipping point có thể khác giữa các dòng trong cùng đơn bán. Không nhìn một dòng rồi kết luận toàn bộ đơn thuộc SP01.

Khi xuất dữ liệu để phân tích, giữ số đơn và số dòng, kèm các giá trị đầu vào. Nếu chỉ tổng hợp theo đầu đơn, bạn có thể làm mất khác biệt cần thiết để giải thích các nhánh giao hàng.

## 5. Thiết lập theo một bộ quy tắc đã thống nhất

Giả sử doanh nghiệp cần:

- SP01 xử lý hàng thông thường tại P100.
- SP02 xử lý hàng cần cẩu tại P100.
- Đơn dùng shipping conditions 01 trong tình huống chính.

Bảng quyết định giả định:

| Plant | Shipping conditions | Loading group | Đề xuất |
|---|---|---|---|
| P100 | 01 | L001 — thông thường | SP01 |
| P100 | 01 | L002 — cần cẩu | SP02 |

Các mã L001/L002 và SP01/SP02 chỉ là dữ liệu học tập. Phải dùng danh mục được chuẩn bị trong hệ thống đào tạo.

### 5.1. Định nghĩa shipping point

Trong môi trường có IMG phù hợp, dùng hoạt động định nghĩa shipping point thuộc cấu trúc tổ chức Logistics Execution; ở môi trường dùng công cụ cấu hình khác, mở hoạt động tương ứng theo tài liệu đúng phiên bản.

Duy trì mã, mô tả và những thuộc tính vận hành bắt buộc. Nếu sao chép từ mẫu, kiểm tra các thuộc tính được mang theo, đặc biệt lịch, giờ làm việc, thời gian xử lý và dữ liệu địa điểm có liên quan.

Tên “cần cẩu” chỉ giải thích mục đích. Để chọn SP02 cho vật tư cần cẩu, cần dữ liệu loading group và quy tắc xác định đúng.

### 5.2. Gán shipping point vào plant

Xác nhận P100 liên kết với SP01 và SP02. Trong mô hình IMG tương ứng, quan hệ này được quản lý qua hoạt động Assign Shipping Point to Plant của cấu trúc tổ chức Logistics Execution.

Đọc lại sau lưu. Không gán SP03 của P200 vào P100 chỉ để vượt qua một lỗi của ca thử nếu không có yêu cầu vận hành thực tế cho quan hệ đó.

### 5.3. Duy trì quy tắc xác định

Tìm hoạt động Assign Shipping Points trong nhóm xác định shipping point của môi trường. Với IMG tương ứng, nhóm chức năng thuộc:

```text
Logistics Execution
→ Shipping
→ Basic Shipping Functions
→ Shipping Point and Goods Receiving Point Determination
→ Assign Shipping Points
```

Nhập các tổ hợp đã được quyết định, lưu và đọc lại. Đối chiếu với plant, shipping conditions và loading group của dữ liệu thử, không chỉ với bảng thiết kế trên giấy.

Cấu hình tổ chức và cấu hình xác định là các phần riêng cần kiểm tra. Với quy trình stock transport order có giao hàng, SAP cũng mô tả các điều kiện bổ sung về dữ liệu shipping và chứng từ; không mang nguyên bộ quy tắc bán hàng sang đó rồi coi đã hoàn tất. [Nguồn: SAP — điều kiện stock transport order có delivery](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/91b21005dded4984bcccf4a69ae1300c/bd60bd534f22b44ce10000000a174cb4.html).

### 5.4. Chuẩn bị dữ liệu và quyền

Kiểm tra vật tư VT01/VT02 có loading group đúng và đủ dữ liệu cho plant, khách hàng đủ điều kiện bán, đơn có shipping conditions dự kiến. Tài khoản cần quyền phù hợp để xử lý các shipping point của bài.

Không tự mở rộng quyền hoặc cấu hình để thử nhiều tổ chức. Khi phạm vi đã được giao, người phụ trách hệ thống/quyền xử lý phần thiếu theo tác vụ và shipping point cụ thể.

## 6. Liên hệ với lịch giao hàng

Shipping point có thể tham gia xác định thời gian chuẩn bị, xếp hàng và lịch làm việc theo thiết kế scheduling. Route có các dữ liệu vận chuyển liên quan, nên ngày đến khách hàng không do shipping point quyết định một mình.

Tài liệu SAP phân biệt loading time, pick/pack time, transportation lead time và transit time. Điều kiện về lịch cùng giờ làm việc ảnh hưởng cách tính các mốc. [Nguồn: SAP — Transportation and Delivery Scheduling](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/c7894a248ca14f74aca67f97528e5ad7/9dbdba53422bb54ce10000000a174cb4.html).

Khi SP01 và SP02 có lịch khác nhau, cùng một ngày khách hàng yêu cầu có thể tạo các mốc chuẩn bị hoặc xuất khác nhau. Cần kiểm tra:

- Ngày khách hàng yêu cầu và ngày được xác nhận.
- Ngày cần có hàng, xếp hàng và ghi nhận xuất kho.
- Lịch áp dụng và đơn vị thời gian của quy tắc.
- Route, thời gian vận chuyển và tình trạng khả dụng.

Không sửa trực tiếp ngày trên chứng từ để che việc shipping point được xác định sai. Trước hết giải thích vì sao lịch cho kết quả hiện tại, sau đó điều chỉnh dữ liệu hoặc quy tắc nếu cần.

Một yêu cầu “SP02 không làm việc ngày nghỉ” cần được kiểm chứng bằng dữ liệu ngày cụ thể và kỳ vọng đã tính theo lịch của môi trường. Tên SP02 hoặc một trường lịch có giá trị chưa đủ chứng minh toàn bộ các mốc được xác định đúng.

## 7. Shipping point và việc tách delivery

Trong quy trình thông thường, một delivery có một shipping point phụ trách. Đơn có các dòng cần shipping point khác nhau sẽ cần các lần xử lý giao hàng tương ứng; cùng shipping point cũng chưa bảo đảm tất cả dòng được gom vào một delivery vì còn những tiêu chí khác.

SAP mô tả các tiêu chí giao hàng như shipping point, ngày đến hạn và địa chỉ nhận hàng trong ví dụ gom chứng từ. [Nguồn: SAP Learning — delivery and shipping process](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/describing-the-delivery-and-shipping-process-step_b8c0ea01-ccac-4ff6-8ee7-8aeaddac72ac).

Khi kiểm thử, chọn các dòng hàng vận chuyển thực sự thuộc quy tắc đang xét. Một số loại dòng hoặc copy requirement có cách kiểm tra khác; SAP có tài liệu về trường hợp các dòng khác shipping point vẫn được đưa vào cùng delivery do loại dòng và điều kiện sao chép. Không sửa cấu hình tách/gom chỉ từ một kết quả mà chưa đọc ngữ cảnh dòng. [Nguồn: SAP KBA 3636570 — trường hợp đặc thù khi kiểm tra shipping point](https://userapps.support.sap.com/sap/support/knowledge/en/3636570).

Tách delivery không tự quyết định phải tách hóa đơn theo cùng số lượng chứng từ. Cách lập hoặc gom hóa đơn có quy tắc riêng. Trong bài dưới đây, ta chủ động lập hai hóa đơn để dễ đối chiếu từng nhánh, không coi đó là hệ quả bắt buộc của hai shipping point.

## 8. Thực hành: một đơn bán có hai nhu cầu xếp hàng

### 8.1. Bộ dữ liệu

| Dữ kiện | VT01 | VT02 |
|---|---:|---:|
| Plant/storage location | P100/S001 | P100/S001 |
| Loading group | L001 — thông thường | L002 — cần cẩu |
| Tồn đầu | 20 chiếc | 5 chiếc |
| Giá vốn giả định | 100.000 VND/chiếc | 500.000 VND/chiếc |
| Lượng đặt bán | 10 chiếc | 2 chiếc |
| Giá bán | 150.000 VND/chiếc | 700.000 VND/chiếc |
| Shipping point kỳ vọng | SP01 | SP02 |

Dữ liệu chung: mã công ty C100, khách hàng KH01, shipping conditions 01, VND. Dòng 10 của SO01 là VT01; dòng 20 là VT02.

Giả định cho ca thử:

1. Hai vật tư là hàng tồn có định giá, thuộc loại dòng vận chuyển thông thường và quy tắc kiểm tra shipping point đã xác nhận.
2. Đủ tồn khả dụng, các ngày giao đủ điều kiện, không có chặn tín dụng/giao hàng hoặc thiếu dữ liệu khác.
3. Cho phép tách thực hiện theo hai shipping point; không có yêu cầu giao toàn bộ làm thay đổi ca.
4. Không có thuế, phí, chiết khấu, ngoại tệ, hàng trả lại hoặc nghiệp vụ khác.
5. Giá vốn giữ nguyên như bảng. Không có yếu tố định giá làm phát sinh chênh lệch ngoài bài.
6. Chưa thu tiền; hai hóa đơn đều thuộc loại cần ghi nhận kế toán.
7. Kho của bài dùng quy trình được phép trong môi trường; nếu có WMS/EWM, giảng viên cung cấp các bước và trạng thái cần hoàn tất.

Cả hai vật tư cùng nằm ở P100/S001, nhưng được xử lý bởi shipping point khác nhau. Đây là bằng chứng rõ rằng shipping point không phải nơi giữ lượng tồn thay storage location.

### 8.2. Tạo SO01 và xác nhận đầu vào

Tạo đơn với hai dòng và giá bán nêu trên. Trước lưu:

- Kiểm tra plant P100 trên cả hai dòng.
- Kiểm tra shipping conditions 01 có hiệu lực trên đơn.
- Đối chiếu loading group của từng vật tư.
- Quan sát shipping point thực tế: dòng 10 SP01, dòng 20 SP02.
- Kiểm tra ngày, lượng xác nhận và dữ liệu giao hàng khác.

Lưu, mở lại và ghi số đơn thực tế. Nếu shipping point khác kỳ vọng, dừng phân tích tại đầu vào và quy tắc; chưa tạo delivery với một giá trị tùy ý để làm tiếp.

### 8.3. Tạo delivery cho SP01

Dùng chức năng tạo delivery với tham chiếu SO01 và phạm vi SP01. Trong bộ điều kiện đã chọn, delivery DL01 phải chứa dòng VT01, lượng 10 chiếc; VT02 chưa thuộc lần xử lý này.

Đọc nhật ký/kết quả chọn dòng. Nếu dòng 20 không được đưa vào vì shipping point khác, đó là hành vi mong đợi của ca này, không phải bị mất dòng.

Tạo delivery chưa chứng minh đã xuất hàng. Hoàn tất bước kho và goods issue theo bài, rồi kiểm tra:

```text
VT01 tồn còn = 20 - 10 = 10 chiếc.
Giá trị xuất VT01 = 10 × 100.000 = 1.000.000 VND.
VT02 vẫn còn 5 chiếc trước nhánh SP02.
```

Bút toán minh họa của lần xuất:

| Tài khoản theo chức năng | Nợ | Có |
|---|---:|---:|
| Giá vốn VT01 | 1.000.000 | — |
| Hàng tồn kho | — | 1.000.000 |

Số hiệu và số dòng thực tế phụ thuộc thiết kế kế toán. Không coi SP01 là căn cứ duy nhất xác định tài khoản này.

### 8.4. Tạo delivery cho SP02

Thực hiện lần giao DL02 với SP02 cho VT02, lượng 2 chiếc. Kiểm tra đúng dòng nguồn và hoàn tất điều kiện xếp hàng/kho trước goods issue.

```text
VT02 tồn còn = 5 - 2 = 3 chiếc.
Giá trị xuất VT02 = 2 × 500.000 = 1.000.000 VND.
```

Bút toán theo chức năng: Nợ giá vốn 1.000.000 VND, Có hàng tồn 1.000.000 VND.

Trong document flow, SO01 có hai nhánh DL01 và DL02. Kiểm tra shipping point trên đầu từng delivery cùng liên kết đến dòng đơn tương ứng. Trạng thái xử lý kho và xuất kho cần được xác nhận riêng cho từng nhánh.

### 8.5. Lập hóa đơn và đối chiếu tổng

Theo cách tổ chức bài, lập hóa đơn riêng cho mỗi lần giao, bảo đảm tham chiếu đúng và đã ghi nhận kế toán.

```text
Hóa đơn VT01 = 10 × 150.000 = 1.500.000 VND.
Hóa đơn VT02 = 2 × 700.000 = 1.400.000 VND.
Tổng doanh thu/phải thu = 2.900.000 VND.
Tổng giá vốn = 2.000.000 VND.
```

Bút toán hóa đơn gộp theo chức năng để đối chiếu:

| Tài khoản | Nợ | Có |
|---|---:|---:|
| Phải thu KH01 | 2.900.000 | — |
| Doanh thu | — | 2.900.000 |

Bảng này tổng hợp hai hóa đơn, không yêu cầu hệ thống tạo đúng một chứng từ kế toán duy nhất.

Kết quả tồn cuối:

| Vật tư | Lượng | Giá trị theo giả định |
|---|---:|---:|
| VT01 | 10 chiếc | 1.000.000 VND |
| VT02 | 3 chiếc | 1.500.000 VND |
| Tổng giá trị | Không cộng hai vật tư thành một lượng vật tư | 2.500.000 VND |

Giá trị tồn đầu 4.500.000 VND trừ giá vốn 2.000.000 VND bằng tồn cuối 2.500.000 VND. Doanh thu trừ giá vốn là 900.000 VND trong mô hình giản lược, chưa phải lợi nhuận ròng.

## 9. Bản đồ bằng chứng cần giữ

```mermaid
flowchart LR
    M[Dữ liệu KH, vật tư và plant] --> S[SO01]
    R[Quan hệ tổ chức và quy tắc xác định] --> S
    S --> A[Dòng 10 - SP01]
    S --> B[Dòng 20 - SP02]
    A --> D1[DL01 - VT01]
    B --> D2[DL02 - VT02]
    D1 --> G1[Xuất kho và kế toán giá vốn]
    D2 --> G2[Xuất kho và kế toán giá vốn]
    D1 --> I1[Hóa đơn 1 và kế toán phải thu]
    D2 --> I2[Hóa đơn 2 và kế toán phải thu]
```

Hồ sơ thực hành cần cho phép đi từ quy tắc đến kết quả và ngược từ delivery về lý do chọn shipping point.

| Lớp | Bằng chứng |
|---|---|
| Tổ chức | P100 liên kết SP01/SP02 |
| Quy tắc | Các tổ hợp 01/L001/P100 và 01/L002/P100 |
| Dữ liệu | Giá trị có hiệu lực trên SO01 và vật tư |
| Chứng từ | Số đơn/dòng, số delivery và shipping point thực tế |
| Thực thi | Trạng thái kho, goods issue và lượng đã ghi nhận |
| Kế toán | Giá vốn/tồn, doanh thu/phải thu và tham chiếu |
| Lịch | Những ngày được xác nhận và nguồn quy tắc nếu có kiểm thử lịch |

Giữ đầy đủ khóa nguồn, đích cùng phạm vi hệ thống. Một ảnh tên SP01 không chứng minh được vì sao hệ thống chọn nó hoặc delivery đã xử lý xong.

## 10. Kiểm thử cả đường đúng và sai

Các ca dưới đây độc lập hoặc cần dữ liệu riêng, trừ ca chuỗi được ghi rõ. Không sửa dữ liệu chủ dùng chung rồi để ảnh hưởng bài học của người khác.

| Ca | Đầu vào/biến thể | Kết quả cần kiểm chứng |
|---|---|---|
| T01 | 01/L001/P100 | Đề xuất SP01 |
| T02 | 01/L002/P100 | Đề xuất SP02 |
| T03 | Thiếu một dữ kiện mà quy tắc đang yêu cầu | Thông báo hoặc trạng thái thiếu rõ ràng; không tự chọn shipping point không có căn cứ |
| T04 | Dòng xác định plant khác P100 | Đối chiếu quy tắc cho plant thực tế, không áp hàng P100 |
| T05 | Hai dòng như SO01 | Các nhánh delivery phù hợp quy tắc transport-relevant của ca |
| T06 | Cùng shipping point nhưng một tiêu chí gom khác | Không kết luận chắc chắn một delivery; giải thích theo quy tắc gom/tách |
| T07 | Shipping point thay thế được cấu hình và cho phép | Chọn được đúng phạm vi; lịch và tổ chức vẫn phù hợp |
| T08 | Giá trị không được phép cho tổ hợp | Hành vi từ chối hoặc kiểm tra đúng thiết kế |
| T09 | Đổi dữ liệu liên quan sau khi đã có delivery | Xác định rõ tác động lên đơn cũ/delivery; không giả định tự cập nhật lịch sử |
| T10 | Lịch SP01/SP02 khác nhau | Mốc xử lý khớp dữ liệu ngày và quy tắc đã chốt |

Nếu có cấu hình xác định chỉ theo plant, T03 phải chọn đúng trường thực sự bắt buộc của cấu hình đó. Không viết một kỳ vọng lỗi cho trường mà quy tắc môi trường không sử dụng.

## 11. Phân tích lỗi theo chuỗi, không theo tên trường cuối

### Không xác định được shipping point

Kiểm tra plant trên dòng, shipping conditions trên đơn, loading group đúng phạm vi và tổ hợp cấu hình. Sau đó kiểm tra các điều kiện loại chứng từ/dòng, mở rộng hoặc tích hợp nếu có.

Không coi dữ liệu chủ hiện tại là bằng chứng duy nhất. Xác định giá trị đã vào chứng từ khi tạo và những thay đổi sau đó.

### Có shipping point nhưng không tạo được delivery

Shipping point đúng mới là một điều kiện. Kiểm tra thêm ngày đến hạn, lượng đủ điều kiện, chặn xử lý, trạng thái dòng, quyền và thông báo cụ thể. Không sửa shipping point nếu lỗi thực tế là thiếu lượng xác nhận hoặc ngày chọn chưa phù hợp.

### Một dòng không vào delivery

Đọc nhật ký chọn dòng, shipping point từng dòng và tính liên quan vận chuyển. Nếu dòng cần shipping point khác trong ca chuẩn, tạo nhánh phù hợp theo thiết kế. Nếu là loại dòng đặc biệt, kiểm tra copy requirement và tài liệu đúng môi trường.

### Delivery đã tạo với shipping point không phù hợp

Không mặc định có thể đổi shipping point trực tiếp trên delivery. Xác định trạng thái hiện tại, chứng từ sau và phương án xử lý hợp lệ. Nếu cần hủy/xóa rồi tạo lại, phải đánh giá goods issue, tác vụ kho và hóa đơn trước; không đưa ra thao tác xóa chung cho mọi trạng thái.

### Kế toán khác kỳ vọng

Đi từ chứng từ xuất kho/hóa đơn đến bút toán, kiểm tra vật tư, plant, định giá và loại nghiệp vụ. Shipping point tổ chức hoạt động giao hàng; sai giá vốn hoặc tài khoản có thể nằm ở một quan hệ khác.

## 12. Đánh giá tác động khi đổi quy tắc

Trước khi chuyển L002 từ SP02 sang SP01, cần hiểu lý do. Có phải thiết bị và đội vận hành thực tế đã chuyển không, hay chỉ muốn giảm số delivery?

Đánh giá ít nhất:

- Đơn mới và đơn đang mở sẽ giữ hay xác định lại giá trị nào.
- Delivery đã tạo và tác vụ kho có bị ảnh hưởng không.
- Lịch, giờ làm việc, nguồn route và ngày xác nhận có thay đổi không.
- Quyền, lựa chọn lọc, xử lý theo nhóm và thông điệp cho WMS/EWM có nhận diện mới không.
- Báo cáo năng suất, phiếu in và trách nhiệm vận hành có cần cập nhật không.

Dùng dữ liệu thử cùng ca hồi quy phù hợp trước khi áp dụng vào quy trình. Không đổi toàn bộ vật tư sang một loading group chung chỉ để hệ thống gom giao nếu điều đó làm mất yêu cầu xếp hàng thực tế.

## 13. Bài tập tự đối chiếu

Dùng một bộ dữ liệu độc lập:

- Plant P300 có SP31 và SP32.
- Shipping conditions của đơn là 01.
- Loading group L001 → SP31; L002 → SP32 theo bảng quyết định đã xác nhận.
- Dòng 10: VT03, L001, bán 6 chiếc, giá bán 200.000 VND/chiếc, giá vốn 120.000 VND/chiếc.
- Dòng 20: VT04, L002, bán 3 chiếc, giá bán 400.000 VND/chiếc, giá vốn 250.000 VND/chiếc.
- Cùng giả định dòng vận chuyển thông thường, đủ điều kiện giao, không thuế/phí/chênh lệch và chưa thu tiền.

Hãy trả lời trước khi xem phần đối chiếu:

1. Shipping point kỳ vọng của từng dòng là gì?
2. Có thể kết luận hai dòng cùng plant sẽ vào một delivery không?
3. Cần kiểm tra gì nếu dòng 20 thực tế chọn SP31?
4. Sau khi giao và hóa đơn đủ lượng, tổng doanh thu/phải thu và giá vốn là bao nhiêu?
5. Nếu hàng đã có delivery, sửa loading group hiện tại có chứng minh delivery đó đã đổi shipping point không?

### Tự đối chiếu

Dòng 10 kỳ vọng SP31; dòng 20 kỳ vọng SP32. Cùng plant không đủ để gom hai dòng vào một delivery; trong bộ điều kiện chuẩn đã chọn, cần xử lý theo hai shipping point.

Nếu dòng 20 chọn SP31, kiểm tra plant và shipping conditions thực tế trên đơn, loading group có hiệu lực, giá trị do người dùng thay thế và quy tắc đang triển khai. Không chỉ nhìn mô tả vật tư rồi thêm một dòng cấu hình khác.

```text
Doanh thu VT03 = 6 × 200.000 = 1.200.000 VND.
Doanh thu VT04 = 3 × 400.000 = 1.200.000 VND.
Tổng doanh thu/phải thu = 2.400.000 VND.

Giá vốn VT03 = 6 × 120.000 = 720.000 VND.
Giá vốn VT04 = 3 × 250.000 = 750.000 VND.
Tổng giá vốn = 1.470.000 VND.
```

Sửa loading group trong dữ liệu chủ không chứng minh delivery đã tạo được đổi theo. Cần kiểm tra từng đối tượng, trạng thái và thiết kế xác định lại; giữ lịch sử nghiệp vụ đã ghi nhận.

## 14. Tiêu chí xác nhận liên kết hoạt động đúng

Shipping point cần được xác định từ đúng dữ liệu và quan hệ tổ chức, đưa vào đúng nhánh delivery và hỗ trợ lịch cùng hoạt động xuất hàng đã thống nhất. Khi kiểm thử, phải giải thích được cả lựa chọn shipping point lẫn lượng thực hiện, trạng thái kho và các chứng từ giá trị phát sinh sau đó.

Bằng chứng này giúp functional xác định một lỗi thuộc dữ liệu đầu vào, quy tắc đề xuất, cấu trúc tổ chức hay một bước xử lý sau. Nó cũng giúp tránh sửa shipping point để che một vấn đề tồn kho, lịch hoặc kế toán có nguyên nhân khác.