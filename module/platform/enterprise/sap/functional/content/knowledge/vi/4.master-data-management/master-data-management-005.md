# Cost center, profit center, activity type và đối tượng tập hợp chi phí

## 1. Tách các câu hỏi quản trị trước khi chọn mã dữ liệu

Một khoản chi phí cần được mô tả theo nhiều chiều: chi phí thuộc loại nào, phát sinh ở đâu, phục vụ công việc nào, do đơn vị trách nhiệm nào quản lý và được phân bổ bằng cơ sở nào. Một mã duy nhất không trả lời tất cả câu hỏi đó.

Trong SAP, cost center, profit center, activity type và các đối tượng tập hợp chi phí có vai trò khác nhau. Hiểu đúng quan hệ giữa chúng giúp functional thiết kế dữ liệu chủ, ghi nhận giao dịch và đối chiếu số liệu mà không cộng trùng chi phí.

Trong **SAP_FUNCTIONAL**, các đối tượng này nối tài chính và kiểm soát chi phí với mua hàng, sản xuất, bán hàng và logistics. Ví dụ, hóa đơn mua dịch vụ ghi chi phí vào một cost center; giờ hoạt động có thể phân bổ sang lệnh sản xuất; vật tư xuất cho lệnh tạo thêm chi phí; profit center phục vụ góc nhìn trách nhiệm quản trị.

Sau bài này, người học có thể:

- Phân biệt mục đích của từng đối tượng và chọn theo nhu cầu quản trị.
- Chuẩn bị các thuộc tính và quan hệ dữ liệu chủ cần thiết.
- Giải thích lượng hoạt động, giá và tài khoản phân bổ.
- Phân biệt đối tượng ghi nhận thực với thông tin thống kê.
- Đối chiếu dòng chi phí từ phát sinh ban đầu đến phân bổ và settlement khi có.

## 2. Bản đồ khái niệm cốt lõi

| Đối tượng hoặc khái niệm | Câu hỏi chính | Ví dụ |
|---|---|---|
| Cost element hoặc tài khoản chi phí phù hợp | Chi phí thuộc loại gì? | Điện, nhân công, vật tư, phân bổ hoạt động nội bộ |
| Cost center | Chi phí phát sinh hoặc được quản lý tại đơn vị trách nhiệm nào? | Bộ phận bảo trì, trung tâm máy, phòng hành chính |
| Profit center | Kết quả được nhìn theo đơn vị trách nhiệm quản trị nào? | Nhóm sản phẩm, vùng kinh doanh, đơn vị dịch vụ |
| Activity type | Đang cung cấp loại hoạt động đo được nào? | Giờ máy, giờ bảo trì, giờ tư vấn |
| Đối tượng tập hợp chi phí | Chi phí được tích lũy cho công việc hoặc mục tiêu nào? | Lệnh sản xuất, internal order, phần tử WBS, đối tượng phù hợp khác |

Cost center cũng có thể là nơi tập hợp chi phí. Cụm “đối tượng tập hợp chi phí” là mô tả chức năng chung, không nhất thiết là tên một loại dữ liệu chủ riêng duy nhất.

Profit center là chiều trách nhiệm quản trị quan trọng nhưng không mặc định thay cho một đối tượng CO ghi nhận thực cần có trên dòng chi phí. Activity type là loại hoạt động và cơ sở lượng cho phân bổ, không phải tài khoản chi phí hoặc nơi giữ số dư chi phí độc lập.

## 3. Cost center: đơn vị trách nhiệm và nơi cung cấp hoạt động

### 3.1. Chọn theo trách nhiệm thực tế

Cost center dùng để theo dõi chi phí của một đơn vị có trách nhiệm quản lý tương đối ổn định. Có thể tổ chức theo chức năng, địa điểm, bộ phận hoặc tổ hợp phù hợp nhu cầu quản trị.

Không tạo một cost center cho mọi khoản chi hoặc mọi hóa đơn. Nếu cần theo dõi một chiến dịch hoặc công việc hữu hạn, có thể cân nhắc một đối tượng khác để giữ cost center ổn định và phân tích công việc riêng.

