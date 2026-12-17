# Đối chiếu Business Partner, phạm vi tổ chức và khóa tham chiếu sau khi nạp

## 1. Mục tiêu và phạm vi bài học

Trong SAP_FUNCTIONAL, đối chiếu sau nạp phải chứng minh dữ liệu đủ điều kiện phục vụ quy trình nghiệp vụ, không chỉ chứng minh tác vụ kỹ thuật đã kết thúc. Một khoản phải thu đúng tổng tiền nhưng thuộc sai khách hàng vẫn có thể làm sai nhắc nợ, thu tiền và báo cáo tuổi nợ.

Sau bài học, người học có thể:

- Phân biệt định danh Business Partner (BP), vai trò nghiệp vụ và dữ liệu theo đơn vị tổ chức.
- Lần theo một khóa nguồn đến BP/customer/supplier và chứng từ đích thực sự.
- Lập phép đối chiếu phát hiện thiếu, trùng, sai đối tác, sai phạm vi và sai tham chiếu.
- Xử lý lượt nạp sai trong môi trường thử, giữ bằng chứng và kiểm chứng lượt chạy lại.
- Đưa ra kết luận nghiệm thu có căn cứ thay vì dựa vào tổng số bản ghi hay tổng số tiền.

Bài thuộc chương **Di chuyển dữ liệu với Migration Cockpit**. Các tên đối tượng, cấu trúc nhập, khả năng mở rộng dữ liệu chủ và màn hình phụ thuộc phiên bản SAP S/4HANA, edition và cách di chuyển. Trước khi thực hành, chọn tài liệu đúng hệ thống và migration object đang dùng. Không lấy một mẫu Customer của phương án này để suy ra mọi trường của phương án khác. Danh sách chính thức cho phép kiểm tra đối tượng và cách di chuyển được hỗ trợ. [SAP Help: Available Migration Objects](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/8dd142b479f9481891fa8b3f86648df3.html?locale=en-US)

Tình huống CD-09 chỉ dùng môi trường thử có thể đặt lại. Phân biệt hai nhánh:

1. **Triển khai mới:** kiểm chứng dữ liệu được di chuyển bằng phương án Migration Cockpit phù hợp.
2. **Chuyển đổi hệ thống:** đối chiếu ảnh trước và sau bằng công cụ, nhật ký của phương án chuyển đổi.

Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi để “bù” số liệu. Bài học mô tả kiểm soát và bằng chứng, không yêu cầu thao tác trên hệ thống đang vận hành.

## 2. Ba câu hỏi bắt buộc sau khi nạp

| Trục kiểm tra | Câu hỏi | Ví dụ lỗi bị bỏ sót nếu chỉ xem tổng |
|---|---|---|
| Đúng đối tác | Khoản này thực sự thuộc cá nhân/tổ chức nào? | Hai khách hàng bị hoán đổi khoản phải thu |
| Đúng phạm vi tổ chức | Đối tác có đúng vai trò và dữ liệu trong đơn vị cần dùng không? | Có BP nhưng thiếu dữ liệu kế toán ở company code cần hạch toán |
| Đúng khóa tham chiếu | Từ dòng nguồn có lần được đến đúng đối tượng/chứng từ đích không? | Mã nguồn bị cắt, hai dòng cùng nhận một khóa tham chiếu |

Ba trục phải cùng đạt. Tên BP giống nhau không đủ chứng minh cùng đối tác. BP có tồn tại không đủ chứng minh khoản mở đã vào đúng company code. Chứng từ có trường tham chiếu không đủ chứng minh tham chiếu đó là duy nhất.

### 2.1. BP không đồng nghĩa với một vai trò duy nhất

BP biểu diễn đối tác; dữ liệu phục vụ từng quy trình nằm ở vai trò và mức tổ chức tương ứng. Một BP có thể có nhiều vai trò customer/supplier. Các mã thường gặp gồm:

| Vai trò | Ý nghĩa kiểm tra trong bài |
|---|---|
| FLCU00 | Khách hàng trong kế toán tài chính |
| FLCU01 | Khách hàng trong bán hàng |
| FLVN00 | Nhà cung cấp trong kế toán tài chính |
| FLVN01 | Nhà cung cấp trong mua hàng |

