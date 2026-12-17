# Thử mẫu hóa đơn tiếng Việt, trường bắt buộc và phản hồi từ nhà cung cấp mô phỏng

## Mục tiêu thực hành

Sau bài học, người học có thể:

1. Thiết kế và rà soát mẫu hóa đơn điện tử tiếng Việt cho một pháp nhân tại Việt Nam, phân biệt **trường bắt buộc, trường có điều kiện và trường tùy chọn**.
2. Kiểm tra tên, địa chỉ, mã số thuế, thông tin người mua, hàng hóa/dịch vụ, số tiền, thuế, thời điểm lập, thời điểm ký số và mã cơ quan thuế theo loại hóa đơn.
3. Thiết lập dữ liệu hóa đơn theo đúng pháp nhân, chi nhánh/địa điểm kinh doanh, ký hiệu và chứng thư số trong môi trường triển khai nhiều đơn vị.
4. Thực hiện một lượt thử từ tạo hóa đơn, kiểm tra XML/bản thể hiện, ký số mô phỏng, nhận phản hồi nhà cung cấp và xử lý lỗi.
5. Ghi bằng chứng đạt/không đạt, phân biệt lỗi dữ liệu, cấu hình, tích hợp và quy trình; xác định ai được quyền sửa hoặc yêu cầu nhà cung cấp điều chỉnh hóa đơn.

Bài thuộc chương **Triển khai nhiều đơn vị và bản địa hóa** của module **ERP_IMPLEMENTATION**. Triển khai ERP cần tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu và chuyển đổi hệ thống. Khi một tập đoàn có nhiều công ty, chi nhánh hoặc địa điểm kinh doanh tại Việt Nam, mẫu hóa đơn phải phản ánh đúng **chủ thể bán, thông tin người mua, nghiệp vụ, chính sách thuế và loại hóa đơn** của từng giao dịch. Một mẫu in đẹp nhưng dùng sai mã số thuế hoặc sai dữ liệu XML vẫn không đạt yêu cầu.

> **Phạm vi và ngày tham chiếu:** Bài học cập nhật theo quy định có hiệu lực tại ngày **15/12/2026**. Nghị định **254/2026/NĐ-CP** và Thông tư **91/2026/TT-BTC** cùng có hiệu lực từ **01/07/2026**; Nghị định 254 thay thế Nghị định 123/2020/NĐ-CP và Nghị định 70/2025/NĐ-CP từ ngày này. Khi triển khai thật, kế toán thuế/pháp chế phải kiểm tra loại hóa đơn, ngành nghề, ngoại lệ và văn bản sửa đổi có hiệu lực tại ngày giao dịch. Bài lab dùng dữ liệu giả lập, **không phải hóa đơn hợp pháp để phát hành hoặc kê khai**.

## 1. Hóa đơn tiếng Việt trong ERP đa pháp nhân

Hóa đơn điện tử là một đầu ra pháp lý và kế toán của giao dịch, đồng thời là dữ liệu đi qua ERP, hệ thống hóa đơn điện tử, cơ quan thuế và người mua. Vì vậy, kiểm thử phải xem ít nhất hai lớp:

- **Dữ liệu hóa đơn có cấu trúc:** trường dữ liệu, kiểu dữ liệu, quan hệ giữa người bán/người mua, dòng hàng, thuế, tổng tiền, chữ ký và trạng thái truyền nhận.
- **Bản thể hiện cho người đọc:** tiếng Việt, cách trình bày, dấu câu/số, đơn vị tính, số tiền bằng số và bằng chữ, ký hiệu, ngày tháng, mã tra cứu/QR nếu áp dụng.

Hai lớp phải phản ánh cùng một nghiệp vụ. Không được chỉ sửa PDF cho đẹp trong khi XML còn sai; cũng không được coi việc file XML hợp lệ về cấu trúc là đủ nếu nội dung nghiệp vụ hoặc thông tin đăng ký sai.

### 1.1. Vì sao triển khai nhiều đơn vị cần cấu hình riêng?

Một tập đoàn có thể dùng chung ERP, danh mục hàng hóa, khách hàng và quy trình phê duyệt, nhưng mỗi pháp nhân có thông tin đăng ký và quyền phát hành hóa đơn riêng. Trước khi tạo mẫu, cần xác định:

| Phạm vi | Thông tin cần kiểm soát |
|---|---|
| **Pháp nhân bán** | Tên pháp lý, mã số thuế, địa chỉ đăng ký, tình trạng sử dụng hóa đơn, loại hóa đơn và người chịu trách nhiệm. |
| **Chi nhánh/địa điểm kinh doanh** | Tên, mã, địa chỉ và mã số thuế/đăng ký liên quan nếu pháp luật yêu cầu thể hiện; quy tắc chọn địa điểm xuất hóa đơn. |
| **Đăng ký hóa đơn** | Loại hóa đơn, ký hiệu mẫu số, ký hiệu hóa đơn, dải số và phương thức có mã/không có mã theo đăng ký áp dụng. |
| **Chữ ký số** | Chứng thư của đúng tổ chức/cá nhân có thẩm quyền, thời hạn hiệu lực, quyền sử dụng và quy trình gia hạn. |
| **Dữ liệu người mua** | Tên, địa chỉ, mã số thuế hoặc mã số đơn vị có quan hệ với ngân sách/số định danh cá nhân theo trường hợp. |
| **Thuế và kế toán** | Phân loại hàng hóa/dịch vụ, thuế suất theo thời điểm, tài khoản, cách làm tròn và đối chiếu công nợ. |
| **Nhà cung cấp dịch vụ hóa đơn** | Môi trường thử/sản xuất, kết nối, trạng thái gửi, phản hồi kỹ thuật và lưu trữ chứng từ. |

Không lấy thông tin của công ty mẹ để tự động thay cho công ty con. Cũng không mặc định mọi chi nhánh có một mã số thuế riêng hoặc được dùng chung một ký hiệu hóa đơn; phải đối chiếu hồ sơ đăng ký và cách tổ chức phát hành đã được xác nhận.

### 1.2. Nguồn quy định dùng trong bài

Nghị định 254/2026/NĐ-CP quy định nội dung hóa đơn tại **Điều 10 và Phụ lục kèm theo**; Điều 10 cũng phân biệt hóa đơn điện tử thông thường với hóa đơn điện tử khởi tạo từ máy tính tiền. Thông tư 91/2026/TT-BTC hướng dẫn một số nội dung triển khai Nghị định 254. Các trường hợp hóa đơn không nhất thiết có đầy đủ nội dung được quy định cụ thể; không được tự bỏ trường chỉ vì một nhà cung cấp phần mềm cho phép để trống.

Nguồn văn bản chính thức:

- [Nghị định 254/2026/NĐ-CP – toàn văn trên Cổng thông tin điện tử Chính phủ](https://xaydungchinhsach.chinhphu.vn/toan-van-nghi-dinh-so-254-2026-nd-cp-ve-hoa-don-dien-tu-chung-tu-dien-tu-119260713164251972.htm).
- [Nghị định 254/2026/NĐ-CP – bản PDF trên Cục Thuế](https://web.gdt.gov.vn/wps/wcm/connect/3bf75d42-c2df-4f5f-a8b7-1a4770a06367/254_2026_ND-CP_30062026-signed.pdf?CACHEID=ROOTWORKSPACE3bf75d42-c2df-4f5f-a8b7-1a4770a06367&MOD=AJPERES).
- [Thông tư 91/2026/TT-BTC – thông tin văn bản và tệp đính kèm trên Cổng thông tin điện tử Chính phủ](https://vanban.chinhphu.vn/?docid=219006&pageid=27160).
- [Cục Thuế giới thiệu những điểm mới của Nghị định 254 và Thông tư 91](https://xaydungchinhsach.chinhphu.vn/nhung-diem-moi-cua-nghi-dinh-254-2026-nd-cp-va-thong-tu-91-2026-tt-btc-ve-hoa-don-dien-tu-chung-tu-dien-tu-119260717143502375.htm).

## 2. Trường hóa đơn: bắt buộc, có điều kiện và tùy chọn

Với hóa đơn điện tử thông thường, Điều 10 Nghị định 254/2026/NĐ-CP quy định các nội dung phải có. Khi thiết kế ERP, nên biểu diễn chúng thành **quy tắc kiểm tra theo loại hóa đơn**, thay vì đặt mọi trường vào một biểu mẫu duy nhất và đánh dấu tất cả là bắt buộc trong mọi tình huống.

### 2.1. Các nội dung cơ bản phải có

| Nhóm | Trường cần thể hiện | Kiểm tra trong ERP |
|---|---|---|
| Nhận diện loại hóa đơn | **Tên hóa đơn, ký hiệu hóa đơn, ký hiệu mẫu số hóa đơn** | Đúng loại hóa đơn và thông tin đăng ký của pháp nhân phát hành. |
| Số chứng từ | **Số hóa đơn** | Theo quy tắc số hóa đơn, không trùng trong cùng phạm vi ký hiệu; có truy vết lần lập. |
| Người bán | **Tên, địa chỉ, mã số thuế** | Khớp hồ sơ đăng ký của người bán; đúng pháp nhân/địa điểm áp dụng. |
| Người mua | **Tên, địa chỉ, mã số thuế hoặc mã số đơn vị có quan hệ với ngân sách hoặc số định danh cá nhân** | Chọn đúng nhóm người mua và quy tắc áp dụng; không lấy nhầm dữ liệu từ hồ sơ khác. |
| Hàng hóa/dịch vụ | **Tên, đơn vị tính, số lượng, đơn giá** | Dòng hàng phản ánh đúng giao dịch; dịch vụ có quy tắc riêng về đơn vị tính. |
| Tiền và thuế | **Thành tiền chưa có VAT, thuế suất VAT, tổng VAT theo từng loại thuế suất, tổng VAT, tổng thanh toán đã có VAT** | Tính lại từ dòng hàng và chính sách thuế theo ngày giao dịch; không nhập tổng tiền độc lập không có đối soát. |
| Chữ ký | **Chữ ký của người bán và chữ ký của người mua** theo quy định; hóa đơn điện tử nhìn chung không nhất thiết phải có chữ ký số của người mua, trừ trường hợp hai bên có thỏa thuận | Chữ ký người bán đúng chủ thể; chữ ký người mua được xử lý theo trường hợp và thỏa thuận. |
| Thời điểm | **Thời điểm lập hóa đơn** theo quy định và hiển thị ngày/tháng/năm; **thời điểm ký số** | Lưu riêng thời điểm nghiệp vụ và thời điểm ký; không lấy ngày máy chủ thay cho thời điểm lập. |
| Mã cơ quan thuế | **Mã của cơ quan thuế đối với hóa đơn điện tử có mã** | Bắt buộc theo loại hóa đơn có mã; không yêu cầu trường này với hóa đơn không có mã. |
| Khoản bổ sung | **Phí, lệ phí thuộc ngân sách, chiết khấu thương mại, khuyến mại và nội dung liên quan nếu có** | Chỉ hiển thị khi phát sinh; tính và đối chiếu theo chính sách. |

### 2.2. Người mua và chữ ký: không áp một quy tắc cho mọi đối tượng

- **Người mua là doanh nghiệp/hộ kinh doanh/cá nhân kinh doanh có mã số thuế:** tên, địa chỉ và mã số thuế cần thể hiện đúng theo hồ sơ đăng ký. Nếu người mua cung cấp mã số đơn vị có quan hệ với ngân sách thì áp dụng trường tương ứng.
- **Người mua là người tiêu dùng cá nhân:** khi cung cấp tên, địa chỉ và số định danh cá nhân, thể hiện theo trường hợp quy định. Nếu không cung cấp các thông tin này, hóa đơn thể hiện rõ **“Bán cho người tiêu dùng”**, trừ các trường hợp đặc thù được phép không thể hiện thông tin người mua.
- **Chữ ký số người mua:** không phải trường bắt buộc chung cho mọi hóa đơn điện tử. Chỉ yêu cầu khi thuộc trường hợp quy định hoặc hai bên có thỏa thuận phù hợp. Không từ chối hóa đơn chỉ vì thiếu chữ ký người mua nếu trường hợp đó không yêu cầu.
- **Chữ ký người bán:** với doanh nghiệp/tổ chức là chữ ký số của doanh nghiệp/tổ chức; với cá nhân là chữ ký số của cá nhân hoặc người được ủy quyền theo quy định. Một số loại hóa đơn có ngoại lệ riêng tại Phụ lục.

### 2.3. Hàng hóa, dịch vụ và đơn vị tính

Tên hàng hóa/dịch vụ trên hóa đơn phải thể hiện bằng **tiếng Việt**, phù hợp quy định. Nếu bán nhiều chủng loại, phải thể hiện chi tiết đến từng chủng loại. Nếu pháp luật quy định mã định danh hàng hóa/dịch vụ, cần thể hiện cả tên và mã theo yêu cầu.

Đơn vị tính của hàng hóa căn cứ tính chất, đặc điểm và quy định đo lường, ví dụ cái, chiếc, hộp, kg, mét hoặc m³. Với dịch vụ, hóa đơn **không nhất thiết phải có tiêu thức đơn vị tính**; cách xác định đơn vị phụ thuộc từng lần cung cấp và nội dung dịch vụ.

Các loại nghiệp vụ đặc thù có yêu cầu thêm:

- Hàng hóa phải đăng ký quyền sử dụng/quyền sở hữu có thể phải thể hiện số hiệu, ký hiệu đặc trưng theo luật chuyên ngành.
- Dịch vụ vận tải đường bộ trong nước phải thể hiện biển số phương tiện và hành trình (điểm đi–điểm đến), trừ trường hợp có quy định ngoại lệ, ví dụ hợp đồng tuyến cố định như quy định tại Phụ lục.
- Một số ngành được lập hóa đơn kèm bảng kê; khi đó bảng kê phải có thông tin và quan hệ tham chiếu theo quy định, không được coi bảng kê là tệp phụ không liên kết.

### 2.4. Trường có điều kiện và ngoại lệ

| Trường | Khi cần | Khi không nên áp dụng máy móc |
|---|---|---|
| Mã cơ quan thuế | Hóa đơn điện tử có mã | Không yêu cầu mã trên hóa đơn điện tử không có mã. |
| Thông tin người mua | Theo nhóm người mua và loại giao dịch | Một số trường hợp bán cho người tiêu dùng hoặc hóa đơn đặc thù có ngoại lệ riêng. |
| Chữ ký số người mua | Khi hai bên thỏa thuận hoặc thuộc trường hợp phải có | Không biến thành điều kiện mặc định cho mọi hóa đơn. |
| Đơn vị tính | Hàng hóa; dịch vụ theo đặc điểm và yêu cầu áp dụng | Không ép đơn vị tính hàng hóa lên mọi dòng dịch vụ. |
| Thuế suất và tiền VAT | Theo tính chất hàng hóa/dịch vụ, phương pháp tính thuế và quy định tại ngày lập | Không dùng một thuế suất cố định cho toàn bộ SKU hoặc mọi pháp nhân. |
| Phí/chiết khấu/khuyến mại | Khi có phát sinh | Không tạo số 0 hoặc nội dung giả để lấp trường. |
| Nội dung ngành nghề hoặc mã chuyên ngành | Khi pháp luật hoặc loại nghiệp vụ yêu cầu | Không nhầm trường khuyến khích/tùy chọn với trường bắt buộc chung. |

Nghị định 254 có quy định riêng cho hóa đơn điện tử khởi tạo từ máy tính tiền, một số hóa đơn đặc thù, tem/vé/thẻ, vận tải hàng không và các trường hợp khác tại Phụ lục. **Trước khi thiết kế mẫu phải chốt loại hóa đơn và tình huống sử dụng**; không lấy checklist hóa đơn VAT thông thường để kết luận mọi mẫu đều thiếu trường.

### 2.5. Bộ nội dung riêng cho hóa đơn điện tử khởi tạo từ máy tính tiền

Hóa đơn điện tử khởi tạo từ máy tính tiền có kết nối dữ liệu với cơ quan thuế có bộ nội dung riêng tại Điều 10.4 Nghị định 254. Khi thử loại này, kiểm tra tối thiểu:

| Trường | Cách kiểm tra |
|---|---|
| Tên, địa chỉ, mã số thuế người bán | Khớp seller profile của pháp nhân/địa điểm áp dụng. |
| Thông tin người mua | Tên, địa chỉ, mã số thuế/số định danh cá nhân/số điện thoại **nếu người mua yêu cầu** theo trường hợp. |
| Hàng hóa/dịch vụ | Tên, đơn giá, số lượng và giá thanh toán. |
| Thành phần VAT | Nếu tổ chức kinh tế nộp thuế theo phương pháp khấu trừ, thể hiện giá bán chưa VAT, thuế suất, tiền VAT và tổng thanh toán có VAT. |
| Thời điểm lập | Ghi đúng thời điểm lập hóa đơn. |
| Mã/khả năng tra cứu | Mã cơ quan thuế nếu hóa đơn có mã; hoặc dữ liệu điện tử để người mua có thể truy xuất, kê khai thông tin đối với trường hợp tương ứng. |

Người bán gửi hóa đơn qua phương tiện điện tử hoặc cung cấp đường dẫn/mã QR để người mua tra cứu, tải hóa đơn. Không yêu cầu tất cả các trường của hóa đơn VAT thông thường xuất hiện y nguyên trên hóa đơn máy tính tiền; hãy dùng đúng bộ kiểm tra theo loại.

## 3. Quy tắc bản địa hóa tiếng Việt, số và tiền tệ

### 3.1. Ngôn ngữ

- Chữ viết hiển thị trên hóa đơn là **tiếng Việt**.
- Nếu cần thêm tiếng nước ngoài, đặt bên phải trong ngoặc đơn hoặc ngay dưới dòng tiếng Việt và dùng cỡ chữ nhỏ hơn chữ tiếng Việt.
- Nếu hiển thị tiếng Việt không dấu, phải bảo đảm không gây hiểu sai nội dung.
- Tên hàng hóa/dịch vụ cần dùng mô tả tiếng Việt phù hợp; mã SKU có thể đi kèm nhưng không nên thay thế tên hàng khi tên là nội dung cần thể hiện.

Ví dụ trình bày phù hợp:

    Máy bơm công nghiệp MP-08 (Industrial pump MP-08)

Không nên chỉ in:

    INDUSTRIAL PUMP MP-08

### 3.2. Chữ số và dấu phân cách

Hóa đơn dùng chữ số Ả-rập 0–9. Người bán có thể lựa chọn cách phân tách số theo quy định:

- Dấu chấm phân cách hàng nghìn và dấu phẩy cho phần thập phân: **1.250.000,50**.
- Hoặc dấu phẩy phân cách hàng nghìn và dấu chấm cho phần thập phân trên chứng từ kế toán: **1,250,000.50**.

Trong một mẫu, cần thống nhất định dạng giữa PDF/bản thể hiện, XML, báo cáo và màn hình ERP. Không để **1.250,00** ở một dòng nhưng **1,250.00** ở dòng khác nếu người đọc có thể hiểu khác giá trị.

### 3.3. Đồng tiền và số tiền bằng chữ

Đồng tiền thể hiện mặc định là **đồng Việt Nam**, ký hiệu quốc gia **“đ”**. Với giao dịch bằng ngoại tệ theo quy định pháp luật về ngoại hối, số tiền được thể hiện theo ngoại tệ, ghi tên/mã ngoại tệ theo tiêu chuẩn quốc tế và tỷ giá với đồng Việt Nam theo quy định. Trường hợp được nộp thuế bằng ngoại tệ thì tổng thanh toán thể hiện theo ngoại tệ, không tự quy đổi ra VND.

Tổng số tiền thanh toán phải thể hiện **bằng số và bằng chữ tiếng Việt**, trừ trường hợp thanh toán bằng ngoại tệ theo ngoại lệ quy định thì thể hiện bằng chữ tiếng nước ngoài tương ứng. ERP phải có một hàm chuyển số thành chữ được kiểm thử; không để người dùng nhập tự do khiến tổng số bằng chữ khác tổng số bằng số.

### 3.4. Số hóa đơn và thời điểm

Phụ lục Nghị định 254 quy định số hóa đơn dùng chữ số Ả-rập, tối đa 8 chữ số và theo thứ tự trong cùng ký hiệu mẫu số/ký hiệu hóa đơn; có quy tắc riêng cho hệ thống nhiều cơ sở sử dụng chung một ký hiệu theo phương thức truy xuất ngẫu nhiên. Do đó, cấu hình dải số cần theo đúng đăng ký và cách phát hành, không tự tạo một chuỗi số riêng cho từng chi nhánh nếu chưa được xác nhận.

Thời điểm lập hóa đơn và thời điểm ký số phải được lưu riêng. Nếu hai thời điểm khác nhau, thời điểm ký số và việc gửi cơ quan thuế cấp mã/chuyển dữ liệu phải đáp ứng thời hạn theo Nghị định 254 (thông thường chậm nhất ngày làm việc tiếp theo, trừ trường hợp dữ liệu tổng hợp/bảng thông tin chi tiết được quy định). Cần ghi múi giờ và đồng bộ thời gian máy chủ để đối soát được.

## 4. Thiết kế mẫu hóa đơn cho từng pháp nhân

### 4.1. Hồ sơ cấu hình pháp nhân

Trước khi dựng mẫu, tạo một hồ sơ cấu hình cho mỗi đơn vị phát hành:

| Trường cấu hình | Nội dung/kiểm soát |
|---|---|
| **Mã pháp nhân nội bộ** | Duy nhất trong ERP, liên kết đúng seller profile. |
| Tên pháp lý | Lấy từ hồ sơ đăng ký có hiệu lực; không dùng tên thương mại thay tên pháp lý. |
| Mã số thuế | Đối chiếu đăng ký thuế; khóa sửa và lưu lịch sử thay đổi. |
| Địa chỉ người bán | Địa chỉ đăng ký và thông tin địa điểm cần thể hiện theo loại doanh nghiệp/ngành nghề. |
| Đơn vị/chi nhánh phát hành | Gắn với pháp nhân và quy tắc địa điểm; không tự suy ra từ kho xuất hàng. |
| Loại hóa đơn | Hóa đơn giá trị gia tăng, hóa đơn bán hàng, hóa đơn máy tính tiền hoặc loại phù hợp khác. |
| Ký hiệu mẫu/ký hiệu hóa đơn | Theo đăng ký và hướng dẫn hiện hành; có hiệu lực từ ngày cụ thể. |
| Dải số | Theo quy tắc số hóa đơn; kiểm tra trùng và khả năng nhiều cơ sở cùng phát hành. |
| Phương thức mã | Có mã/không có mã theo đối tượng và đăng ký; không tùy ý chọn ở từng giao dịch. |
| Chữ ký số | Chứng thư, chủ thể ký, người quản trị, ngày hết hạn và quy trình thay thế. |
| Cấu hình thuế | Mã thuế, thuế suất theo thời điểm, loại hàng/dịch vụ và tài khoản kế toán. |
| Nhà cung cấp dịch vụ | Mã kết nối, môi trường thử/sản xuất, phương thức gửi và tra cứu trạng thái. |
| Ngôn ngữ/định dạng | Tiếng Việt, font Unicode, dấu phân cách số, tiền tệ và mẫu thể hiện. |

**Không chia sẻ nhầm dữ liệu pháp nhân:** khi người dùng chuyển công ty trong ERP, hệ thống phải lấy đúng seller profile, dải số, chữ ký số, chính sách thuế và quyền phát hành của pháp nhân đang tạo giao dịch. Mọi lần đổi hồ sơ pháp lý phải có người duyệt, ngày hiệu lực và bằng chứng; không sửa hồi tố hóa đơn đã phát hành.

### 4.2. Mẫu hóa đơn minh họa

Mẫu sau là **bản thể hiện giả lập** cho một hóa đơn giá trị gia tăng bán hàng trong nước. Tên doanh nghiệp, mã số thuế và địa chỉ đều là dữ liệu giả; ký hiệu thực tế phải lấy từ đăng ký của pháp nhân. Thuế suất **8% chỉ là giả định kiểm thử cho mặt hàng được giả định đủ điều kiện tại ngày lập**, không phải thuế suất áp dụng chung.

    HÓA ĐƠN GIÁ TRỊ GIA TĂNG
    Ký hiệu mẫu số: [theo đăng ký]
    Ký hiệu hóa đơn: [theo đăng ký]
    Số hóa đơn: 00000021

    Ngày lập: 15/12/2026                         Đơn vị tiền tệ: VND

    NGƯỜI BÁN
    Tên: Công ty TNHH Thiết bị Minh An
    Mã số thuế: 0310XXXXXX (MÃ GIẢ LẬP - KHÔNG DÙNG PHÁT HÀNH)
    Địa chỉ: Lô B2, KCN Mẫu, P. Tân Tạo, TP. Hồ Chí Minh

    NGƯỜI MUA
    Tên: Công ty Cổ phần Thương mại Hưng Phát
    Mã số thuế: 0310YYYYYY (MÃ GIẢ LẬP - KHÔNG DÙNG PHÁT HÀNH)
    Địa chỉ: 12 đường Số 8, P. Bình Trị Đông, TP. Hồ Chí Minh

    STT | Tên hàng hóa/dịch vụ      | ĐVT | SL | Đơn giá   | Thành tiền
    1   | Máy bơm công nghiệp MP-08 | cái | 2  | 1.250.000 | 2.500.000

    Cộng tiền hàng chưa có VAT:                         2.500.000 đ
    Thuế suất VAT (giả định):                                  8%
    Tiền thuế VAT:                                         200.000 đ
    Tổng cộng tiền thanh toán:                          2.700.000 đ

    Số tiền viết bằng chữ:
    Hai triệu bảy trăm nghìn đồng chẵn.

    Thời điểm lập hóa đơn: 15/12/2026 09:10
    Thời điểm ký số:       15/12/2026 09:15

    Chữ ký số người bán: [CHỮ KÝ SỐ GIẢ LẬP]
    Chữ ký số người mua: [không bắt buộc trong trường hợp thông thường,
                          trừ khi hai bên có thỏa thuận hoặc trường hợp luật yêu cầu]
    Mã cơ quan thuế: [chỉ điền khi đây là hóa đơn có mã]

Các phép tính:

\[
\text{Thành tiền} = 2 \times 1.250.000 = 2.500.000
\]

\[
\text{VAT giả định} = 2.500.000 \times 8\% = 200.000
\]

\[
\text{Tổng thanh toán} = 2.500.000 + 200.000 = 2.700.000
\]

Nếu có nhiều thuế suất, ERP phải tính và thể hiện tổng tiền thuế theo **từng loại thuế suất**, sau đó mới tổng hợp tổng VAT. Nếu mặt hàng không chịu thuế hoặc thuộc trường hợp đặc thù, dùng cách thể hiện theo phân loại pháp lý tương ứng; không để trống hoặc gán 0% theo thói quen.

### 4.3. Kiểm tra bản thể hiện và dữ liệu có cấu trúc

Với cùng mẫu, người kiểm thử cần xác nhận:

- Tên, địa chỉ, mã số thuế người bán đúng hồ sơ pháp nhân và đúng địa điểm cần thể hiện.
- Người mua đúng loại đối tượng; thông tin người mua được lấy từ hồ sơ đã xác minh, không tự động rút gọn làm mất khả năng xác định.
- Dòng hàng có tên tiếng Việt, đơn vị, số lượng, đơn giá và mã nếu pháp luật yêu cầu.
- Thành tiền, thuế suất, tiền thuế từng mức, tổng thuế và tổng thanh toán khớp giữa dòng dữ liệu và bản thể hiện.
- Tổng thanh toán bằng chữ khớp tổng thanh toán bằng số.
- Ngày lập, ngày ký số, ký hiệu, số hóa đơn và mã cơ quan thuế (nếu có) hiển thị đúng.
- XML/định dạng chuẩn và bản thể hiện không mâu thuẫn; chữ ký số xác minh được và gắn đúng pháp nhân.

## 5. Bài lab: kiểm thử mẫu hóa đơn và phản hồi từ nhà cung cấp mô phỏng

### 5.1. Vai trò và dữ liệu tình huống

Nhóm thực hành chia vai:

- **Pháp nhân bán mô phỏng/NCC-MA:** Công ty TNHH Thiết bị Minh An, phát hành hóa đơn cho khách hàng.
- **Pháp nhân mua mô phỏng/BUY-HP:** Công ty Cổ phần Thương mại Hưng Phát, nhận và kiểm tra hóa đơn.
- **Kế toán thuế:** kiểm tra loại hóa đơn, nội dung, thuế suất, thời điểm và điều kiện hợp lệ.
- **IT/ERP:** kiểm tra mapping, XML, ký số mô phỏng, truyền nhận và trạng thái.
- **Nhà cung cấp dịch vụ hóa đơn mô phỏng:** gửi phản hồi kỹ thuật giả lập; không kết nối cơ quan thuế thật.

Sử dụng số liệu ở mẫu mục 4.2. Lượt thử được đặt mã **RUN-VNINV-01**. Môi trường phải là sandbox; không dùng chứng thư thật để ký, không phát hành số hóa đơn thật, không gửi dữ liệu người mua thật ra ngoài.

### 5.2. Quy trình thực hiện

1. **Chốt seller profile:** người kiểm thử chọn pháp nhân bán, kiểm tra mã số thuế, địa chỉ, ký hiệu, dải số và chứng thư mô phỏng.
2. **Chọn buyer profile:** xác nhận đây là người mua doanh nghiệp có mã số thuế; không dùng nhánh người tiêu dùng.
3. **Tạo chứng từ bán:** lấy dữ liệu từ SO/Delivery/AR; đối chiếu tên hàng, đơn vị, số lượng, đơn giá và ngày nghiệp vụ.
4. **Áp dụng thuế:** kế toán thuế xác nhận mã thuế, thuế suất theo ngày giao dịch và loại hàng. Trong lab, 8% chỉ là giá trị giả định để kiểm tra phép tính.
5. **Sinh dữ liệu và bản thể hiện:** tạo XML mẫu và PDF/bản hiển thị; so từng trường giữa hai bản.
6. **Chạy kiểm tra nội bộ:** thiếu trường, sai kiểu, sai mã, trùng số, sai tổng tiền, chữ không đúng quy tắc hoặc sai chủ thể ký phải được phát hiện trước khi ký/gửi.
7. **Ký số mô phỏng và truyền thử:** dùng khóa thử; nhận trạng thái kỹ thuật từ nhà cung cấp dịch vụ mô phỏng. Với hóa đơn có mã, mô phỏng thêm phản hồi cấp mã; với hóa đơn không có mã, kiểm tra quy trình chuyển dữ liệu phù hợp.
8. **Gửi cho người mua mô phỏng:** BUY-HP kiểm tra nội dung, đối chiếu đơn mua/nhập hàng và phản hồi có mã lỗi hoặc yêu cầu làm rõ.
9. **Xử lý phản hồi:** nhà cung cấp xác minh dữ liệu của mình; người mua xác minh dữ liệu của mình; không bên nào tự sửa nội dung đã ký của bên kia.
10. **Lưu kết quả:** lưu XML, bản thể hiện, log, trạng thái, phản hồi và biên bản theo mã RUN; mọi dữ liệu đều giả lập.

### 5.3. Phản hồi giả lập từ nhà cung cấp

**Thông điệp 1 – NCC-MA gửi bản nháp hóa đơn 00000021**

> “Bên mua vui lòng kiểm tra tên và địa chỉ trên hóa đơn. Hệ thống của chúng tôi đang lấy địa chỉ cũ trong hồ sơ khách hàng. Dòng hàng hiện chỉ hiển thị mã MP-08. Ngoài ra, tổng tiền bằng chữ trong bản PDF không khớp số tiền trên XML. Bộ phận kế toán của chúng tôi cũng đang yêu cầu chữ ký người mua trên mọi hóa đơn.”

**Phản hồi xử lý của BUY-HP/ERP:**

| Ý kiến nhà cung cấp | Kiểm tra và quyết định | Người chịu trách nhiệm |
|---|---|---|
| Địa chỉ người mua là địa chỉ cũ | Đối chiếu hồ sơ đăng ký có hiệu lực và master data của BUY-HP. Chỉ cập nhật sau khi buyer xác nhận bằng chứng; không đổi địa chỉ theo email không kiểm chứng. | Data owner khách hàng / kế toán |
| Dòng hàng chỉ có MP-08 | Bổ sung tên tiếng Việt “Máy bơm công nghiệp MP-08”; mã hàng có thể đi kèm. | Chủ dữ liệu hàng hóa / key user |
| Số tiền bằng chữ không khớp XML | Chặn phát hành bản thử; sửa hàm chuyển số thành chữ, sinh lại và đối chiếu tổng. | IT/ERP và kế toán |
| Yêu cầu chữ ký người mua trên mọi hóa đơn | Đối chiếu Điều 10 và thỏa thuận hai bên. Chữ ký số người mua nhìn chung không bắt buộc trên mọi hóa đơn điện tử; nếu hợp đồng có thỏa thuận, cấu hình theo thỏa thuận phù hợp. | Kế toán/pháp chế |

**Thông điệp 2 – NCC-MA phản hồi sau khi sửa bản nháp**

> “Chúng tôi đã cập nhật tên hàng và địa chỉ người mua theo thông tin đã được hai bên xác minh. Đề nghị xác nhận thuế suất 8% trên dòng MP-08. Nếu BUY-HP đồng ý, chúng tôi sẽ ký số bản hóa đơn thử. Mã cơ quan thuế hiện chưa xuất hiện trên PDF.”

**Phản hồi xử lý của BUY-HP/ERP:**

1. Kế toán thuế xác minh phân loại hàng hóa, điều kiện áp dụng và ngày lập hóa đơn; không lấy thuế suất từ PO hoặc từ đề nghị của nhà cung cấp làm bằng chứng duy nhất.
2. Nếu đây là hóa đơn có mã, mã cơ quan thuế chỉ được coi là có sau khi nhận phản hồi hợp lệ từ quy trình cấp mã. Nếu là hóa đơn không có mã, không bắt buộc hiển thị trường mã này.
3. Sau khi các trường đúng, yêu cầu nhà cung cấp ký/gửi lại trong sandbox; người mua không tự chỉnh XML hoặc bản PDF của nhà cung cấp.

**Thông điệp 3 – NCC-MA gửi lại cùng hóa đơn**

> “Đường truyền của chúng tôi bị timeout nên đã gửi lại hóa đơn số 00000021. Xin xác nhận bên mua đã nhận được chưa.”

**Phản hồi xử lý của BUY-HP/ERP:** tra cứu theo người bán, ký hiệu mẫu, ký hiệu hóa đơn, số hóa đơn và dữ liệu định danh; nếu đây là cùng một hóa đơn đã nhận, đánh dấu **gửi lại trùng**, không tạo thêm khoản phải trả. Nếu hai bản cùng số nhưng nội dung khác nhau, đưa vào hàng chờ điều tra; không tự chọn bản mới hơn theo thời gian nhận.

### 5.4. Mô phỏng trạng thái truyền nhận

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **DRAFT** | Bản nháp chưa được xác nhận | Cho phép sửa theo quyền, chưa có giá trị phát hành. |
| **LOCAL_VALIDATION_FAILED** | Kiểm tra nội bộ thất bại | Hiển thị trường/lý do lỗi; không ký/gửi. |
| **READY_TO_SIGN** | Dữ liệu đạt kiểm tra nội bộ | Chờ người có thẩm quyền ký số. |
| **SIGNED** | Đã ký số mô phỏng | Khóa nội dung đã ký; muốn sửa phải theo quy trình xử lý phù hợp. |
| **SENT_TO_PROVIDER** | Đã gửi nhà cung cấp dịch vụ | Chờ phản hồi; không tạo bản mới chỉ vì chưa nhận phản hồi. |
| **TECHNICALLY_ACCEPTED** | Nhà cung cấp dịch vụ xác nhận đã tiếp nhận về kỹ thuật | Chưa đồng nghĩa cơ quan thuế đã cấp mã hoặc hóa đơn đã được người mua chấp nhận. |
| **TAX_AUTHORITY_ACCEPTED** | Nhận phản hồi hợp lệ theo loại hóa đơn có mã | Lưu mã/biên nhận và bản phát hành. |
| **TAX_AUTHORITY_REJECTED** | Cơ quan thuế từ chối cấp mã | Lưu lý do, phân loại lỗi, xử lý và gửi lại theo quy trình. |
| **DELIVERED_TO_BUYER** | Đã giao dữ liệu hóa đơn cho người mua | Lưu kênh gửi và thời điểm. |
| **BUYER_REVIEWED** | Người mua đã kiểm tra | Ghi nhận phản hồi nghiệp vụ; không thay thế trạng thái pháp lý của hóa đơn. |

**Không đồng nhất HTTP 200/ACK kỹ thuật với cấp mã hoặc chấp nhận nghiệp vụ.** Mỗi trạng thái cần có mã tham chiếu, thời điểm, bên phản hồi và bằng chứng. Khi timeout, phải truy vấn theo mã giao dịch gốc trước khi gửi lại để tránh lập hoặc ghi nhận trùng.

## 6. Ma trận kiểm thử mẫu hóa đơn tiếng Việt

Mỗi ca chạy trên một RUN riêng hoặc một bản dữ liệu có thể khôi phục. Cột kết quả là kỳ vọng; nhóm phải điền kết quả quan sát và ID bằng chứng sau khi chạy.

| Test ID | Đầu vào/lỗi mô phỏng | Kết quả mong đợi | Owner xác nhận |
|---|---|---|---|
| **INV-VN-01** | Hóa đơn VAT thông thường đủ trường, số tiền và thuế đúng | Đạt kiểm tra nội bộ; bản thể hiện và XML khớp | Kế toán thuế, IT |
| **INV-VN-02** | Thiếu tên hoặc mã số thuế người bán | Chặn; yêu cầu seller profile hợp lệ | Data owner pháp nhân |
| **INV-VN-03** | Người mua là doanh nghiệp nhưng thiếu mã số thuế hoặc thông tin đăng ký | Chặn hoặc yêu cầu bổ sung theo trường hợp áp dụng | Data owner khách hàng |
| **INV-VN-04** | Người mua là cá nhân không cung cấp thông tin | Thể hiện “Bán cho người tiêu dùng” nếu thuộc trường hợp áp dụng; kiểm tra ngoại lệ riêng | Kế toán |
| **INV-VN-05** | Thiếu chữ ký số người mua trong giao dịch thông thường | Không tự động chặn nếu không có thỏa thuận/ngoại lệ yêu cầu | Kế toán/pháp chế |
| **INV-VN-06** | Hóa đơn có mã nhưng không có mã cơ quan thuế | Chưa được coi là hoàn tất; chờ/kiểm tra phản hồi cấp mã | IT/tích hợp |
| **INV-VN-07** | Hóa đơn không có mã nhưng bị ép phải có mã cơ quan thuế | Kiểm tra lại loại hóa đơn; không áp sai điều kiện | Kế toán thuế |
| **INV-VN-08** | Hàng hóa chỉ có mã SKU, không có tên tiếng Việt phù hợp | Chặn hoặc yêu cầu bổ sung tên hàng theo quy tắc | Data owner hàng hóa |
| **INV-VN-09** | Hàng hóa thiếu đơn vị tính/số lượng/đơn giá | Chặn; với dịch vụ áp dụng quy tắc đơn vị tính riêng | Key user, kế toán |
| **INV-VN-10** | Có nhiều mức thuế nhưng tổng VAT chỉ cộng một mức | Fail; phải thể hiện VAT theo từng thuế suất và tổng hợp đúng | Kế toán thuế |
| **INV-VN-11** | Tổng bằng chữ khác tổng bằng số | Fail; sinh lại từ cùng giá trị nguồn | IT/ERP, kế toán |
| **INV-VN-12** | Chỉ có tên tiếng Anh hoặc chữ nước ngoài đặt sai vị trí/cỡ chữ | Fail; sửa tiếng Việt và cách trình bày | Kế toán, nhà cung cấp |
| **INV-VN-13** | Trùng số hóa đơn cùng seller và ký hiệu | Chặn hoặc đưa vào hàng chờ điều tra; không tạo AP trùng | IT/kế toán phải trả |
| **INV-VN-14** | Thời điểm lập khác thời điểm ký số | Lưu cả hai và kiểm tra hạn gửi dữ liệu theo quy định | IT/kế toán thuế |
| **INV-VN-15** | Giao dịch ngoại tệ nhưng thiếu tên/mã ngoại tệ hoặc tỷ giá | Fail; kiểm tra điều kiện ngoại hối và quy tắc thể hiện | Kế toán/treasury |
| **INV-VN-16** | Hóa đơn máy tính tiền dùng checklist hóa đơn VAT thông thường | Đánh giá theo bộ nội dung riêng của hóa đơn từ máy tính tiền | Kế toán/IT |
| **INV-VN-17** | Phí/chiết khấu/khuyến mại phát sinh nhưng không thể hiện | Fail nếu nội dung thuộc trường hợp phải thể hiện | Kế toán bán hàng |
| **INV-VN-18** | Chữ ký số không thuộc pháp nhân phát hành hoặc chứng thư hết hạn | Chặn ký/gửi; chuyển quản trị chứng thư | IT/bảo mật |

Kết quả nên ghi **Pass / Fail / Blocked / Not tested**. Không dùng “Pass” khi chưa có file, log hoặc báo cáo kiểm tra. Một ca có ngoại lệ pháp lý phải ghi rõ căn cứ và người xác nhận, không được đánh dấu “không áp dụng” theo suy đoán.

## 7. Xử lý lỗi và phản hồi nhà cung cấp

### 7.1. Phân biệt lỗi của ai

| Dấu hiệu | Phân loại cần điều tra | Chủ thể xử lý đầu tiên |
|---|---|---|
| Tên/mã số thuế/địa chỉ pháp nhân sai trong ERP | Data/master data hoặc cấu hình pháp nhân | Data owner, kế toán pháp nhân |
| Dòng hàng sai tên, đơn vị hoặc mã thuế | Master data hoặc quy tắc nghiệp vụ | Data owner hàng hóa, kế toán thuế |
| Tổng tiền sai dù dữ liệu dòng đúng | Cấu hình tính toán/làm tròn hoặc defect phần mềm | IT/đối tác, kế toán |
| XML đúng nhưng PDF hiển thị thiếu/tràn/chữ lỗi | Template/rendering | Đối tác dịch vụ hóa đơn và IT |
| Gửi trùng sau timeout | Tích hợp/idempotency | IT và nhà cung cấp dịch vụ |
| Cơ quan thuế từ chối cấp mã | Nội dung, định dạng, đăng ký hoặc kết nối | Kế toán thuế, IT, nhà cung cấp |
| Nhà cung cấp đề nghị thay đổi thông tin người mua | Dữ liệu người mua cần xác minh | Buyer data owner; người bán phát hành điều chỉnh nếu hóa đơn đã ký |
| Hóa đơn đã ký có sai sót | Quy trình điều chỉnh/thay thế theo pháp luật | Người bán phát hành và kế toán hai bên |

Người mua **không được tự sửa** file XML/PDF đã được người bán ký số. Nếu hóa đơn đã phát hành sai, hai bên làm theo quy trình thông báo, điều chỉnh hoặc thay thế hiện hành; giữ nguyên bản gốc, bằng chứng trao đổi, hóa đơn xử lý tiếp theo và liên kết chứng từ trong ERP. Không xóa hóa đơn gốc hoặc ghi đè tệp để làm cho dữ liệu trông đúng.

### 7.2. Mẫu phản hồi có cấu trúc

Khi nhận phản hồi, ghi:

| Trường | Ví dụ |
|---|---|
| Mã phản hồi | **SUP-RESP-001** |
| Nhà cung cấp/người gửi | **NCC-MA** – vai trò kế toán nhà cung cấp mô phỏng |
| Mã hóa đơn | Seller tax ID giả lập + ký hiệu + số **00000021** |
| Loại phản hồi | Nội dung / dữ liệu / định dạng / thuế / chữ ký / truyền nhận |
| Mô tả | “Địa chỉ người mua trong XML khác hồ sơ đã xác minh.” |
| Bằng chứng | Tệp XML, bản thể hiện, thời điểm, mã log, bản đăng ký được đối chiếu |
| Chủ sở hữu xử lý | Buyer data owner / seller accountant / IT / provider |
| Quyết định | Chấp nhận, yêu cầu xác minh, yêu cầu người bán điều chỉnh, hoặc từ chối bản trùng |
| Hạn và kết quả | Thời điểm phản hồi, người xác nhận, test case chạy lại |

### 7.3. Khi nào cần chuyển cấp?

- Mã số thuế hoặc pháp nhân phát hành không khớp hồ sơ pháp lý.
- Hóa đơn đã ký/gửi có sai thông tin trọng yếu hoặc sai kỳ.
- Thuế suất, tiền thuế hoặc tổng thanh toán có khác biệt chưa được kế toán thuế xác nhận.
- Có nguy cơ ghi nhận hai lần một hóa đơn hoặc thanh toán sai nhà cung cấp.
- Chứng thư số hết hạn, bị thu hồi hoặc không xác định được người có quyền ký.
- Nhà cung cấp và người mua không thống nhất cách xử lý hóa đơn đã phát hành.

PM cần ghi issue, mức ảnh hưởng, chủ sở hữu, quyết định, hạn và tác động đến UAT/cutover. Không cho một phản hồi email đơn lẻ thay thế quyết định của data owner, kế toán thuế hoặc cấp phê duyệt.

## 8. Bản địa hóa cho nhiều pháp nhân và triển khai theo đợt

### 8.1. Bộ cấu hình dùng chung và phần riêng

| Dùng chung ở cấp tập đoàn | Cần cấu hình theo pháp nhân/địa điểm |
|---|---|
| Danh mục hàng hóa, khách hàng/nhà cung cấp chuẩn hóa, quy tắc đặt tên và quy trình kiểm soát dữ liệu | Tên pháp lý, mã số thuế, địa chỉ, thông tin địa điểm kinh doanh phải thể hiện |
| Bộ quy tắc kiểm tra định dạng tiếng Việt, số, tiền và tổng tiền bằng chữ | Loại hóa đơn, ký hiệu mẫu, ký hiệu hóa đơn, dải số và phương thức mã |
| Cơ chế quản lý phiên bản mẫu và kiểm thử | Chữ ký số, quyền ký, người chịu trách nhiệm và ngày hiệu lực |
| Khung kiểm thử, quy trình xử lý lỗi, mã phản hồi | Cấu hình thuế theo hàng hóa/dịch vụ và thời điểm giao dịch |
| Giao diện tích hợp chuẩn và giám sát | Nhà cung cấp dịch vụ, endpoint, tài khoản, cấu hình chứng từ và phản hồi riêng |

Nếu tập đoàn có ba pháp nhân, không nên sao chép một mẫu rồi chỉ thay logo. Cần có ba seller profile và kiểm thử riêng **đúng người bán, đúng chữ ký, đúng ký hiệu, đúng dải số và đúng chính sách thuế**. Những phần được dùng chung phải có phiên bản và owner, để thay đổi mẫu chung không làm hỏng mẫu riêng.

### 8.2. Rollout theo đợt

1. **Pilot một pháp nhân:** dùng giao dịch thật trong môi trường thử hoặc dữ liệu đã ẩn danh; hoàn thiện template, XML, chữ ký, trạng thái truyền nhận và đối soát.
2. **Xác nhận local fit:** kế toán pháp nhân, IT, data owner và người phê duyệt xác nhận dữ liệu đăng ký, loại hóa đơn, thuế và quy trình sửa sai.
3. **Đóng gói cấu hình:** lưu phiên bản mẫu, mapping, test case, thông số kết nối, chứng thư mô phỏng và hướng dẫn vận hành.
4. **Mở rộng pháp nhân tiếp theo:** kế thừa bộ kiểm thử chung nhưng thay dữ liệu pháp nhân, ký hiệu, chữ ký và điều kiện địa phương; không dùng kết quả pilot để bỏ kiểm tra.
5. **Cutover:** đối soát số hóa đơn đã phát hành, số còn mở, trạng thái gửi cơ quan thuế, hóa đơn bị từ chối và giao dịch đang chờ xử lý trước khi chuyển sang môi trường sản xuất.
6. **Hypercare:** theo dõi hóa đơn bị từ chối, gửi trùng, sai thông tin pháp nhân, chậm mã, lệch công nợ và yêu cầu điều chỉnh; chuyển giao cho kế toán/IT vận hành khi đạt tiêu chí.

### 8.3. Phân quyền và tách nhiệm vụ

| Vai trò | Quyền phù hợp |
|---|---|
| Người lập hóa đơn | Tạo bản nháp, kiểm tra dữ liệu, không tự cấp quyền ký vượt thẩm quyền. |
| Kế toán kiểm tra | Rà nội dung, thuế, đối chiếu chứng từ và trả lại khi sai. |
| Người ký số được ủy quyền | Ký theo pháp nhân và phạm vi được giao; không chia sẻ khóa riêng. |
| IT/quản trị tích hợp | Quản lý kết nối, log, retry và môi trường; không tự sửa nội dung nghiệp vụ đã ký. |
| Data owner pháp nhân | Xác nhận seller/buyer master data và thay đổi hồ sơ. |
| Kế toán trưởng/đầu mối thuế | Phê duyệt chính sách thuế, loại hóa đơn và xử lý sai sót theo thẩm quyền. |

Tài khoản quản trị hệ thống không mặc nhiên có quyền ký hóa đơn. Nhật ký phải cho biết ai tạo, ai kiểm tra, ai ký, ai gửi, ai nhận phản hồi và ai xử lý lỗi.

## 9. Checklist nghiệm thu mẫu hóa đơn

| Cổng kiểm tra | Điều kiện đạt | Bằng chứng |
|---|---|---|
| Pháp nhân phát hành | Seller profile đúng hồ sơ đăng ký, địa điểm và hiệu lực | Bản xác nhận data owner, hồ sơ pháp lý tham chiếu |
| Loại hóa đơn | Chọn đúng loại thông thường, POS hoặc loại đặc thù | Quyết định của kế toán thuế |
| Trường bắt buộc | Các trường Điều 10/Phụ lục có mặt theo trường hợp | Checklist và kết quả validate |
| Tiếng Việt | Tên hàng, nội dung, chữ và số theo quy tắc; ngoại ngữ trình bày đúng | PDF/bản thể hiện đã duyệt |
| Số và tiền | Định dạng nhất quán; tổng số bằng chữ khớp số | Kết quả tính toán và test case |
| Thuế | Mã thuế, thuế suất theo ngày và tổng theo từng mức đúng | Kế toán thuế ký xác nhận |
| Chữ ký | Chứng thư đúng chủ thể, còn hiệu lực; quyền ký đúng | Kết quả xác minh chữ ký mô phỏng |
| Thời điểm và mã | Issue time, signing time, tax code theo loại hóa đơn | Log thời gian và phản hồi dịch vụ/cơ quan thuế mô phỏng |
| Gửi nhận và chống trùng | Timeout/retry không tạo hóa đơn hoặc công nợ kép | Log giao dịch, test idempotency |
| Nghiệp vụ kế toán | AR/AP, thuế, doanh thu, chứng từ gốc đối chiếu đúng | Báo cáo đối soát |
| Vận hành | Có hướng dẫn sửa lỗi, điều chỉnh/thay thế, lưu trữ và escalation | Runbook, RACI, biên bản bàn giao |

Chỉ kết luận **Pass** khi các tiêu chí bắt buộc trong phạm vi đã được kiểm thử. Nếu trường không áp dụng, phải ghi rõ căn cứ và loại hóa đơn/ngoại lệ; không để trống mà không giải thích.

## 10. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng một mẫu cho mọi pháp nhân | Sai tên, mã số thuế, địa chỉ, ký hiệu hoặc chữ ký | Quản lý seller profile và mẫu theo pháp nhân/địa điểm |
| Chỉ kiểm PDF mà không kiểm XML | Bản đọc được nhưng dữ liệu gửi cơ quan thuế sai | Đối chiếu song song dữ liệu cấu trúc và bản thể hiện |
| Đánh dấu mọi trường là bắt buộc cho mọi loại hóa đơn | Chặn sai trường hợp hợp lệ hoặc tạo dữ liệu giả | Dùng quy tắc bắt buộc/có điều kiện theo loại hóa đơn |
| Cho rằng chữ ký số người mua luôn bắt buộc | Tạo ma sát và từ chối sai | Kiểm tra trường hợp luật và thỏa thuận |
| Dùng tên SKU thay cho tên hàng hóa | Nội dung hóa đơn không đủ rõ | Duy trì tên tiếng Việt có owner và mã tham chiếu |
| Cố định một thuế suất trong mẫu | Sai khi hàng hóa, thời điểm hoặc pháp nhân khác | Quản lý tax mapping theo loại giao dịch và ngày hiệu lực |
| Coi ACK của nhà cung cấp là đã cấp mã | Đánh dấu hóa đơn hoàn tất quá sớm | Tách trạng thái kỹ thuật, cấp mã, giao người mua và phản hồi nghiệp vụ |
| Người mua tự sửa XML/PDF đã ký | Mất tính toàn vẹn và dấu vết pháp lý | Yêu cầu người bán xử lý theo quy trình điều chỉnh/thay thế |
| Gửi lại sau timeout mà không truy vấn giao dịch gốc | Tạo hóa đơn hoặc công nợ trùng | Dùng mã giao dịch duy nhất và kiểm tra idempotency |

## 11. Bài tập tự kiểm tra

### Bài 1 — Phân biệt trường bắt buộc và trường có điều kiện

Một hóa đơn VAT thông thường có mã cơ quan thuế, người mua là doanh nghiệp có mã số thuế. Bản nháp có tên/ký hiệu/số hóa đơn, thông tin người bán, thông tin người mua, dòng hàng, thuế và tổng tiền, nhưng thiếu mã cơ quan thuế; không có chữ ký số người mua.

**Yêu cầu:** Những điểm nào cần xử lý trước khi coi hóa đơn hoàn tất? Có thể từ chối chỉ vì thiếu chữ ký số người mua không?

**Tự đối chiếu:** Với loại có mã, cần có mã cơ quan thuế hợp lệ theo quy trình cấp mã. Việc thiếu chữ ký số người mua không phải lý do từ chối chung nếu hai bên không thỏa thuận và không thuộc ngoại lệ phải có. Cần phân biệt trạng thái đã ký, đã gửi, được cấp mã và đã giao cho người mua.

### Bài 2 — Kiểm tra ngôn ngữ và số tiền

Một dòng hàng được in là “INDUSTRIAL PUMP MP-08”, đơn giá “1,250,000.00”, thành tiền “2,500,000.00”; tổng thanh toán bằng chữ là “Hai triệu bảy trăm năm mươi nghìn đồng chẵn”, trong khi tổng bằng số là **2.700.000 đ**.

**Yêu cầu:** Xác định ít nhất ba điểm cần sửa hoặc xác minh.

**Tự đối chiếu:** Tên hàng cần thể hiện bằng tiếng Việt; tiếng Anh nếu cần đặt trong ngoặc hoặc dòng dưới với cỡ chữ nhỏ hơn. Định dạng dấu phân cách phải thống nhất giữa các trường và theo lựa chọn đã cấu hình. Số tiền bằng chữ phải khớp **2.700.000 đ**: “Hai triệu bảy trăm nghìn đồng chẵn.” Cần kiểm tra XML và bản thể hiện cùng nguồn số liệu.

### Bài 3 — Phản hồi nhà cung cấp về địa chỉ người mua

NCC-MA yêu cầu đổi địa chỉ người mua vì hệ thống của họ đang dùng địa chỉ cũ. Buyer master trong ERP cũng có hai địa chỉ, một địa chỉ từ hồ sơ đăng ký cũ và một địa chỉ do nhân viên bán hàng vừa nhập.

**Yêu cầu:** Có thể chấp nhận ngay địa chỉ mới theo yêu cầu của nhà cung cấp không? Ai cần xác nhận và lưu bằng chứng gì?

**Tự đối chiếu:** Không. Data owner pháp nhân/người mua cần xác minh hồ sơ đăng ký và thời điểm hiệu lực, kế toán xác nhận cách thể hiện, IT cập nhật master có kiểm soát và lịch sử thay đổi. Nếu hóa đơn chưa ký, người bán cập nhật bản nháp. Nếu đã ký/phát hành, người bán xử lý theo quy trình pháp lý; buyer không tự sửa file.

### Bài 4 — Hóa đơn gửi lại sau timeout

Nhà cung cấp gửi hóa đơn số **00000021**; ERP đã nhận XML nhưng chưa nhận phản hồi cuối. Sau đó nhà cung cấp gửi lại cùng số hóa đơn và cùng nội dung. Người dùng đề nghị tạo chứng từ phải trả mới để “không bỏ sót”.

**Yêu cầu:** Hệ thống nên làm gì? Cần dùng những khóa nào để kiểm tra trùng?

**Tự đối chiếu:** Không tạo AP mới chỉ vì nhận lại bản tin. Truy vấn giao dịch gốc và đối chiếu người bán/mã số thuế, ký hiệu mẫu, ký hiệu hóa đơn, số hóa đơn, ngày và nội dung định danh. Nếu cùng một hóa đơn, ghi nhận lần gửi lại trong log nhưng giữ một chứng từ nghiệp vụ. Nếu cùng số nhưng nội dung khác, đưa vào điều tra và yêu cầu người bán xác minh.

### Bài 5 — Mở rộng cho pháp nhân thứ hai

Tập đoàn đã kiểm thử mẫu hóa đơn cho pháp nhân A. Pháp nhân B có mã số thuế, địa chỉ, chữ ký số và đăng ký hóa đơn riêng nhưng muốn dùng cùng template để triển khai nhanh.

**Yêu cầu:** Những gì có thể tái sử dụng và những gì phải kiểm thử lại?

**Tự đối chiếu:** Có thể tái sử dụng cấu trúc mẫu, quy tắc tiếng Việt, cơ chế validate, test case và quy trình phản hồi. Phải kiểm tra lại seller profile, địa điểm, loại/ký hiệu/dải số, chữ ký số, mã cơ quan thuế, thuế, quyền và kết nối của B. Chạy lại ít nhất ca hóa đơn hợp lệ, sai trường bắt buộc, ký số, gửi nhận và đối soát kế toán trong môi trường của B trước khi cutover.

## Ghi nhớ

Mẫu hóa đơn tiếng Việt phải được thiết kế từ **đúng loại hóa đơn, đúng pháp nhân và đúng giao dịch**. Với hóa đơn điện tử thông thường, kiểm soát tên/ký hiệu/số, người bán, người mua, hàng hóa/dịch vụ, đơn vị/số lượng/đơn giá, thuế và tổng tiền, chữ ký, thời điểm lập/ký, mã cơ quan thuế khi có mã và các khoản bổ sung khi phát sinh. Quy tắc tiếng Việt, số, tiền tệ và ngoại lệ phải được cấu hình theo Nghị định 254/2026/NĐ-CP và hướng dẫn có hiệu lực. Phản hồi từ nhà cung cấp cần được xác minh bằng hồ sơ và log; người mua không tự sửa hóa đơn đã ký. Trong rollout đa pháp nhân, **mỗi đơn vị phải phát hành bằng đúng dữ liệu đăng ký, ký hiệu, chữ ký và quyền của mình**, sau khi mẫu đã qua kiểm thử và được kế toán/IT xác nhận.