Ngược lại, tên “dự án” trong mô tả không tự làm một cost center trở thành đối tượng dự án. Cần chọn loại đối tượng theo yêu cầu ngân sách, thời gian, cấu trúc và xử lý cuối kỳ thực tế.

### 3.2. Thuộc tính cần chuẩn bị

| Nhóm thuộc tính | Nội dung cần xác nhận |
|---|---|
| Định danh và tổ chức | Mã, controlling area, company code trong phạm vi áp dụng |
| Hiệu lực | Khoảng thời gian sử dụng và thuộc tính theo thời gian |
| Trách nhiệm | Tên, người phụ trách hoặc đơn vị quản lý theo quy ước |
| Phân loại | Cost center category và nhóm/hệ thống phân cấp phù hợp |
| Chiều quản trị | Profit center, functional area hoặc chiều liên quan theo thiết kế |
| Điều kiện ghi nhận | Trạng thái hoặc cờ khóa cho các loại nghiệp vụ |
| Phân bổ | Hoạt động cung cấp, giá, cơ sở phân bổ hoặc quan hệ khác nếu có |

Một cost center có mã và tên chưa đủ để nhận chi phí ở mọi ngày. Cần kiểm tra hiệu lực, trạng thái và quan hệ tổ chức tại ngày nghiệp vụ.