Đây là mã vai trò nghiệp vụ của BP, khác với quyền của người dùng. Việc nhìn thấy FLCU00 không chứng minh người kiểm tra được phép hạch toán; việc người dùng mở được BP cũng không chứng minh BP đã có đủ dữ liệu cho công ty cần dùng. SAP mô tả các vai trò customer/supplier có thể cùng được gán cho một BP. [SAP Help: Manage Business Partner Master Data](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/74b0b157c81944ffaac6ebc07245b9dc/e28f3bd8baff43b7a63287cf47ea5f60.html)

Số BP, số customer và số supplier là các định danh cần đối chiếu theo thiết kế đánh số và liên kết thực tế. Không mặc định chúng luôn giống nhau. Trong CD-09, BP-A, BP-B và BP-C là nhãn đích của bài tập; khi dùng hệ thống thử, phải ghi thêm số kỹ thuật thực tế được tạo hoặc được liên kết.

### 2.2. Có dữ liệu chung chưa chắc có đúng phạm vi

| Mức dữ liệu | Kiểm tra tối thiểu | Sai lệch có thể ảnh hưởng |
|---|---|---|
| Chung của BP | Định danh nguồn, tên, loại đối tác và các thuộc tính nhận diện được duyệt | Nhầm pháp nhân, tạo hai BP cho cùng một đối tác |
| Customer theo company code | Đúng company code, tài khoản đối chiếu, dữ liệu thanh toán cần cho phạm vi thử | Công nợ thuộc sai công ty hoặc không hạch toán được |
| Customer theo sales area | Đúng tổ hợp sales organization, distribution channel và division | Không dùng được đúng quy trình bán hàng |
| Supplier theo company code | Đúng company code và dữ liệu kế toán/chi trả cần thiết | Công nợ nhà cung cấp sai phạm vi |
| Supplier theo purchasing organization | Đúng tổ chức mua hàng và dữ liệu mua hàng cần dùng | Không phục vụ được quy trình mua hàng trong phạm vi đã chọn |

Với khách hàng, SAP phân biệt dữ liệu chung và company code của vai trò FLCU00 với dữ liệu chung và sales area của FLCU01. Vì vậy kiểm tra theo từng dòng phạm vi đã duyệt, không chỉ đếm BP. [SAP Help: Creating a Customer Master Record](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/9905622a5c1f49ba84e9076fc83a9c2c/eda80453348d2851e10000000a44538d.html)

Không yêu cầu thêm mọi sales area hay purchasing organization khi nghiệp vụ không cần. Đối chiếu cả hai chiều: thiếu phạm vi cần dùng và có thêm phạm vi ngoài phê duyệt. Nếu chỉ bổ sung cấp tổ chức cho một customer đã tồn tại, phải chọn đối tượng/cách mở rộng được phiên bản hỗ trợ; không tự coi việc nạp lại đối tượng tạo mới là một thao tác cập nhật. [SAP Help: Customer - extend existing record by new org levels](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/b127a62235874379bd4f8fbaf1cea619.html)

CT09 là công ty của tình huống. Bộ đề chưa cung cấp mã company code kỹ thuật, sales area, purchasing organization hay số tài khoản đối chiếu. Trong biên bản thực hành, đánh dấu các ô đó là **cần xác nhận từ cấu hình và bảng phạm vi được duyệt**. Không bịa mã để biến một kiểm tra chưa thực hiện thành PASS.

## 3. Thiết kế chuỗi khóa có thể truy vết

### 3.1. Tách khóa nguồn, ánh xạ và khóa đích

Một chuỗi truy vết tốt gồm:

```text
Hệ nguồn + mã đối tác gốc
    -> ánh xạ nhận diện đã được nghiệp vụ duyệt
    -> số BP và số customer/supplier thực tế ở đích

Hệ nguồn + khóa dòng/chứng từ gốc
    -> mã lượt chạy + kết quả xử lý đối tượng
    -> khóa chứng từ và dòng hạch toán thực tế ở đích
```

