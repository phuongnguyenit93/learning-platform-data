# Lập cấu trúc công ty, nhà máy, tổ chức mua và đơn vị bán trên mẫu triển khai

Cấu trúc tổ chức quyết định một giao dịch thuộc phạm vi kế toán nào, vật tư được quản lý tại đâu, đơn vị nào mua và đơn vị nào bán. Nếu chỉ tạo các mã mà thiếu quan hệ, quy trình có thể dừng khi mua, giao hàng hoặc ghi sổ; nếu gán sai, giao dịch có thể chạy nhưng lượng và giá trị đi vào phạm vi không mong muốn.

Trong SAP S/4HANA Cloud Public Edition dùng SAP Central Business Configuration, viết tắt CBC, cấu trúc được xây dựng dựa trên phạm vi và mẫu nội dung mà môi trường cung cấp. Functional cần chuyển mô hình doanh nghiệp thành **các đơn vị, quan hệ và dữ liệu tham số rõ ràng**, rà soát ở trạng thái có thể chỉnh sửa, rồi triển khai cùng kiểm chứng bằng chứng từ.

Bài học dùng một công ty có hai plant, một tổ chức mua phục vụ cả hai và một phạm vi bán hàng. Các mã cùng số liệu là giả định học tập, không phải mẫu quốc gia hoặc ID bắt buộc của SAP. Trước thao tác, phải xác nhận release, workspace, deployment target và quyền được cấp cho bài.

## 1. Phân biệt tên doanh nghiệp với đối tượng tổ chức SAP

Từ “công ty” trong trao đổi hằng ngày có thể chỉ cả tập đoàn, pháp nhân, công ty con hoặc một nhóm vận hành. Cần ánh xạ theo mục đích, không chỉ theo tên gọi.

| Đối tượng | Vai trò cần hiểu trong bài | Không tự đồng nhất |
|---|---|---|
| Company | Đối tượng tổ chức tài chính có ý nghĩa theo thiết kế và quan hệ với company code | Không mặc định cùng mã hoặc một-một với mọi company code |
| Company code | Đơn vị kế toán độc lập trong mô hình, dùng để ghi nhận và lập báo cáo theo phạm vi | Không phải client hoặc plant |
| Plant | Đơn vị logistics/vận hành cho mua, tồn, kế hoạch, sản xuất hoặc cung ứng | Không chỉ là nhà máy sản xuất |
| Storage location | Phân chia lượng tồn trong một plant | Không tự là đơn vị kế toán hoặc vị trí bin chi tiết |
| Purchasing organization | Phạm vi chịu trách nhiệm mua và điều kiện mua theo thiết kế | Không phải purchasing group hay cost center |
| Sales organization | Phạm vi tổ chức chịu trách nhiệm bán trong mô hình | Không phải toàn bộ sales area |
| Distribution channel | Chiều phân biệt kênh phân phối | Không phải route vận chuyển |
| Division | Chiều phân loại/ngành hàng theo mô hình bán | Không thay plant giao hàng |
| Shipping point | Đơn vị xử lý giao hàng/xuất hàng | Không phải storage location giữ tồn |

Một company code thường được dùng để thể hiện phạm vi kế toán của một thực thể theo thiết kế, nhưng không chọn mô hình pháp nhân chỉ từ một quy tắc tên. Chủ tài chính cùng nhóm triển khai phải xác nhận ánh xạ doanh nghiệp–company–company code và những quyết định liên quan.

## 2. Hiểu đúng mẫu triển khai trong CBC