Khi thuộc tính thay đổi theo thời gian, phải giữ đúng lịch sử theo cơ chế được hỗ trợ. SAP mô tả việc tạo khoảng hiệu lực mới cho các thay đổi phù hợp thay vì mặc định ghi đè một giá trị cho toàn bộ lịch sử. [SAP Learning — Creating and Managing Cost Centers](https://learning.sap.com/courses/explaining-cost-center-accounting/creating-and-managing-cost-centers_e1a4e69a-1c6d-4d4d-a7f6-0c2a869be8b1).

### 3.3. Cost center vừa có phát sinh Nợ vừa có thể được ghi Có

Cost center có thể nhận chi phí ban đầu từ FI, mua hàng, vật tư hoặc nguồn nghiệp vụ khác. Khi cung cấp hoạt động hoặc được phân bổ chi phí đi, nó có thể được ghi Có theo quy trình.

Vì vậy, cần phân biệt:

- Chi phí phát sinh ban đầu.
- Chi phí nhận thêm từ phân bổ.
- Chi phí phân bổ đi.
- Số dư ròng còn lại.

Không đọc một số âm trên dòng phân bổ rồi kết luận cost center có doanh thu bán hàng. Nó có thể là phần giảm chi phí bên cung cấp hoạt động nội bộ.

## 4. Profit center: góc nhìn trách nhiệm kết quả

### 4.1. Mục tiêu khác với cost center

Profit center giúp phân tích kết quả theo đơn vị trách nhiệm quản trị. Một profit center có thể liên quan nhiều cost center, vật tư, lệnh hoặc các đối tượng khác theo thiết kế.

Không cần mỗi cost center có một profit center riêng chỉ để mã giống nhau. Ví dụ, nhiều cost center sản xuất có thể thuộc cùng một profit center nhóm sản phẩm. Một cost center dịch vụ dùng chung có thể được gán profit center hỗ trợ, rồi chi phí được phân bổ sang các nơi nhận theo quy tắc.

Cũng không coi profit center là company code. Nó không tự thay thế phạm vi sổ sách của company code hoặc mọi ranh giới pháp lý và kế toán.

### 4.2. Dữ liệu và quan hệ cần kiểm tra

Functional cần kiểm tra mã, controlling area và company code liên quan theo mô hình, hiệu lực, trạng thái, nhóm/hệ thống phân cấp và các quan hệ dẫn xuất profit center từ đối tượng nghiệp vụ.

Một quan hệ điển hình là gán cost center cho profit center để các dòng chi phí có góc nhìn quản trị tương ứng. Tuy nhiên, nguồn xác định profit center khác nhau theo loại nghiệp vụ và đối tượng; không mặc định mọi dòng đều lấy từ cost center.

SAP có hướng dẫn tạo khoảng hiệu lực mới khi thay đổi gán profit center của cost center trong kịch bản thay đổi tổ chức tương ứng. [SAP Help — Cost Center Profit Center Reassignment](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/8fbeed5f2046489696a50ac7fd76f9c6/45eb6e03be574888af71e9ae1e63f4d4.html?locale=en-US).

### 4.3. Có profit center không có nghĩa đã tính được lợi nhuận

Một báo cáo chỉ có chi phí chưa đủ để kết luận lợi nhuận. Cần biết doanh thu, phạm vi, tiền tệ, kỳ, cách định giá và các phân bổ liên quan.

Khi đối chiếu profit center với cost center hoặc lệnh, không cộng cùng khoản chi phí ở hai góc nhìn thành hai khoản. Đây có thể là hai chiều mô tả cùng dòng ghi nhận.

## 5. Activity type: lượng hoạt động và cách chuyển giá trị

### 5.1. Loại hoạt động phải đo được

Activity type mô tả loại hoạt động do cost center cung cấp và được đo bằng đơn vị phù hợp, chẳng hạn giờ máy, giờ lao động hoặc giờ tư vấn. Việc chọn đơn vị phải nhất quán với nguồn ghi nhận.

Nếu work center xác nhận phút nhưng giá lập theo giờ, phải có quy tắc chuyển đổi đúng. Nếu giá tính cho 100 đơn vị hoạt động, không nhân như giá của 1 đơn vị.

Activity type không chỉ dùng cho sản xuất. Một cost center dịch vụ có thể cung cấp hoạt động cho cost center, lệnh hoặc phần tử dự án trong những quy trình được hỗ trợ.

### 5.2. Một activity type không có một giá duy nhất cho mọi nơi

Giá dùng để phân bổ cần được xác định trong ngữ cảnh phù hợp, thường liên quan cặp **cost center/activity type**, năm, kỳ, phiên bản, tiền tệ, đơn vị và các điều kiện định giá của mô hình.

Ví dụ, cùng activity type MACH-H có thể có giá khác nhau tại hai cost center máy vì cấu trúc chi phí khác nhau. Tạo activity type không tự cung cấp giá cho mọi cost center.

SAP mô tả việc chuẩn bị hoạt động và giá tại cost center, sau đó định giá lượng phân bổ bằng giá của bên cung cấp cho activity type đó. [SAP Learning — Cost Center and Activity Type Relationship](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/managing-master-data-2).

Trong bài cơ bản có thể dùng giá kế hoạch được nhập hoặc tính theo phương án đã chuẩn bị. Các mô hình giá thực tế, tính lại giá hoặc actual costing cần được đánh giá riêng theo edition, scope và quy trình, không áp dụng mặc định cho mọi hệ thống.

### 5.3. Công thức phân bổ cần có đơn vị

```text
Giá trị phân bổ = Lượng hoạt động × Giá cho một đơn vị hoạt động
```

Nếu giá được lưu cho một price unit khác 1:

```text
Giá trị phân bổ = Lượng × Giá được lưu / Price unit
```

Cần kiểm tra cố định/biến đổi hoặc những thành phần khác nếu mô hình sử dụng. Không chỉ nhìn tổng giá rồi bỏ qua cấu trúc và cách ứng dụng lấy giá.

### 5.4. Bên cung cấp và bên nhận

Trong direct activity allocation, bên cung cấp là cost center; bên nhận là một đối tượng CO thực phù hợp. Bên cung cấp được ghi Có, bên nhận được ghi Nợ theo giá trị hoạt động. [SAP Learning — Direct Activity Allocation](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/manage-postings).

Các ví dụ bên nhận gồm cost center khác, lệnh hoặc phần tử dự án theo khả năng hệ thống. Không lấy một profit center đơn lẻ thay thế nơi nhận thực của ca nếu quy trình yêu cầu một đối tượng CO khác.

### 5.5. Allocation cost element không phải activity type

Activity type có quan hệ với tài khoản/cost element dùng phân bổ. Trong SAP S/4HANA, chi phí thứ cấp được phản ánh qua tài khoản sổ cái loại Secondary Costs trong các quy trình phù hợp. Direct activity allocation thường dùng cost element category 43 theo mô hình chuẩn tương ứng.

Tài liệu SAP mô tả tài khoản loại chi phí thứ cấp cho hoạt động nội bộ và việc giảm chi phí bên gửi, tăng chi phí bên nhận. Mã tài khoản mẫu của SAP không phải mã bắt buộc cho mọi dự án. [SAP Help — Internal Activity Allocation Account](https://help.sap.com/docs/s4hana-best-practices/ycoa/94303000-setup-production).

Khi có dữ liệu kế hoạch hoặc giao dịch phụ thuộc, đổi allocation cost element không nhất thiết làm mọi bút toán mới chuyển ngay theo ý định. Cần kiểm tra phụ thuộc và giới hạn theo năm tài chính. Không sửa trường chỉ để làm báo cáo của một ca khớp tạm thời. [SAP KBA 2751264 — Activity Type Allocation Cost Element](https://userapps.support.sap.com/sap/support/knowledge/en/2751264).

## 6. Chọn đối tượng tập hợp chi phí theo mục tiêu

| Nhu cầu | Đối tượng có thể xem xét | Điểm cần xác nhận |
|---|---|---|
| Quản lý chi phí bộ phận thường xuyên | Cost center | Trách nhiệm ổn định, phân cấp và phân bổ |
| Theo dõi một công việc hoặc chiến dịch hữu hạn | Internal order hoặc đối tượng được giải pháp hỗ trợ | Loại lệnh, trạng thái, ngân sách và settlement nếu có |
| Theo dõi dự án có cấu trúc | WBS element trong giải pháp dự án phù hợp | Cấu trúc, quyền ghi nhận, ngân sách và quan hệ dự án |
| Tập hợp chi phí chế tạo theo lệnh | Production order hoặc process order theo loại sản xuất | Tiêu hao, hoạt động, nhập sản phẩm và xử lý cuối kỳ |
| Tính chi phí sản phẩm theo kỳ | Product cost collector trong phạm vi hỗ trợ | Sản phẩm, quy trình, kỳ và cách tính chênh lệch |
| Chi phí gắn công việc dịch vụ hoặc bảo trì | Đối tượng lệnh hoặc dịch vụ tương ứng | Tích hợp, trạng thái và nơi nhận cuối |

Đây là bản đồ lựa chọn, không phải danh sách mọi đối tượng đều có trong mọi edition hoặc scope. Nếu mô hình triển khai không cung cấp một loại đối tượng như dự kiến, cần chọn phương án được hỗ trợ thay vì tái tạo tên mã trên loại dữ liệu khác.

### 6.1. Internal order thực và thống kê

Internal order thực có thể tập hợp chi phí và xử lý chuyển sang nơi nhận theo quy tắc. Internal order thống kê phục vụ một góc nhìn bổ sung; phần ghi nhận thực nằm ở đối tượng phù hợp khác.

SAP phân biệt hai loại này ngay trong thiết kế dữ liệu và mục đích sử dụng. [SAP Learning — Real and Statistical Orders](https://learning.sap.com/courses/cost-center-and-internal-order-accounting-in-sap-s-4hana/using-overhead-orders).

Nếu một khoản vừa xuất hiện trên báo cáo cost center thực vừa trên order thống kê, không cộng hai số đó thành tổng chi phí doanh nghiệp. Phải biết dòng nào là ghi nhận thực và dòng nào chỉ phục vụ theo dõi.

### 6.2. Settlement không đồng nghĩa xóa chi phí

Settlement chuyển hoặc phân bổ giá trị từ đối tượng tập hợp sang nơi nhận theo quy tắc. Có thể làm số dư đối tượng về mức mục tiêu, nhưng lịch sử phát sinh vẫn cần được lưu và giải thích.

Không mặc định mọi đối tượng cuối kỳ đều phải bằng 0. Quy tắc phụ thuộc loại đối tượng, tình trạng công việc, WIP, chênh lệch, loại giá trị và phạm vi quy trình. Bài này chưa triển khai đầy đủ kế toán chi phí sản phẩm hoặc settlement dự án.

## 7. Chuẩn bị dữ liệu theo thứ tự quan hệ

Một trình tự thực tế có thể gồm:

1. Xác nhận controlling area, company code, tiền tệ, năm/kỳ và môi trường.
2. Chuẩn bị profit center, các nhóm hoặc hệ thống phân cấp cần thiết.
3. Chuẩn bị cost center với hiệu lực, thuộc tính và gán quản trị đúng.
4. Chuẩn bị tài khoản/cost element thích hợp cho chi phí và phân bổ.
5. Chuẩn bị activity type, đơn vị, category và quan hệ phù hợp.
6. Chuẩn bị giá và lượng kế hoạch của cặp cost center/activity type theo phạm vi.
7. Chuẩn bị đối tượng nhận cùng trạng thái, gán tổ chức và quy tắc liên quan.
8. Nếu nguồn là sản xuất, kiểm tra work center, operation, công thức và activity type được sử dụng.
9. Chạy ca nhỏ rồi đọc cả lượng và giá trị.

Công cụ cụ thể có thể là ứng dụng Fiori hoặc transaction theo hệ thống. Không áp dụng nguyên một tên ứng dụng hoặc đường dẫn của release khác mà chưa xác nhận khả năng.

Đây là bước xây dựng dữ liệu chủ và phụ thuộc. Việc nhập giá hoặc tạo cost center chưa tự ghi chi phí thực tế; cần phân biệt dữ liệu chuẩn bị với các chứng từ phát sinh.

## 8. Tình huống số liệu: theo dõi một dòng chi phí không cộng trùng

### 8.1. Dữ kiện học tập

Tất cả đối tượng trong tình huống thuộc phạm vi company code C100 và controlling area A100 đã được chuẩn bị, dùng VND. Dữ liệu có hiệu lực và trạng thái phù hợp tại kỳ 12/năm 2026 của bài. Không thuế, không phí và không có giao dịch khác.

| Đối tượng | Vai trò trong tình huống | Profit center theo giả định |
|---|---|---|
| CC-SUP | Cost center dịch vụ kỹ thuật, bên cung cấp hoạt động | PC-SUP |
| AT-HOUR | Activity type giờ kỹ thuật, đơn vị giờ | Không phải nơi giữ chi phí độc lập |
| IO-CAMP | Internal order thực cho một công việc hữu hạn | PC-MKT |
| PP-01 | Lệnh sản xuất nhận hoạt động và vật tư | PC-PROD |

Giá phân bổ AT-HOUR tại CC-SUP cho phạm vi bài là **100.000 VND cho 1 giờ**. Đây là dữ kiện giá giả định đã được chuẩn bị, không phải kết quả tự động từ các phát sinh sau.

Các sự kiện:

1. CC-SUP nhận chi phí ban đầu từ nghiệp vụ đã được chuẩn bị: 12.000.000 VND.
2. CC-SUP cung cấp 60 giờ cho IO-CAMP.
3. CC-SUP cung cấp 40 giờ cho PP-01.
4. PP-01 nhận thêm chi phí vật tư xuất từ tồn kho: 3.000.000 VND.

Chưa có settlement, tính lại giá, nhập thành phẩm, WIP, doanh thu hoặc chênh lệch khác. Không dùng tình huống này để kết luận giá thành cuối của sản phẩm.

### 8.2. Tính lượng và giá trị hoạt động

```text
IO-CAMP: 60 giờ × 100.000 VND/giờ = 6.000.000 VND
PP-01:   40 giờ × 100.000 VND/giờ = 4.000.000 VND
Tổng hoạt động: 100 giờ
Tổng giá trị phân bổ: 10.000.000 VND
```

Bên gửi CC-SUP được ghi Có 10.000.000 VND; các bên nhận được ghi Nợ tương ứng. Đây là dòng giá trị nội bộ, không phải doanh thu với khách ngoài hoặc một lần trả thêm nhà cung cấp.

### 8.3. Bảng đối chiếu theo đối tượng thực

| Đối tượng | Chi phí ban đầu hoặc nhận từ nguồn ngoài phạm vi phân bổ | Nhận hoạt động | Phân bổ hoạt động đi | Số dư chi phí sau các bước |
|---|---:|---:|---:|---:|
| CC-SUP | 12.000.000 | 0 | 10.000.000 | 2.000.000 |
| IO-CAMP | 0 | 6.000.000 | 0 | 6.000.000 |
| PP-01 | 3.000.000 vật tư | 4.000.000 | 0 | 7.000.000 |
| Tổng | 15.000.000 | 10.000.000 | 10.000.000 | 15.000.000 |

Đơn vị tiền tệ là VND. Cột chi phí vật tư là phát sinh vào lệnh từ tồn kho trong phạm vi bài; không ngụ ý doanh nghiệp trả thêm tiền mặt tại thời điểm xuất.

Phép kiểm tra:

```text
Tổng ròng = 2.000.000 + 6.000.000 + 7.000.000
          = 15.000.000 VND

Tổng chi phí ban đầu vào các đối tượng của bài
          = 12.000.000 + 3.000.000
          = 15.000.000 VND
```

Nếu cộng 12.000.000 ban đầu của CC-SUP, 6.000.000 trên IO và 7.000.000 trên PP thành 25.000.000, người đọc đã bỏ qua 10.000.000 ghi Có bên gửi và cộng trùng dòng nội bộ.

### 8.4. Phần chi phí còn lại tại CC-SUP

CC-SUP còn 2.000.000 VND theo dữ kiện. Điều đó không tự chứng minh phân bổ bị lỗi. Giá đã cho là 100.000 VND/giờ và lượng phân bổ là 100 giờ, nên giá trị đi là 10.000.000 VND.

Cần đánh giá phần còn lại theo mục tiêu quản trị và quy trình cuối kỳ: lượng hoạt động có đầy đủ chưa, giá kế hoạch có phù hợp không, có hoạt động khác hoặc chi phí không phân bổ không? Không tự đổi giá thành 120.000 VND/giờ chỉ để số dư về 0 khi chưa có quy tắc và quyết định.

### 8.5. Góc nhìn profit center

Giả định profit center trên các dòng được xác định đúng theo bảng và không có cơ chế khác làm thay đổi kết quả của ví dụ, góc nhìn chi phí ròng tương ứng là:

| Profit center | Chi phí ròng theo các đối tượng trong bài |
|---|---:|
| PC-SUP | 2.000.000 VND |
| PC-MKT | 6.000.000 VND |
| PC-PROD | 7.000.000 VND |

Đây là góc nhìn khác của cùng dòng chi phí, không phải 15.000.000 VND bổ sung. Chưa có doanh thu nên không tính lợi nhuận từ bảng này. Trong hệ thống thực, cần kiểm tra suy diễn profit center và các dòng bổ sung theo thiết kế ledger hoặc cân đối chi tiết nếu có.

### 8.6. Nếu nguồn hoạt động là xác nhận sản xuất

Một xác nhận operation có thể tạo phân bổ hoạt động theo dữ liệu work center, công thức, cost center và activity type. Nếu đã có giá trị 4.000.000 VND từ nguồn đó, không nhập thêm direct activity allocation cho cùng 40 giờ chỉ để làm lại bài.

Trước khi xử lý lại, kiểm tra chứng từ nguồn và dòng đã phát sinh. Hai giao diện khác nhau có thể cùng ghi nhận một sự kiện nghiệp vụ nếu người học thao tác trùng.

## 9. Bằng chứng cần lưu cho tình huống

| Mục tiêu | Bằng chứng cần kiểm tra |
|---|---|
| Đúng dữ liệu chủ | Hiệu lực, phạm vi tổ chức, category, trạng thái và profit center của đối tượng |
| Đúng hoạt động | AT-HOUR, đơn vị giờ, lượng 60 và 40, nguồn ghi nhận |
| Đúng giá | Cặp CC-SUP/AT-HOUR, năm/kỳ, ngữ cảnh định giá, 100.000 VND cho 1 giờ |
| Đúng tài khoản | Tài khoản/cost element phân bổ và loại nghiệp vụ phù hợp |
| Đúng chiều gửi/nhận | Ghi Có CC-SUP, ghi Nợ đúng IO-CAMP và PP-01 |
| Đúng vật tư | Chứng từ xuất và giá trị 3.000.000 VND vào PP-01 theo giả định |
| Đúng tổng ròng | CC-SUP 2 triệu, IO 6 triệu, PP 7 triệu, tổng 15 triệu |
| Không ghi trùng | Quan hệ giữa xác nhận nguồn hoặc phân bổ thủ công với các chứng từ kết quả |

Lưu số chứng từ thực tế và các thành phần khóa cần tra cứu. Không chỉ chụp một biểu đồ tổng chi phí vì nó có thể che việc gán sai đối tượng hoặc sai lượng.

## 10. Xử lý thay đổi dữ liệu và lỗi thường gặp

| Hiện tượng | Hướng kiểm tra |
|---|---|
| Không nhập được cost center | Ngày hiệu lực, company code, controlling area, khóa và quyền |
| Có activity type nhưng giá trị bằng 0 hoặc thiếu giá | Giá cho đúng cặp bên gửi/loại hoạt động, kỳ, phiên bản, đơn vị và cơ chế định giá |
| Giá trị lớn gấp 60 lần | Khả năng nhầm phút với giờ, price unit hoặc công thức; cần chứng minh bằng dữ liệu |
| Ghi đúng tiền nhưng sai profit center | Nguồn suy diễn trên đối tượng và dòng nghiệp vụ, hiệu lực và thiết kế liên quan |
| Đã đổi activity type master nhưng tài khoản phân bổ chưa đổi | Dữ liệu phụ thuộc theo năm, giá đã lập và quy tắc xác định thực tế |
| Lệnh không nhận được chi phí | Loại lệnh, trạng thái, đối tượng thực/thống kê, phạm vi và quyền |
| Chi phí xuất hiện trên cả cost center và order | Xác định ghi nhận thực và thống kê hoặc quan hệ phân bổ trước khi cộng |
| Tổng CO cao hơn chi phí nguồn | Kiểm tra có cộng phát sinh Nợ mà bỏ qua ghi Có hoặc cộng nhiều góc nhìn cùng dòng |
| Số dư đối tượng chưa về 0 | Kiểm tra mục tiêu cuối kỳ, settlement và phần chi phí còn lại; không tự kết luận lỗi |

Nếu thuộc tính tổ chức hoặc profit center đã có lịch sử, phải đánh giá thay đổi theo ngày và phụ thuộc. Không sửa dữ liệu hiện tại rồi mặc định mọi giao dịch cũ sẽ tự phân loại lại đúng.

## 11. Bộ kiểm thử dữ liệu chủ và phân bổ

Nên dùng những ca có mục đích độc lập:

1. Phát sinh chi phí ban đầu vào cost center hợp lệ.
2. Phân bổ một lượng hoạt động nhỏ với giá và price unit biết trước.
3. Gửi hoạt động sang hai loại đối tượng thực được hỗ trợ.
4. Thử ngày ngoài hiệu lực trên bộ dữ liệu riêng được chuẩn bị.
5. Kiểm tra thiếu giá hoặc sai đơn vị mà không xóa dữ liệu dùng chung.
6. Đọc một trường hợp order thống kê để phân biệt với ghi nhận thực.
7. Kiểm tra nguồn tự động đã phát sinh trước khi nhập lại thủ công.
8. Nếu settlement nằm trong phạm vi, kiểm tra cả quy tắc, chứng từ, nơi nhận và kết quả ròng sau xử lý.

Ca kiểm thử phải nêu ngữ cảnh tiền tệ, kỳ và nguồn dữ liệu. Một giá đúng tháng này không chứng minh kỳ khác đã có giá; một đối tượng hợp lệ hôm nay chưa chứng minh có thể dùng cho ngày trước đó.

## 12. Bài tập tự kiểm tra

### Đề bài

Giữ tình huống mục 8: CC-SUP có chi phí ban đầu 12.000.000 VND; giá AT-HOUR là 100.000 VND cho 1 giờ. Phân bổ 60 giờ cho IO-CAMP thực và 40 giờ cho PP-01. PP-01 có thêm chi phí vật tư 3.000.000 VND. Chưa settlement, chưa tính lại giá, không có phát sinh khác.

Một học viên kết luận:

- Activity type AT-HOUR đang giữ 10.000.000 VND chi phí độc lập.
- Tổng chi phí là 25.000.000 VND do cộng số ban đầu bên gửi và số dư hai bên nhận.
- CC-SUP còn 2.000.000 VND nên chắc chắn phải sửa giá.
- Có PC-PROD trên lệnh nên không cần kiểm tra đối tượng lệnh và tài khoản phân bổ.
- Nếu có order thống kê cùng phản ánh 6.000.000 VND thì phải cộng thêm số đó.

Hãy sửa từng kết luận và nêu ít nhất bốn bằng chứng cần để xác nhận số liệu.

### Gợi ý tự đối chiếu

**Activity type:** AT-HOUR mô tả loại hoạt động, đơn vị và quan hệ dùng trong định giá/phân bổ. Giá trị được ghi trên các đối tượng gửi và nhận; không coi đây là một nơi giữ thêm 10.000.000 VND ngoài các đối tượng đó.

**Tổng chi phí:** CC-SUP còn 2 triệu sau ghi Có 10 triệu; IO có 6 triệu; PP có 7 triệu gồm 4 triệu hoạt động và 3 triệu vật tư. Tổng ròng là 15 triệu. Cộng 12 + 6 + 7 đã bỏ qua phần giảm bên gửi.

**Số dư còn lại:** 2 triệu phù hợp các số liệu đã cho. Muốn đánh giá phần này cần xem lượng đầy đủ, phương pháp giá và quy trình cuối kỳ. Không tự thay giá chỉ nhằm đưa số dư về 0.

**Profit center:** Profit center phục vụ góc nhìn trách nhiệm. Vẫn phải kiểm tra đối tượng nhận thực, tài khoản/cost element, lượng, giá và chứng từ nguồn. Có đúng PC chưa đủ chứng minh chi phí vào đúng công việc.

**Order thống kê:** Cần phân biệt phần thống kê với ghi nhận thực. Nếu nó chỉ là góc nhìn bổ sung của cùng khoản, không cộng thêm vào tổng chi phí thực.

**Bằng chứng:** Có thể giữ dữ liệu hiệu lực và gán tổ chức; giá CC-SUP/AT-HOUR đúng kỳ và đơn vị; chứng từ 60 giờ/6 triệu và 40 giờ/4 triệu; dòng Có bên gửi; chứng từ vật tư 3 triệu; báo cáo ròng cùng tiền tệ và phạm vi; liên kết nguồn để loại trừ ghi trùng.

## 13. Tiêu chí hoàn thành

Dữ liệu được chuẩn bị đúng khi mỗi đối tượng có mục đích, phạm vi, hiệu lực và quan hệ rõ ràng; giá hoạt động được xác định đúng ngữ cảnh; các đối tượng nhận phù hợp quy trình; kết quả thử cho thấy lượng, giá trị, chiều gửi/nhận và góc nhìn quản trị nhất quán.

Người học cần truy được một khoản từ nguồn ban đầu, qua cost center và activity type đến đối tượng nhận, đồng thời giải thích được số dư và tránh cộng trùng các chiều báo cáo. Đó là cơ sở để tiếp tục phân tích chi phí sản xuất, dịch vụ và kết quả kinh doanh trên SAP.