Không dùng tên hiển thị hoặc phần đuôi của mã đối tác làm khóa thay thế nếu chưa chứng minh được tính duy nhất. Nếu loại bỏ ký tự, bỏ số 0 đầu, đổi chữ hoa/thường hay ghép trường, phải kiểm tra các mã khác nhau có bị biến thành cùng kết quả hay không.

Trong ca này, A-09 và B-09 là hai mã khác nhau. Rút cả hai thành 09 làm mất thông tin nhận diện. Sửa tay bảng ánh xạ sau đó cũng chưa đủ: cần một người kiểm tra độc lập đối chiếu lại với mã gốc, không lấy bảng vừa sửa làm bằng chứng duy nhất.

Phân biệt:

- **Ánh xạ giá trị:** quy đổi mã hoặc giá trị nguồn sang giá trị hợp lệ ở đích.
- **Ánh xạ định danh:** ghi nhận đối tượng nguồn tương ứng với đối tượng nào ở đích, đặc biệt khi đích tự cấp số.
- **Khóa tham chiếu nghiệp vụ:** giúp tìm và kiểm tra dòng/chứng từ nguồn sau nạp.

Một trường tham chiếu có thể không được hệ thống kiểm tra duy nhất. Phải xác minh độ dài, khả năng giữ ký tự và quy tắc duy nhất của trường thực tế. Nếu không chứa được toàn bộ khóa, dùng quy tắc thay thế được duyệt và bảng truy vết kèm theo, không cắt ngầm.

SAP lưu ý sử dụng legacy number nhất quán trong những migration object tiếp theo để xác định ID mapping đúng khi áp dụng đánh số nội bộ. Đây là yêu cầu theo cấu trúc của đối tượng, không phải chỉ dẫn thay mọi khóa nguồn bằng số BP đích. [SAP Help: Customer](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/b251af240d9c41e9b9baf94603b9491a.html)

### 3.2. Hồ sơ ánh xạ tối thiểu

| Nhóm | Trường cần lưu |
|---|---|
| Nhận diện nguồn | Hệ nguồn, mã đối tác gốc, khóa khoản mở gốc |
| Đích kỳ vọng | Nhãn BP được duyệt, vai trò, phạm vi tổ chức, tài khoản đối chiếu kỳ vọng |
| Đích quan sát | Số BP/customer/supplier thực tế; khóa chứng từ và dòng đích |
| Nội dung đối chiếu | Tiền tệ, số tiền có dấu, ngày đến hạn, trạng thái khoản mở |
| Kiểm toán | Mã lượt chạy, phiên bản ánh xạ, thời điểm, người lập và người kiểm tra |

Mã lượt chạy giúp phân biệt bằng chứng R1 và R2; không dùng mã lượt chạy để hợp thức hóa việc tạo thêm một khoản mở cho cùng khóa nguồn. Trong CD-09, mỗi khóa khoản mở phải còn đúng một dòng nghiệp vụ có hiệu lực sau xử lý.

Với chứng từ kế toán, không chỉ ghi số chứng từ rời rạc. Cần đủ ngữ cảnh như company code, năm tài chính, số chứng từ và dòng chứng từ theo báo cáo đang dùng. Nếu đối tượng di chuyển tạo số đích khác số nguồn, lưu cả hai và quan hệ giữa chúng; không bắt buộc số chứng từ phải giống nhau khi thiết kế không hỗ trợ.

## 4. Quy trình đối chiếu sau nạp

### Bước 1. Chốt cơ sở so sánh độc lập

Lưu ảnh nguồn tại thời điểm đã thống nhất, bảng ánh xạ được duyệt và bảng phạm vi tổ chức. Ghi tiêu chí lọc khoản mở, tiền tệ, dấu Nợ/Có và đơn vị số liệu.

Không xây “nguồn kỳ vọng” bằng cách xuất lại bảng ánh xạ sai từ lượt nạp rồi so với chính kết quả của lượt đó. Phép so như vậy có thể khớp hoàn toàn trong khi sai khách hàng.

Tách ba loại trạng thái:

- Kết quả kỹ thuật của tác vụ nạp.
- Đối tượng/chứng từ thực sự đã được ghi nhận ở đích.
- Kết quả nghiệp vụ đã đối chiếu.