Set Up Organizational Structure hỗ trợ mô hình hóa bằng đơn vị/mẫu định trước và phạm vi đã chọn. Công cụ có thể gợi ý các đơn vị tiếp theo cùng kiểm tra những đối tượng và quan hệ bắt buộc. Nó không tự quyết mô hình nghiệp vụ phù hợp cho doanh nghiệp. [Nguồn: SAP — tổng quan Set Up Organizational Structure](https://help.sap.com/doc/sap-central-business-configuration-overview/SHIP3.0/en-US/SAP_Central_Business_Configuration_Overview.pdf).

Mẫu triển khai không phải:

- Một sơ đồ để sao chép mọi mã minh họa vào doanh nghiệp.
- Toàn bộ dữ liệu chủ vật tư, nhà cung cấp và khách hàng.
- Bằng chứng mọi quan hệ tùy chọn đã được thiết lập.
- Bảo đảm mọi yêu cầu kế toán, kế hoạch và giao hàng đã đúng chỉ vì cấu trúc hợp lệ.

Mẫu cung cấp khung cùng nội dung phụ thuộc; functional phải điền đúng phạm vi và kiểm kết quả. Loại đơn vị được công cụ gợi ý có thể thay đổi theo scope, country/region và phiên bản.

### Có sơ đồ chưa đồng nghĩa đã triển khai

Phân biệt các mốc:

```text
Mô hình doanh nghiệp đã thống nhất
→ cấu trúc nháp trong workspace
→ đơn vị/quan hệ được xác nhận
→ scope và cấu trúc được triển khai/activate tại target
→ cấu hình chi tiết, dữ liệu và bước tại đích hoàn tất
→ giao dịch được kiểm chứng.
```

Không dùng ảnh sơ đồ CBC làm bằng chứng plant đã dùng được trong test nếu nội dung chưa đến target phù hợp.

## 3. Chuẩn bị mô hình doanh nghiệp trên giấy hoặc bảng

Trước tạo mã, hỏi:

1. Có bao nhiêu đơn vị kế toán và thuộc country/region nào trong scope?
2. Mỗi địa điểm vận hành thuộc company code nào?
3. Cần tách plant vì kế hoạch, sản xuất, logistics hay định giá theo thiết kế nào?
4. Những phần tồn nào cần storage location riêng?
5. Mua tập trung cho nhiều plant trong một company code hay mua xuyên company code?
6. Bán qua tổ chức, kênh và division nào; plant nào được cung ứng cho từng distribution chain?
7. Shipping point nào xử lý mỗi nguồn giao hàng?
8. Hệ thống ngoài, quyền, báo cáo và dữ liệu chủ cần nhận diện mã nào?

Không dùng địa chỉ vật lý làm quy tắc duy nhất. Hai tòa nhà có thể không cần hai plant nếu mục tiêu chỉ là tách lượng tại hai storage location theo thiết kế. Ngược lại, cùng địa chỉ không chứng minh mọi hoạt động phải dùng chung plant nếu nhu cầu vận hành đòi tách.

### Mẫu phiếu cho từng đơn vị

```text
Loại đơn vị:
Mã dự kiến và tên:
Country/region, phạm vi áp dụng:
Mục đích kinh doanh:
Đơn vị cha/quan hệ cần có:
Thuộc tính bắt buộc và nguồn xác nhận:
Phạm vi mua/bán/kho/sản xuất liên quan:
Dữ liệu chủ và hệ thống ngoài cần chuẩn bị:
Người xác nhận:
Ca kiểm thử:
```

Tách mã và tên. Đổi mô tả không làm thay đổi danh tính hoặc quan hệ tổ chức; cùng tên cũng không chứng minh hai mã là cùng đối tượng.

## 4. Bộ cấu trúc minh họa

### 4.1. Danh mục đơn vị

| Loại | Mã | Tên/mục đích |
|---|---|---|
| Company | K100 | Công ty được ánh xạ theo mô hình tài chính của bài |
| Company code | C100 | Phạm vi kế toán, tiền tệ giả định VND |
| Plant | P110 | Cơ sở tiếp nhận và sản xuất theo phạm vi đã chọn |
| Plant | P120 | Trung tâm phân phối |
| Storage location | S001 tại mỗi plant | Kho hàng của plant tương ứng |
| Purchasing organization | O100 | Mua cho cả P110 và P120 trong C100 |
| Sales organization | S100 | Đơn vị bán thuộc C100 |
| Distribution channel | 10 | Kênh bán trong bài |
| Division | 00 | Division được lớp học chuẩn bị |
| Shipping point | SP11 | Xử lý giao từ P110 |
| Shipping point | SP12 | Xử lý giao từ P120 |

Country/region là nước được chọn hợp lệ cho bài, không suy từ mã hoặc tên. P110 có mục đích sản xuất nhưng ca số liệu chính bên dưới chỉ kiểm mua–bán; nhánh sản xuất cần dữ liệu và ca riêng.

### 4.2. Ma trận quan hệ

| Quan hệ | Giá trị mục tiêu | Ý nghĩa kiểm chứng |
|---|---|---|
| Company code–company | C100 → K100 theo mô hình được xác nhận | Dữ liệu tài chính dùng đúng thực thể thiết kế |
| Plant–company code | P110 → C100; P120 → C100 | Logistics thuộc phạm vi kế toán mong đợi |
| Storage location trong plant | P110/S001; P120/S001 | Tồn hai plant được phân biệt bằng đủ khóa |
| Purchasing organization–company code | O100 → C100 trong mô hình mua của bài | Phạm vi mua trong cùng company code |
| Purchasing organization–plant | O100 phục vụ P110 và P120 | Đơn vị mua được dùng cho cả hai plant |
| Sales organization–company code | S100 → C100 | Bán hàng nối với phạm vi kế toán |
| Distribution chain–plant | S100/10 → P110 và P120 | Plant được phép cung ứng cho tổ hợp bán |
| Sales area hợp lệ | S100/10/00 | Tổ hợp thương mại của đơn bán |
| Shipping point–plant | SP11–P110; SP12–P120 | Đơn vị giao hàng được phép cho nguồn tương ứng |

Không chỉ vẽ cây rồi bỏ ma trận. Một số quan hệ nhiều phía hoặc nhiều lần gán khó nhìn trên dạng cây, trong khi bảng giúp kiểm từng tổ hợp.

## 5. Thiết kế tổ chức mua đúng loại mô hình

Trong ví dụ, O100 mua cho hai plant cùng C100, nên là mô hình cross-plant purchasing organization trong cùng company code. Gán O100 với C100 không tự chứng minh O100 đã phục vụ cả hai plant.

SAP phân biệt purchasing organization phục vụ một plant, nhiều plant cùng company code hoặc các plant ở nhiều company code, với các quan hệ khác nhau. Đối với mô hình xuyên company code, không dùng lại máy móc quan hệ company code của mô hình một công ty. [Nguồn: SAP Learning — Organizational Elements in Purchasing](https://learning.sap.com/courses/implementing-sap-s-4hana-cloud-public-edition-sourcing-and-procurement/identifying-organizational-elements-in-purchasing_d9e3283b-401a-4660-9b40-d27133d15b89).

| Nhu cầu | Quan hệ cần khảo sát |
|---|---|
| Mua cho một plant | Purchasing organization với company code và plant phù hợp |
| Mua cho nhiều plant cùng công ty | Purchasing organization với company code và từng plant cần phục vụ |
| Mua xuyên company code | Cách tổ chức mua chung và các plant theo mô hình được hỗ trợ |
| Dùng điều kiện/hợp đồng tham chiếu | Quan hệ reference purchasing organization, khác vai trò mua vận hành |

Không tạo purchasing organization mới cho mỗi người mua. Purchasing group phục vụ trách nhiệm tác nghiệp và cần được thiết kế riêng theo mục đích. Không suy một cây hiển thị purchasing organization là đủ mô tả mọi vai trò mua.

## 6. Thiết kế đơn vị bán và nguồn giao

Sales area là tổ hợp sales organization, distribution channel và division. Distribution chain là sales organization + distribution channel. Hai tổ hợp không có cùng khóa nên phải ghi rõ trong thiết kế.

Ví dụ:

```text
Sales area: S100 / 10 / 00.
Distribution chain: S100 / 10.
Plant cung ứng: P110 hoặc P120 theo quan hệ và dữ liệu chứng từ.
```

Plant không phải thành phần thứ tư của sales area. Nó được dùng ở dòng giao dịch và nối với distribution chain theo quan hệ thích hợp.

SAP cung cấp hoạt động gán sales organization–distribution channel–plant trong bối cảnh Public Edition; cần dùng đường đi áp dụng với công cụ cấu hình của môi trường. [Nguồn: SAP Help — Assign Sales Organization–Distribution Channel to Plant](https://help.sap.com/docs/s4hana-best-practices/setting-up-customer-returns-bkp/assign-sales-organization-distribution-channel-distribution-chain-to-plant).

### Recommended delivery plant khác với mọi lần giao thực tế

Một quan hệ plant đề xuất theo công cụ/mẫu không có nghĩa mọi dòng bán luôn giao từ plant đó. Cần kiểm nguồn mặc định, dữ liệu khách hàng/vật tư, các quy tắc và giá trị thực tế trên dòng.

Đừng thay quan hệ tổ chức để giải thích một dòng đơn bị mặc định sai nếu bản thân dữ liệu chọn plant chưa đúng. Giữ sự khác biệt giữa **được phép dùng** và **được đề xuất trong giao dịch**.

### Shipping point là bước nối riêng

SP11/SP12 cần quan hệ tổ chức và quy tắc xác định phù hợp với dữ liệu plant, shipping conditions/loading group theo thiết kế. Có plant thuộc S100/10 chưa chứng minh delivery có thể được tạo và xuất.

Không dùng shipping point để thay storage location. Hàng tồn vẫn phải vào/ra đúng tổ hợp plant–storage location cùng các chiều tồn có liên quan.

## 7. Chuẩn bị điều kiện trong CBC

Trước mở Set Up Organizational Structure:

- Xác nhận đúng Public Edition, release/content, workspace và target.
- Xác nhận scope/quốc gia và giai đoạn triển khai phù hợp.
- Các quyết định tài chính nền cần cho bước hiện tại đã được chốt theo tài liệu.
- Người thực hiện có tác vụ cần thiết; người rà soát có hồ sơ mô hình cùng quan hệ.
- Danh mục mã/tên và thuộc tính bắt buộc đã được chuẩn bị theo quy tắc của workspace.

Công cụ có thể hạn chế mã hoặc gợi ý cấu trúc khác giữa evaluation và implementation. Dùng quy tắc hiện trên môi trường cùng documentation; không lấy mã trong ảnh demo làm quy tắc chung.

Một số trường được xác định hoặc chỉ đọc theo lựa chọn country/company và mẫu. Khi thấy giá trị không đúng nhu cầu, kiểm lại nguồn cùng thiết kế trước; không tìm cách sửa ở một màn hình khác để làm hai nơi mâu thuẫn.

## 8. Lập cấu trúc nháp theo thứ tự phụ thuộc

### Bước 1 — Tạo/kiểm tra company và company code

Tạo hoặc chọn đối tượng company phù hợp mô hình, rồi tạo C100 với tên, country cùng dữ liệu bắt buộc. Xác nhận quan hệ C100/K100 theo chức năng công cụ cung cấp.

Rà soát tiền tệ và các thuộc tính tài chính liên quan theo dữ liệu đã chốt. Đừng đổi country để có một giá trị mẫu giống mong muốn. Nếu cần sửa một quyết định nền, xác định nơi và điều kiện của quyết định đó trước khi xác nhận đơn vị.

### Bước 2 — Tạo P110 và P120 thuộc C100

Tạo hai plant theo mục đích của bài, nhập các thuộc tính yêu cầu. Kiểm tra đúng đơn vị cha/company code và country phù hợp thiết kế được hỗ trợ.

Không mặc định plant ở nước khác company code là cấu trúc thông thường đã sẵn sàng. Nếu có nhu cầu đó, phải kiểm scope, điều kiện và quy trình foreign plant hoặc phương án tương ứng theo phiên bản.

### Bước 3 — Tạo storage location theo từng plant

Tạo S001 ở P110 và S001 ở P120. Từng tổ hợp có tên/mục đích được kiểm riêng.

P110/S001 và P120/S001 không được gộp thành một kho chung chỉ vì trùng mã S001. Giữ plant trong biểu mẫu nhập dữ liệu, báo cáo, key mapping và ca kiểm thử.

### Bước 4 — Tạo và liên kết O100

Tạo purchasing organization hoặc dùng đơn vị đa gán phù hợp công cụ. Thiết lập quan hệ với C100 theo mô hình đã chọn và với cả P110/P120.

Xem danh sách quan hệ sau thao tác; không suy đường nối từ một plant đã tự tạo quan hệ tới plant còn lại. Nếu công cụ có các quan hệ đề xuất, so chúng với ma trận thay vì chấp nhận theo mặc định.

### Bước 5 — Tạo S100 và các chiều bán

Tạo sales organization thuộc C100, dùng distribution channel 10 và division 00 theo phạm vi. Thiết lập sales area cùng các quan hệ cần để bán/giao từ P110 và P120 theo cách công cụ cho phép.

Nếu một quan hệ hoặc activity được thực hiện ở bước cấu hình chi tiết sau, ghi rõ mục cần hoàn tất. Không tự đánh dấu đã đủ chỉ vì S100 xuất hiện trên sơ đồ.

### Bước 6 — Tạo/liên kết SP11 và SP12

Tạo shipping point theo mẫu được cung cấp; liên kết SP11 với P110 và SP12 với P120. Sau đó kiểm quy tắc xác định và dữ liệu phục vụ giao hàng ở bước thích hợp.

Chỉ những mã có mục đích trong giai đoạn mới được đưa vào bản nháp. Không tạo hàng loạt đơn vị thử rồi dự kiến xóa sau xác nhận.

## 9. Rà soát nháp bằng hai góc nhìn

CBC có cách xem đồ họa và dạng bảng để hỗ trợ tổ chức. Dùng đồ họa nhìn quan hệ, dùng bảng/danh sách để kiểm mã, thuộc tính, số lượng và tổ hợp. Các đơn vị/quan hệ chưa xác nhận và đã xác nhận có giới hạn thay đổi khác nhau; cần đọc đúng trạng thái. [Nguồn: SAP Learning — Selecting Finance Settings and Building the Organizational Structure](https://learning.sap.com/courses/configuring-sap-s4hana-cloud-public-edition-with-sap-central-business-configuration/selecting-finance-settings-building-the-organizational-structure-and-configuring-the-standard-order-type_f0e8fca7-b322-4840-ae5f-44421a00dbb7).

Rà soát theo câu hỏi:

| Nhóm | Cần xác nhận |
|---|---|
| Kế toán | C100 đúng company/country và các thuộc tính theo mô hình |
| Logistics | P110/P120 đúng C100; mỗi S001 nằm trong plant tương ứng |
| Mua | O100 phục vụ đúng hai plant, không vô tình thêm plant ngoài phạm vi |
| Bán | S100 thuộc C100, sales area và distribution chain–plant đúng |
| Shipping | Mỗi nguồn giao có shipping point theo thiết kế |
| Dữ liệu | Các phần vật tư/BP/giá/chi phí cần chuẩn bị đã được liệt kê |
| Giai đoạn | Không đưa đơn vị tương lai chưa quyết định vào phạm vi xác nhận |
| Môi trường | Workspace/target là nơi dự kiến, không phải bản demo khác |

Phần mềm kiểm các quan hệ bắt buộc không thay người nghiệp vụ xác nhận một plant có đúng mục đích và company code hay không. Một cấu trúc có thể hợp lệ kỹ thuật nhưng mô hình hóa sai doanh nghiệp.

## 10. Xác nhận, hoàn tất và triển khai là các mốc riêng

Khi bản nháp và các điều kiện đã đạt, người được giao thực hiện xác nhận đơn vị/quan hệ theo vòng đời công cụ. Đọc các đối tượng được chọn kèm, kể cả đơn vị cha nếu công cụ xử lý theo quan hệ.

Sau xác nhận, một số thay đổi hoặc xóa/gỡ quan hệ không thực hiện được như đối tượng nháp. Tài liệu CBC hướng dẫn giới hạn cùng cơ chế xử lý ngoại lệ cho một số loại đơn vị; không giả định có thể xóa mọi mã xác nhận nếu nhập nhầm. [Nguồn: SAP — Organizational Structure Management, phần xác nhận và deprecation/deletion](https://help.sap.com/doc/c38e987da8cf471f8888d703938f2ef1/SHIP3.0/en-US/SAPCentralBusinessConfiguration_ProjectExperience_en-US.pdf).

Sau khi đáp ứng đơn vị/quan hệ bắt buộc và hoàn tất activity, tiếp tục triển khai scope/cấu trúc vào đúng target theo tác vụ được giao. Sau triển khai, đọc trạng thái cùng dữ liệu đích trước khi dùng.

Trong landscape ba hệ thống, còn cần theo dõi cơ chế đưa nội dung từ nguồn sang test/production đúng phạm vi. Không sửa trực tiếp các giá trị chỉ đọc ở test để làm chúng giống bản nháp.

Nếu bài chỉ giao lập mô hình, đầu ra là bản nháp cùng hồ sơ rà soát. Nếu đã được giao xác nhận/triển khai, thực hiện các bước chuẩn bị và kiểm tra cần thiết để hoàn tất đúng phạm vi; không tự tạo thêm một luồng xin phép cho từng thao tác mà môi trường và đề bài đã cho phép.

## 11. Hoàn tất các phần mẫu không tự tạo đủ

Sau cấu trúc, cần danh sách riêng:

| Nhóm | Ví dụ phần cần chuẩn bị |
|---|---|
| Dữ liệu vật tư | VT01 tại cả P110/P120, định giá, mua và bán theo phạm vi |
| BP | Nhà cung cấp tại O100/C100, khách hàng tại phạm vi bán/kế toán |
| Giá thương mại | Giá mua và bán đúng hiệu lực, đơn vị cùng tiền tệ |
| Kế toán/chi phí | Tài khoản, quy tắc xác định và đối tượng liên quan theo thiết kế |
| Logistics | Quy tắc shipping, dữ liệu kho và điều kiện giao/nhận |
| Sản xuất nếu có | BOM, quy trình, nguồn lực, production version cùng dữ liệu costing |
| Quyền | Tác vụ và giới hạn tổ chức của người dùng |
| Tích hợp | Mã tổ chức, key mapping, luồng dữ liệu và phản hồi |
| Bước tại đích | Các current settings hoặc hoạt động không chuyển theo cơ chế thông thường nếu áp dụng |

Không gọi một cấu trúc “sẵn sàng mọi quy trình” khi chỉ đã tạo mã. Mỗi ca cần đủ điều kiện riêng, và những phần do mẫu cung cấp cũng phải được kiểm tra đúng giá trị.

## 12. Kịch bản kiểm chứng mua và nhận tại hai plant

### 12.1. Dữ liệu giao dịch

| Dữ kiện | Nhánh P110 | Nhánh P120 |
|---|---:|---:|
| Company code / purchasing organization | C100 / O100 | C100 / O100 |
| Storage location | S001 | S001 |
| Vật tư / nhà cung cấp | VT01 / NCC01 | VT01 / NCC01 |
| Lượng nhận và hóa đơn | 60 chiếc | 40 chiếc |
| Giá mua/định giá giả định | 100.000 VND/chiếc | 100.000 VND/chiếc |
| Giá trị | 6.000.000 VND | 4.000.000 VND |

Giả định: mua nhập kho có định giá, giá trị bằng lượng nhân giá; không tồn đầu, thuế, phí, ngoại tệ, chênh lệch giá hoặc nghiệp vụ khác. Dữ liệu chủ, kỳ, quyền và các điều kiện được chuẩn bị hợp lệ. Chưa thanh toán.

Có thể dùng các chứng từ riêng để dễ truy vết. Bài không yêu cầu một đơn mua nhất thiết phải chứa cả hai plant; cách tạo cần theo thiết kế được phép.

### 12.2. Kiểm trên từng chứng từ

Trước lưu, xem O100, C100 và plant thực tế sau mặc định. Sau nhận, kiểm plant/storage location cùng lượng và chứng từ kế toán. Sau hóa đơn, xem supplier, company code, số tiền cùng trạng thái ghi sổ.

Bút toán gộp theo chức năng để đối chiếu hai nhánh:

| Sự kiện | Nợ | Có |
|---|---|---|
| Hai lần nhận | Hàng tồn 10.000.000 | GR/IR 10.000.000 |
| Hai hóa đơn mua | GR/IR 10.000.000 | Phải trả NCC01 10.000.000 |

Bảng là tổng hai nhánh, không yêu cầu hệ thống tạo một chứng từ kế toán duy nhất hoặc cùng số tài khoản cho mọi thiết kế.

Kết quả cần thấy:

```text
P110/S001 = 60 chiếc; giá trị theo giả định 6.000.000 VND.
P120/S001 = 40 chiếc; giá trị theo giả định 4.000.000 VND.
Tổng hai plant = 100 chiếc, giá trị 10.000.000 VND.
GR/IR của phần nhận/hóa đơn đã khớp = 0.
Phải trả chưa thanh toán tại C100 = Có 10.000.000 VND.
```

Đây là bằng chứng O100 mua được cho cả hai plant và tác động kế toán thuộc C100. Chưa có bằng chứng các purchasing organization hoặc plant khác cũng dùng được.

## 13. Kịch bản bán tiếp từ plant phân phối

Dùng tồn P120/S001 của phần 12 trong cùng chuỗi. Tạo đơn bán S100/10/00 cho KH01, 20 chiếc VT01, giá bán 150.000 VND/chiếc. Dòng dùng P120 và SP12 theo quy tắc đã xác nhận.

Giả định không thuế, phí, chiết khấu, ngoại tệ, hàng trả lại hoặc giao dịch khác. Giá vốn giữ 100.000 VND/chiếc; chưa thu tiền.

Các điểm kiểm:

1. Dữ liệu đơn thực tế đúng S100/10/00 và P120.
2. Delivery có SP12, đúng lượng và dòng tham chiếu.
3. Hoạt động kho/goods issue đã hoàn tất theo quy trình, không chỉ delivery đã lưu.
4. Hóa đơn đã tạo bút toán phải thu/doanh thu tại C100.
5. Tồn P110 không bị giảm bởi một dòng thực tế xuất từ P120.

```text
Giá vốn = 20 × 100.000 = 2.000.000 VND.
Doanh thu/phải thu = 20 × 150.000 = 3.000.000 VND.
P120 còn = 40 - 20 = 20 chiếc.
P110 vẫn = 60 chiếc.
Tổng tồn cuối = 80 chiếc, giá trị 8.000.000 VND.
```

| Sự kiện | Nợ | Có |
|---|---|---|
| Xuất 20 từ P120/S001 | Giá vốn 2.000.000 | Hàng tồn 2.000.000 |
| Hóa đơn bán | Phải thu KH01 3.000.000 | Doanh thu 3.000.000 |

Tên tài khoản chỉ theo chức năng. Chi tiết tài khoản và các chiều phân tích phải được lấy từ môi trường.

Một dòng đơn tự đổi sang P110 rồi giao thành công không kiểm được yêu cầu xuất từ P120. Cần kiểm tổ hợp cuối, không chỉ thông báo thành công.

## 14. Kiểm nhánh sai mà không phá cấu trúc dùng chung

Ca âm cần dữ liệu riêng được lớp học chuẩn bị. Không xóa một quan hệ đã xác nhận chỉ để tạo lỗi thử.

| Ca | Điều kiện kiểm | Kết quả cần xác nhận |
|---|---|---|
| N01 | Purchasing organization không được giao phục vụ plant mục tiêu | Tổ hợp không được sử dụng trái thiết kế; đọc đúng điểm kiểm tra |
| N02 | Dùng S001 nhưng chọn plant khác | Nhận diện đúng tổ hợp, không gộp lượng chỉ theo S001 |
| N03 | Plant chưa thuộc distribution chain của ca | Hành vi kiểm tra phù hợp loại quy trình và dữ liệu |
| N04 | BP chưa mở rộng đúng O100/C100 | Lỗi được phân loại dữ liệu chủ, không tự kết luận assignment sai |
| N05 | Tài khoản không có quyền cho P120 | Phân biệt thiếu quyền với cấu trúc không tồn tại |
| N06 | Cấu trúc đúng ở CBC nhưng chưa tới target | Kết luận thiếu triển khai tại đích, không tạo mã trùng |

Nếu lỗi phát sinh do điều kiện khác trước khi hệ thống kiểm tổ hợp mục tiêu, ca chưa chứng minh được assignment. Ghi phần bị chặn và hoàn thiện điều kiện thử.

Cũng không dùng khác company code làm ca âm chung cho mọi SAP; một thiết kế liên công ty hợp lệ có quy trình riêng. Bài hiện tại chỉ xác nhận mô hình cùng C100.

## 15. Phân tích sai lệch theo lớp

| Hiện tượng | Nơi cần kiểm trước |
|---|---|
| Không thấy loại đơn vị cần tạo | Scope, country, release, trạng thái workspace và quyền |
| Có mã trong CBC nhưng target chưa có | Trạng thái deployment/transport và target thực tế |
| Có P120 nhưng O100 không dùng được | Quan hệ mua với plant, dữ liệu BP/vật tư và quyền |
| Có S100 nhưng đơn không dùng P120 | Distribution chain–plant, dữ liệu chọn plant và loại quy trình |
| Shipping point không đúng | Plant, shipping conditions/loading group và quy tắc, không chỉ sơ đồ tổ chức |
| Tồn đúng tổng nhưng sai địa điểm | Khóa plant/storage location, chứng từ nhận/xuất và bộ lọc |
| Giá trị vào sai company code | Tổ chức thực tế trên nguồn và quan hệ của quy trình |
| Đổi tên CBC mà tên trong báo cáo khác | Nguồn tên, ngôn ngữ, trạng thái triển khai và phạm vi trường |
| Đã Confirm rồi muốn đổi mã/quan hệ | Giới hạn vòng đời cùng phương án được tài liệu/hỗ trợ cung cấp |

Không sửa trực tiếp một trường đích chỉ vì nó đang khác màn hình CBC nếu chưa hiểu nguồn quản lý. Một số trường có nơi duy trì riêng sau xác nhận; cần đúng cơ chế để tránh dữ liệu mâu thuẫn.

## 16. Đánh giá mở rộng sau giai đoạn đầu

Nếu bổ sung P130, không chỉ thêm một hộp plant. Cần xem:

- P130 thuộc company code/country nào và scope có phù hợp không.
- O100 có tiếp tục là đơn vị mua hay cần mô hình khác.
- P130 được cung ứng cho distribution chain nào.
- Shipping, kho, định giá, kế hoạch và chi phí cần thêm gì.
- Vật tư/BP và các giá thương mại cần mở rộng ra sao.
- Hệ thống ngoài, phân quyền và báo cáo có nhận diện mã mới không.
- Những hoạt động/bản triển khai nào cần và kiểm chứng ở target nào.

Nếu thêm company code C200 và muốn O100 mua chung, phải đánh giá lại mô hình mua xuyên công ty; không tự mở rộng cùng quan hệ O100→C100 để bao phủ mọi công ty.

Thêm quan hệ giao hàng giữa company code cũng không tự hoàn thành quy trình liên công ty. Cần phạm vi nghiệp vụ, dữ liệu, các chứng từ đối ứng và kiểm chứng giá trị riêng.

## 17. Bài tập tự đối chiếu

Dùng một bộ cấu trúc độc lập:

- Company code C300 có plant P310 và P320.
- Purchasing organization O300 mua cho cả hai plant trong cùng C300.
- Sales organization S300 thuộc C300; distribution chain S300/10 được dùng P320; sales area S300/10/00 hợp lệ.
- P310/S001 nhận và lập hóa đơn 30 chiếc; P320/S001 nhận và lập hóa đơn 50 chiếc.
- Giá mua/giá vốn giả định đều 80.000 VND/chiếc.
- Sau đó bán và xuất từ P320/S001 20 chiếc, giá bán 120.000 VND/chiếc, hóa đơn đã ghi nhận kế toán.
- Không tồn đầu, thuế/phí/chênh lệch hoặc nghiệp vụ khác; chưa thu/chi tiền.

Trả lời trước khi xem đối chiếu:

1. Gán O300 với C300 có đủ chứng minh mua được cho hai plant không?
2. S001 ở P310 và P320 có phải cùng một đối tượng tồn chỉ vì cùng mã không?
3. Nêu quan hệ bán–plant cần kiểm cho dòng xuất P320.
4. Tính tồn mỗi plant, tổng giá trị tồn, phải trả, giá vốn và doanh thu/phải thu.
5. Có thể kết luận P310 cũng đã được dùng cho S300/10 từ ca trên không?

### Tự đối chiếu

Cần xác nhận thêm O300 phục vụ cả P310 và P320. Hai S001 là hai tổ hợp P310/S001 và P320/S001, phải giữ đủ khóa.

Dòng bán cần dùng đúng sales area S300/10/00, distribution chain S300/10 có quan hệ P320 cùng shipping point và dữ liệu giao hàng phù hợp. Giao thành công qua plant khác không chứng minh P320 đã dùng đúng.

```text
Tổng nhận = 30 + 50 = 80 chiếc.
Phải trả = 80 × 80.000 = Có 6.400.000 VND.
P310 còn = 30 chiếc.
P320 còn = 50 - 20 = 30 chiếc.
Tổng tồn cuối = 60 chiếc.
Giá trị tồn cuối = 60 × 80.000 = 4.800.000 VND.
Giá vốn = 20 × 80.000 = 1.600.000 VND.
Doanh thu/phải thu = 20 × 120.000 = 2.400.000 VND.
```

GR/IR của các phần đã nhận và hóa đơn đúng giá bằng không theo bộ giả định. Ca chỉ chứng minh nhánh bán từ P320; chưa có bằng chứng S300/10 dùng P310 nếu quan hệ và ca đó chưa được xác nhận.

## 18. Hồ sơ bàn giao cấu trúc

Bàn giao danh mục đơn vị, ma trận quan hệ, scope/country/release và trạng thái tại workspace cùng target. Kèm danh sách dữ liệu chủ/bước cấu hình chi tiết còn cần, người chịu trách nhiệm và ca kiểm chứng đã chạy với chứng từ thực tế.

Cấu trúc hoàn tất cho một quy trình khi các mã cùng quan hệ đúng, nội dung đã đến đúng môi trường và giao dịch tạo được lượng/giá trị tại đúng đơn vị. Nhờ nối mô hình công ty với mua, kho, bán và kế toán, functional có thể giải thích cả lý do thiết kế lẫn kết quả vận hành, đồng thời biết rõ phần nào chưa được kiểm chứng.