Tác vụ thành công là bằng chứng kỹ thuật; nghiệp vụ đạt cần thêm kết quả kiểm tra phía đích.

### Bước 2. Kiểm tra phủ đủ và không trùng

Đối chiếu toàn bộ tập khóa dự kiến với tập khóa quan sát, kể cả các bản ghi bị từ chối.

```text
Với mỗi khóa nguồn trong phạm vi:
    0 dòng đích có hiệu lực -> thiếu hoặc bị từ chối; điều tra nhật ký
    1 dòng đích có hiệu lực -> tiếp tục so BP, phạm vi và thuộc tính
    trên 1 dòng đích có hiệu lực -> trùng; dừng nghiệm thu

Với mỗi dòng đích thuộc phạm vi lượt chạy:
    không tìm được khóa nguồn được duyệt -> dòng ngoài phạm vi; điều tra
```

Không chỉ nối những dòng có mặt ở cả hai phía rồi kết luận. Cách đó có thể làm biến mất đối tượng bị từ chối khỏi báo cáo. Báo cáo phải thể hiện riêng thiếu, thừa, trùng và không ánh xạ được. Đây là đặc tả đối chiếu, không phải câu lệnh chạy trực tiếp vào cơ sở dữ liệu SAP.

Các quan hệ nhiều-một có thể có chủ đích trong dự án hợp nhất đối tác, nhưng cần thiết kế và phê duyệt riêng. CD-09 không cho phép dùng lý do đó để gộp A-09 và B-09 hoặc gộp các khoản mở.

### Bước 3. So từng khoản với đích kỳ vọng

Ở mỗi khóa nguồn, kiểm tra đồng thời:

1. Đúng BP và customer/supplier liên kết.
2. Đúng vai trò cần dùng và đúng đơn vị tổ chức đã duyệt.
3. Đúng số tiền, dấu và tiền tệ.
4. Đúng hạn thanh toán và thuộc tính dùng xác định tuổi nợ.
5. Đúng tài khoản và trạng thái khoản mở.
6. Có khóa chứng từ đích đủ để một người khác mở lại đúng dòng.

Kiểm tra ngày đến hạn thực tế trên khoản mở. Chỉ thấy mã điều khoản thanh toán giống nhau chưa đủ, vì ngày cơ sở hoặc các giá trị chuyển sang chứng từ có thể khác. Nếu hệ thống hiển thị theo thời điểm khác ảnh chốt, phải giải thích chênh lệch ngày và các giao dịch phát sinh.

Với số tiền, chuyển cùng đơn vị trước khi so. Trong CD-09, 80 triệu đồng tương ứng 80.000.000 VND. Nhập 80 vào trường đang yêu cầu đơn vị đồng sẽ sai quy mô dù báo cáo bài tập viết 80.

### Bước 4. Tổng hợp nhiều chiều, rồi quay về dòng lỗi

Quy ước trong bài:

```text
Chênh lệch = Giá trị đích - Giá trị nguồn kỳ vọng
```

Tổng hợp theo đối tác, company code, tài khoản, tiền tệ và nhóm đến hạn. Tổng đúng không thay thế kiểm tra dòng; kiểm tra dòng cũng cần được tổng hợp để phát hiện sai phạm vi lọc.

Một thiết kế báo cáo hữu ích có các cột:

| Khóa nguồn | BP kỳ vọng | BP thực tế | Phạm vi kỳ vọng/thực tế | Tiền nguồn/đích | Hạn nguồn/đích | Số dòng đích | Kết luận |
|---|---|---|---|---|---|---:|---|
| Khóa gốc chưa rút gọn | Từ bảng được duyệt | Từ dữ liệu đích | Ghi cụ thể hoặc chưa xác nhận | Cùng dấu và đơn vị | Ngày thực tế | Đếm theo khóa gốc | PASS hoặc mã lỗi |

Không bù chéo chênh lệch giữa hai BP. Một bên thiếu và bên kia thừa cùng số tiền là dấu hiệu cần điều tra ánh xạ, không phải lý do bỏ qua.

### Bước 5. Kiểm tra tính nhất quán FI và liên phân hệ

Đối chiếu khoản mở với tài khoản đối chiếu và tổng sổ cái trên cùng phạm vi. Các đối tượng khác vẫn cần đúng khóa đích và báo cáo chuyên trách, nhưng không cộng các thước đo khác nhau thành một số “tổng dữ liệu đã di chuyển”.

Đối tượng FI - Accounts receivable open item có Customer và G/L account trong các dữ liệu tiên quyết. Phải kiểm tra yêu cầu đúng phiên bản trước khi tải khoản mở; không suy rằng có BP chung là đã đủ điều kiện. [SAP Help: FI - Accounts receivable open item](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/d3a3eb7caa1842858bf0372e17ad3909/c633ded541d44facae2a4938fd3c2e3c.html)

Trong bài thử:

- Nếu nạp khoản mở đã tạo số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.
- Tài sản FA-01 có giá trị còn lại 90 từ nguyên giá 120 trừ hao mòn 30; không ghi thêm 90 vào sổ cái như một tài sản thứ hai.
- Tồn kho phải kiểm tra cả lượng, giá trị và chuỗi khóa đích; 60 triệu tự nó không chứng minh hàng đã vào đúng nơi.

Các kiểm tra này giúp tránh kết luận sai rằng một bảng cân đối cân là đủ điều kiện nghiệm thu.

## 5. Xử lý sai lệch và tải lại có kiểm soát

| Dấu hiệu | Hướng điều tra | Điều kiện trước khi đóng lỗi |
|---|---|---|
| BP tồn tại nhưng khoản mở bị từ chối | Vai trò kế toán, company code, dữ liệu bắt buộc và phụ thuộc của đối tượng | Dữ liệu chủ hợp lệ, khoản mở được tạo đúng và truy vết được |
| Tổng công nợ đúng, số theo BP lệch đối ứng | Chuẩn hóa khóa, bảng ánh xạ, liên kết BP/customer | Từng khóa gốc khớp đúng BP và hạn thanh toán |
| Một khóa nguồn có nhiều dòng | Đầu vào trùng, chạy lại không kiểm soát, không đặt lại dữ liệu cũ | Còn đúng số dòng có hiệu lực theo thiết kế |
| BP đúng nhưng company code sai | Bảng phạm vi, giá trị mặc định, cấu hình/ánh xạ tổ chức | Chứng từ và dữ liệu chủ khớp phạm vi được duyệt |
| Đúng tiền nhưng không truy được nguồn | Khóa bị cắt, dùng tên làm khóa, thiếu liên kết chứng từ | Có đường dẫn kiểm toán từ nguồn đến dòng đích |

Giữ nguyên nhật ký lượt sai. Không sửa báo cáo để che lỗi, không thay BP trực tiếp trên chứng từ đã hạch toán bằng cách sửa bảng cơ sở dữ liệu.

Trong môi trường thử có thể đặt lại, trình tự khắc phục là:

1. Đánh dấu các dòng sai và xác định tác động, kể cả dòng đã ghi nhận một phần.
2. Sửa bảng ánh xạ/đầu vào theo quy trình của phương án thử, có người kiểm tra độc lập.
3. Chọn thủ tục đặt lại, khôi phục hoặc đảo hợp lệ cho dữ liệu đã tạo. Xác nhận phạm vi bị tác động trước khi thực hiện.
4. Kiểm tra dữ liệu cũ không còn tạo nghĩa vụ hoặc số dư trùng.
5. Chạy lại đúng phần cần xử lý theo thứ tự phụ thuộc.
6. Đối chiếu lại từ ảnh nguồn ban đầu và bảng ánh xạ đã được duyệt lại.

Không giả định có thể tùy ý sửa ánh xạ nội bộ của Cockpit sau khi đã nạp. Khả năng sửa, chạy lại, mở rộng hoặc đặt lại phụ thuộc đối tượng và phiên bản. Việc sửa bảng ánh xạ của bài tập không đồng nghĩa mọi dữ liệu đã hạch toán tự đổi theo.

Đối với nhánh thử lỗi dữ liệu bắt buộc, ghi chính xác đối tượng nào bị từ chối, đối tượng nào đã ghi thành công. Không mặc định cả lượt được hoàn tác tự động. Khắc phục dữ liệu chủ trước khi tải các khoản mở phụ thuộc; không tải lại cả phần đã thành công nếu việc đó có thể tạo trùng.

**Chạy lại an toàn là tiêu chí phải kiểm chứng, không phải bảo đảm tự động của công cụ:** cùng đầu vào phải vẫn giữ đúng một dòng nghiệp vụ có hiệu lực cho từng khóa nguồn trong CD-09. Việc thay mã lượt chạy không tự tạo ra tính chất này.

## 6. Thực hành CD-09: đối chiếu khóa sau lượt R1

### 6.1. Dữ liệu và bằng chứng được cấp

Công ty CT09 dùng VND. Chốt nguồn lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Số tiền trong các bảng sau tính bằng **triệu đồng**.

Bảng được nghiệp vụ duyệt:

| Khóa khoản nguồn | Khách nguồn | BP đích đúng | Số tiền | Hạn thanh toán |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026 |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026 |

Hai khoản vẫn đang mở tại thời điểm chốt. Bảng cân đối thử nguồn có tổng Nợ 350 và tổng Có 350. Phải thu là 130. Các số kiểm soát liên quan khác: phải trả AP-01/BP-C là 70; tiền gửi BK-01/NH-01 là 40.

Trong lượt R1:

- Bước chuẩn hóa rút cả A-09 và B-09 thành khóa 09.
- Bảng ánh xạ sửa tay đã ghép AR-01 sang BP-B và AR-02 sang BP-A.
- Đích vẫn có hai khoản phải thu với số tiền gốc được giữ nguyên; tổng phải thu 130 và sổ cái cân.
- Nhật ký R1 phải được giữ lại.

Những mã tổ chức và tài khoản kỹ thuật chưa có trong đề phải được ghi “chưa xác nhận”, không tự điền.

### 6.2. Yêu cầu người học

Trước khi đọc phần tự đối chiếu, lập báo cáo trả lời:

1. Hai khoản R1 thuộc BP nào, hạn thanh toán nào và khóa nguồn nào?
2. Theo quy ước đích trừ nguồn, BP-A và BP-B chênh lệch bao nhiêu? Tổng chênh lệch là bao nhiêu?
3. Khoản quá hạn đang thuộc đúng khách hay sai khách? Vì sao báo cáo tổng 130 không phát hiện được lỗi?
4. Những bằng chứng nào còn thiếu để ký phần phạm vi tổ chức và tài khoản đối chiếu?
5. Đề xuất trình tự chuyển từ R1 sang R2 mà không nạp chồng hai khoản mới.
6. Sau R2, làm thế nào chứng minh việc chạy lại cùng đầu vào không tạo thêm khoản mở?

Làm hai nhánh thử riêng, không cộng dồn kết quả:

- **Nhánh từ chối:** từ bản thử độc lập, bỏ một trường bắt buộc theo cấu hình của BP-B; quan sát đối tượng bị từ chối và thứ tự tải lại.
- **Nhánh giao dịch:** từ bản sao sau R2 đúng, thử thu 20 triệu cho AR-01; kiểm tra BP còn nợ và tiền gửi.

## 7. Tự đối chiếu kết quả

### 7.1. R1 sai ở định danh dù tổng khớp

| Khóa nguồn | BP kỳ vọng | BP thực tế R1 | Tiền R1 | Hạn được giữ trên khoản | Kết luận |
|---|---|---|---:|---|---|
| AR-01 | BP-A | BP-B | 80 | 25/09/2026 | Sai BP; khoản quá hạn bị gán cho khách B |
| AR-02 | BP-B | BP-A | 50 | 12/10/2026 | Sai BP; khoản chưa đến hạn bị gán cho khách A |

Tổng hợp theo BP phải dùng bảng kỳ vọng độc lập:

| BP | Nguồn kỳ vọng | Đích R1 | Đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Có hai khoản trước và sau, tổng tiền không đổi. Vì hai khoản bị hoán đổi chủ thể, tổng và số lượng không báo lỗi. Tại ảnh chốt, 80 triệu quá hạn lẽ ra thuộc BP-A nhưng đang xuất hiện ở BP-B; 50 triệu chưa đến hạn lại xuất hiện ở BP-A.

Hai khoản mở đều không đạt. Tiêu chí CD-09 không cho phép lệch khóa, số lượng hay tiền trên bất kỳ khoản mở nào. Cần đánh dấu cả AR-01 và AR-02; không đóng lỗi bằng lý do “tổng chênh lệch bằng 0”.

Bộ số tổng Nợ/Có 350 chỉ là kiểm soát cân đối. Nó không thay thế đối chiếu theo khách hàng, chứng từ, hạn thanh toán và tài khoản.

### 7.2. R2 và bằng chứng chạy lại

Sau thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử và sau khi sửa ánh xạ:

| Khóa nguồn | BP đúng | Số dòng khoản mở có hiệu lực | Tiền | Hạn |
|---|---|---:|---:|---|
| AR-01 | BP-A | 1 | 80 | 25/09/2026 |
| AR-02 | BP-B | 1 | 50 | 12/10/2026 |

Đây là kết quả kỳ vọng, không phải tuyên bố một hệ thống đã được chạy thực tế. Để nghiệm thu, gắn thêm khóa chứng từ đích, kết quả kiểm tra vai trò/phạm vi và tài khoản thực tế.

Khi thử xử lý lại cùng đầu vào, phải chứng minh:

- Không xuất hiện khoản mở thứ hai có hiệu lực cho AR-01 hoặc AR-02.
- Không còn khoản sai của R1 tạo thêm công nợ.
- Nhật ký đặt lại/đảo và liên kết chứng từ cũ vẫn được giữ theo thủ tục đã chọn.
- Số tiền theo BP, hạn và tổng phải thu không đổi so với R2 đúng.
- Mỗi dòng nguồn tìm được đúng một kết quả nghiệp vụ có hiệu lực, đồng thời có thể lần lại lịch sử kỹ thuật.

Nếu dùng chứng từ đảo thay vì đặt lại ảnh hệ thống, có thể còn nhiều dòng lịch sử kỹ thuật. Cần giải thích quan hệ chứng từ gốc, đảo và khoản mở hiện hành; không đếm mọi dòng lịch sử như các khoản mở mới.

### 7.3. Nhánh thiếu trường bắt buộc của BP-B

Trường bị bỏ phải thực sự là trường bắt buộc trong cấu hình và cấu trúc nhập đang thử; đề không chỉ định một tên trường cố định cho mọi hệ thống.

Bằng chứng cần có:

1. Thông báo từ chối gắn với khóa nguồn của BP-B và tên trường thực tế.
2. Trạng thái dữ liệu chủ và khoản mở đã/ chưa được ghi nhận.
3. Kết quả của khoản AR-02 phụ thuộc BP-B.
4. Kết quả sau bổ sung trường, xử lý dữ liệu chủ hợp lệ rồi tải phần phụ thuộc còn thiếu.
5. Báo cáo cuối chứng minh không có bản ghi trùng từ phần đã thành công.

Nếu BP-B hoặc dữ liệu kế toán cần dùng chưa tồn tại hợp lệ, không coi khoản mở AR-02 là sẵn sàng. Nếu một BP cũ đã có sẵn làm khoản mở vẫn được tạo, đó là kết quả cần điều tra và ghi nhận, không được suy từ lỗi nạp dữ liệu chủ rằng toàn bộ dữ liệu đích đã vắng mặt.

### 7.4. Nhánh thu tiền từ bản sao sau R2

Với khoản thu 20 triệu gắn đúng AR-01:

| Chỉ tiêu | Trước thử | Sau thử |
|---|---:|---:|
| Công nợ còn lại của AR-01 tại BP-A | 80 | 60 |
| Công nợ BP-B | 50 | 50 |
| Tổng phải thu còn lại | 130 | 110 |
| Tiền gửi NH-01 | 40 | 60 |

Kết quả cần chứng minh là nghĩa vụ còn lại và đường truy vết tới AR-01. Tùy cách xử lý thanh toán được chọn, hệ thống có thể giữ khoản thanh toán riêng hoặc tạo khoản dư; không mặc định dòng gốc luôn bị sửa trực tiếp từ 80 thành 60. Phải lần được từ khoản thu đến chứng từ và khách hàng đúng.

Giao dịch thử chỉ nằm trong bản sao phục vụ kiểm chứng. Loại nó khỏi biên bản số dư chốt 20:00. Không dùng số tiền gửi 60 hay phải thu 110 làm số chốt di chuyển.

## 8. Hồ sơ nghiệm thu và giới hạn quyết định vận hành

Một kết luận đối chiếu nên nêu rõ:

```text
Mã lượt / ảnh dữ liệu:
Thời điểm chốt và múi giờ:
Phạm vi tổ chức đã kiểm tra:
Phiên bản bảng ánh xạ:
Số khóa nguồn / số khoản mở có hiệu lực / số thiếu / số trùng:
Sai lệch theo BP, chứng từ, hạn, tài khoản và tiền tệ:
Khóa sai -> khóa đúng và bằng chứng xử lý:
Các kiểm tra chưa hoàn tất:
Người thực hiện / người kiểm tra / người ký:
Kết luận đạt hoặc không đạt, kèm điều kiện:
```

Trong CD-09, trưởng tài chính ký đối chiếu công nợ và sổ cái. Trưởng kho ký lượng và giá trị cho phần kho. Trưởng vận hành xác nhận thời gian và khả năng phục hồi. Ban chỉ đạo ký quyết định cuối. Nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định là ba loại bằng chứng khác nhau.

Đối chiếu đúng dữ liệu là điều kiện cần nhưng không đủ để mở hệ thống. Ở lần diễn tập có lỗi R1, tại 22:10, sửa/chạy R2 cần 40 phút và kiểm chứng lại cần 20 phút, tức dự kiến xác nhận lúc 23:10. Mốc quyết định cuối là 22:45 vì phải dành 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng trước hạn 00:00 ngày 01/10. Không chờ đến 23:10. Chủ nghiệp vụ không ký R1; ban chỉ đạo hoãn và bắt đầu khôi phục trước hoặc tại 22:45.

Ở lần diễn tập độc lập tiếp theo, R2 đúng và thử giao dịch xong trước 22:35 vẫn chỉ được phê duyệt sau khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 phải có người theo dõi và được nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch. Không cộng OFF-09 vào ảnh chốt 20:00. Theo dõi tác vụ nền, giao diện và số dư sau mở lại để phân biệt phát sinh mới với dữ liệu bị thiếu hoặc nạp trùng.

## 9. Danh sách kiểm tra trước khi kết luận

- [ ] Ảnh nguồn, thời điểm chốt, phạm vi và quy ước số tiền đã được chốt.
- [ ] Khóa nguồn gốc được giữ; các phép chuẩn hóa không làm gộp khóa ngoài thiết kế.
- [ ] Có bảng đối chiếu độc lập từ mã nguồn sang BP/customer/supplier thực tế.
- [ ] Vai trò và từng cấp tổ chức cần dùng được kiểm tra bằng dữ liệu thực tế.
- [ ] Không có khoản mở thiếu, thừa, trùng hoặc sai đối tác.
- [ ] Số tiền, dấu, tiền tệ, hạn, tài khoản và khóa chứng từ đích đều khớp.
- [ ] Tổng hợp theo BP và tài khoản khớp; không dùng chênh lệch bù trừ để bỏ lỗi.
- [ ] Đã phân biệt số dư tạo từ khoản mở với số dư tổng, không ghi kép.
- [ ] R1 được giữ; R2 có bằng chứng xử lý dữ liệu cũ và chạy lại không tạo trùng.
- [ ] Nhánh thử từ chối và giao dịch được tách riêng khỏi ảnh chốt.
- [ ] Phần chưa xác nhận còn hiển thị rõ; đúng người ký đúng loại bằng chứng.

**Điểm ghi nhớ:** luôn chứng minh đường đi từ khóa gốc tới đúng đối tác, đúng phạm vi và đúng dòng chứng từ. Một con số tổng khớp không thể thay cho đường truy vết đó.

