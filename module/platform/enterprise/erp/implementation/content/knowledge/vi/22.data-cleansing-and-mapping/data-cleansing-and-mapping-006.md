# Quy tắc gộp, tách hoặc chuyển đổi khi cấu trúc nguồn khác đích

## 1. Vì sao phải xử lý khác biệt cấu trúc nguồn và đích?

Khi triển khai ERP, dữ liệu thường đến từ nhiều hệ thống có cách tổ chức khác nhau. Hệ thống cũ có thể lưu tên và địa chỉ khách hàng trong một chuỗi; ERP mới tách thành tên, mã quốc gia, tỉnh, quận và mã bưu chính. Một hệ thống quản lý tồn kho theo mã hàng và số lượng tổng; hệ thống đích yêu cầu theo kho, vị trí, lô, serial và trạng thái chất lượng. Một hệ thống kế toán dùng một mã tài khoản cho nhiều mục đích; ERP mới yêu cầu tách tài khoản, cost center hoặc profit center.

Nếu chỉ đổi tên cột và chép dữ liệu, kết quả có thể nạp được nhưng sai ngữ nghĩa. Nếu tự động gộp hoặc tách mà không có quy tắc nghiệp vụ, doanh nghiệp có thể mất thông tin, tạo mã không nhất quán, làm sai số dư hoặc phá vỡ quan hệ chứng từ. Ngược lại, cố giữ nguyên cấu trúc nguồn trong ERP mới có thể làm mô hình đích phức tạp, khó báo cáo và không tận dụng được kiểm soát chuẩn.

Trong dịch vụ **ERP_IMPLEMENTATION**, việc gộp, tách và chuyển đổi cấu trúc là một phần cốt lõi của làm sạch và mapping dữ liệu. Công việc này phải liên kết khảo sát nguồn, mô hình dữ liệu đích, quy trình To-Be, cấu hình, tích hợp, phân quyền, di chuyển và đối soát, kiểm thử liên phòng ban, cutover và hỗ trợ vận hành. Mục tiêu là **chuyển đúng ý nghĩa nghiệp vụ từ mô hình nguồn sang mô hình đích**, đồng thời bảo toàn khả năng truy vết và giải thích dữ liệu sau chuyển đổi.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện khác biệt về cấu trúc, mức chi tiết, quan hệ và ngữ nghĩa giữa nguồn và đích.
2. Chọn đúng kiểu mapping: một-một, nhiều-một, một-nhiều hoặc nhiều-nhiều.
3. Thiết kế quy tắc gộp, tách, chuẩn hóa, phân rã và tổng hợp có căn cứ.
4. Xử lý khác biệt về kiểu dữ liệu, đơn vị, tiền tệ, thời gian, trạng thái và mã danh mục.
5. Xác định cách bảo toàn khóa nguồn, lịch sử, quan hệ và dữ liệu không thể ánh xạ.
6. Xây dựng mapping specification, kiểm tra chất lượng và đối soát nguồn–đích.
7. Kiểm thử các trường hợp bình thường, ngoại lệ và dữ liệu biên trước khi migration.

## 2. Phân biệt khác biệt cấu trúc và khác biệt ngữ nghĩa

Hai trường có tên giống nhau chưa chắc mang cùng ý nghĩa; hai trường có tên khác nhau cũng có thể biểu diễn cùng một khái niệm. Trước khi viết quy tắc chuyển đổi, cần xác định bản chất khác biệt.

| Loại khác biệt | Mô tả | Ví dụ |
| --- | --- | --- |
| **Tên trường** | Cùng ý nghĩa nhưng tên khác | LEGACY_VENDOR_NAME và ERP_SUPPLIER_NAME |
| **Kiểu dữ liệu** | Cùng ý nghĩa nhưng kiểu lưu khác | Ngày lưu dạng chuỗi và ngày kiểu date |
| **Cấu trúc** | Một trường nguồn thành nhiều trường đích hoặc ngược lại | Full name thành first/middle/last name |
| **Mức chi tiết (grain)** | Một bản ghi nguồn biểu diễn nhiều đối tượng hoặc nhiều bản ghi nguồn biểu diễn một đối tượng | Một dòng tồn tổng theo SKU thành nhiều dòng theo kho/lô |
| **Quan hệ** | Quan hệ cha-con hoặc nhiều-nhiều khác nhau | Một khách hàng có nhiều địa chỉ giao hàng |
| **Mã danh mục** | Mã hoặc enum khác nhau | ACTIVE/INACTIVE thành Active/On Hold/Blocked |
| **Ngữ nghĩa nghiệp vụ** | Cùng tên nhưng quy tắc tính hoặc phạm vi khác | Quantity received và quantity accepted |
| **Thời gian hiệu lực** | Một hệ thống lưu hiện tại, hệ thống kia lưu lịch sử theo kỳ | Địa chỉ hiện hành và lịch sử địa chỉ |
| **Phạm vi tổ chức** | Nguồn không phân pháp nhân, đích yêu cầu theo công ty | Một mã nhà cung cấp nguồn dùng cho nhiều company code |
| **Độ chính xác** | Khác precision, scale hoặc đơn vị đo | Số tiền 2 chữ số thập phân và số lượng 3 chữ số |

### 2.1. Câu hỏi phải trả lời trước khi mapping

- Hai trường có biểu diễn cùng đối tượng và cùng thời điểm không?
- Một dòng nguồn tương ứng một dòng đích hay nhiều dòng?
- Có bản ghi nguồn nào cần gộp với bản ghi khác để tạo một đối tượng đích?
- Có trường nguồn nào đang chứa nhiều thông tin cần tách riêng?
- Cấu trúc đích có thêm chiều pháp nhân, kho, tiền tệ, trạng thái hoặc thời gian hiệu lực không?
- Có dữ liệu nào bị mất nếu chỉ chuyển đổi theo định dạng?
- Ai có thẩm quyền xác nhận quy tắc nghiệp vụ và ngoại lệ?

Không bắt đầu từ câu hỏi “đưa cột A vào cột B thế nào”. Hãy bắt đầu từ “đối tượng đích phải biểu diễn sự thật nghiệp vụ nào, ở mức chi tiết nào”.

## 3. Các kiểu quan hệ mapping cấu trúc

### 3.1. Một-một (1:1)

Một trường hoặc bản ghi nguồn ánh xạ trực tiếp tới một trường hoặc bản ghi đích.

Ví dụ: mã tiền tệ ISO trong hệ thống nguồn và đích đều dùng cùng chuẩn; chỉ cần kiểm tra mã có nằm trong danh mục đích.

Ngay cả mapping 1:1 vẫn cần xác minh datatype, độ dài, nullability, precision, định dạng và miền giá trị. Không mặc định cùng tên trường đồng nghĩa cùng quy tắc.

### 3.2. Nhiều-một (Many-to-one)

Nhiều trường hoặc bản ghi nguồn được kết hợp thành một trường hoặc một đối tượng đích.

Ví dụ:

- Họ, tên đệm và tên nguồn được ghép thành một display name.
- Nhiều mã kho cũ được hợp nhất thành một kho đích sau khi doanh nghiệp xác nhận chúng thực sự cùng địa điểm và cùng phạm vi quản lý.
- Nhiều mã tài khoản cũ được gộp vào một tài khoản mới theo chart of accounts đã duyệt.

Gộp dữ liệu phải có quy tắc xử lý xung đột, giữ khóa nguồn và bảo toàn các thuộc tính không thể gộp. Không được gộp chỉ vì hai mã có tên gần giống.

### 3.3. Một-nhiều (One-to-many)

Một trường hoặc bản ghi nguồn được tách thành nhiều trường hoặc bản ghi đích.

Ví dụ:

- Địa chỉ tự do được phân tách thành số nhà, đường, phường, tỉnh, quốc gia.
- Một mã sản phẩm nguồn được tách thành mã sản phẩm, biến thể màu và kích cỡ nếu dữ liệu nguồn có thể phân biệt các thuộc tính đó.
- Một dòng tồn tổng được phân rã theo lô hoặc vị trí nếu nguồn phụ trợ có đủ dữ liệu chi tiết.

Không được tạo ra các giá trị chi tiết mà nguồn không cung cấp hoặc không có căn cứ nghiệp vụ. Nếu nguồn chỉ có tổng tồn 100 chiếc, không thể tự suy ra có 60 chiếc ở kho A và 40 chiếc ở kho B.

### 3.4. Nhiều-nhiều (Many-to-many)

Nhiều đối tượng nguồn liên hệ với nhiều đối tượng đích, thường cần bảng liên kết hoặc quy tắc phân bổ.

Ví dụ:

- Một nhân viên được gán nhiều cost center; một cost center có nhiều nhân viên.
- Một sản phẩm có nhiều nhà cung cấp; một nhà cung cấp cung cấp nhiều sản phẩm.
- Một khách hàng mua hàng qua nhiều pháp nhân; một pháp nhân phục vụ nhiều khách hàng.

Thường cần tạo bảng quan hệ, xác định khóa ghép, hiệu lực, vai trò, tỷ lệ phân bổ hoặc thứ tự ưu tiên. Không nhét nhiều mã vào một chuỗi duy nhất nếu ERP đích cần truy vấn, phân quyền và kiểm soát theo từng quan hệ.

### 3.5. Bảng tổng hợp kiểu mapping

| Quan hệ | Ví dụ | Cách xử lý điển hình | Rủi ro chính |
| --- | --- | --- | --- |
| 1:1 | Mã tiền tệ → mã tiền tệ | Copy có validation | Khác chuẩn hoặc khác precision |
| Nhiều-một | Nhiều mã legacy → một mã đích | Crosswalk, dedup, survivorship | Mất phân biệt hoặc lịch sử |
| Một-nhiều | Full address → các thành phần địa chỉ | Parse, lookup, review ngoại lệ | Tách sai hoặc tự suy diễn |
| Nhiều-nhiều | Employee ↔ cost center | Bảng liên kết và hiệu lực | Trùng quan hệ, sai tỷ lệ |
| Một-nhiều theo grain | Tồn tổng → tồn theo lô | Phân rã từ nguồn chi tiết đủ tin cậy | Tạo chi tiết giả |
| Nhiều-một theo grain | Nhiều dòng lịch sử → số dư tổng | Aggregate có quy tắc | Sai tổng hoặc mất drill-down |

## 4. Xác định grain trước khi gộp hoặc tách

Grain là mức chi tiết mà một bản ghi đại diện. Đây là quyết định nền tảng khi hai hệ thống có cấu trúc khác nhau.

Ví dụ:

- Nguồn lưu một dòng cho mỗi SKU trong mỗi kho.
- Đích lưu một dòng cho mỗi SKU, kho, vị trí, lô, serial và trạng thái QC.

Một dòng nguồn có thể cần tách thành nhiều dòng đích, nhưng chỉ khi có dữ liệu nguồn khác để xác định từng chiều. Nếu không có dữ liệu lô, không được gán lô giả cho các lượng tồn.

### 4.1. Các câu hỏi về grain

1. Một bản ghi là một đối tượng, một sự kiện hay một tổng hợp?
2. Khóa nghiệp vụ của bản ghi gồm những chiều nào?
3. Có nhiều dòng cùng mã nhưng khác pháp nhân, kỳ, trạng thái hoặc đơn vị không?
4. Dữ liệu nguồn có đủ chi tiết để nạp vào grain đích không?
5. Khi tổng hợp, có mất khả năng truy ngược đến chứng từ nguồn không?
6. Khi phân rã, có tạo ra giá trị hoặc quan hệ không tồn tại trong nguồn không?

### 4.2. Ví dụ tồn kho

Nguồn:

| SKU | Kho | Số lượng |
| --- | --- | ---: |
| A100 | WH01 | 100 |

Đích yêu cầu SKU + kho + vị trí + lô + trạng thái QC. Nếu nguồn chỉ có ba trường trên, mapping chỉ có thể nạp vào một cấu trúc đích tổng hợp hoặc một vị trí/lô tạm theo thiết kế được phê duyệt. Không thể tự tạo các dòng lô L01, L02 với số lượng tùy ý.

Nếu nguồn có bảng chi tiết:

| SKU | Kho | Vị trí | Lô | Trạng thái | Số lượng |
| --- | --- | --- | --- | --- | ---: |
| A100 | WH01 | R01 | L01 | Available | 60 |
| A100 | WH01 | R02 | L02 | QC Hold | 40 |

thì có thể ánh xạ thành hai dòng đích, với điều kiện mã kho/vị trí/lô và trạng thái được xác nhận.

### 4.3. Không nhầm aggregate với duplicate

Hai dòng nguồn có cùng SKU không nhất thiết là trùng. Chúng có thể thuộc kho, lô, pháp nhân, đơn vị tính hoặc trạng thái khác nhau. Trước khi gộp phải so sánh khóa nghiệp vụ và các chiều phân biệt; chỉ gộp khi chính sách xác nhận các bản ghi đại diện cùng một đối tượng hoặc cần tổng hợp ở grain đích.

## 5. Quy tắc gộp nhiều trường thành một trường

### 5.1. Gộp chuỗi

Ví dụ nguồn có:

| First name | Middle name | Last name |
| --- | --- | --- |
| Nguyễn | Văn | An |

Đích cần display name. Quy tắc có thể ghép theo thứ tự ngôn ngữ và loại bỏ khoảng trắng thừa:

~~~text
display_name = trim(join_non_empty([last_name, middle_name, first_name], " "))
~~~

Tuy nhiên, nếu đích vẫn cần tìm kiếm theo họ/tên hoặc gửi thư theo cách chuẩn hóa, nên giữ từng trường riêng và chỉ tạo display name như thuộc tính dẫn xuất. Không xóa các trường nguồn sau khi gộp.

### 5.2. Gộp địa chỉ

Nguồn có thể có address_line_1, address_line_2, ward_text, district_text, province_text, country_text. Đích có thể chuẩn hóa địa chỉ theo mã quốc gia và danh mục hành chính.

Quy tắc:

- Chuẩn hóa khoảng trắng và ký tự Unicode.
- Chuẩn hóa tên tỉnh/quốc gia bằng bảng crosswalk đã duyệt.
- Không suy ra phường hoặc mã bưu chính nếu nguồn không có căn cứ.
- Giữ raw address để tra cứu khi parse không chắc chắn.
- Đưa bản ghi mơ hồ vào exception queue thay vì gán đại một mã địa lý.

### 5.3. Gộp nhiều mã thành một mã đích

Ví dụ hai mã nhà cung cấp nguồn có thể thuộc cùng một pháp nhân và được xác nhận là cùng nhà cung cấp. Cần tạo crosswalk:

| Source system | Source vendor ID | Target supplier ID | Quyết định |
| --- | --- | --- | --- |
| LEGACY-A | V001 | SUP-0100 | Gộp sau xác nhận |
| LEGACY-B | 00077 | SUP-0100 | Gộp sau xác nhận |

Mỗi mã nguồn vẫn phải giữ liên kết tới SUP-0100 để tra cứu lịch sử và đối chiếu chứng từ. Nếu hai mã thực chất là hai chi nhánh có tài khoản ngân hàng hoặc điều khoản khác nhau, có thể cần hai supplier site hoặc hai đối tượng đích riêng.

### 5.4. Quy tắc khi giá trị xung đột

Nếu hai nguồn có cùng một đối tượng nhưng thuộc tính khác nhau, cần chính sách survivorship:

- Nguồn nào có thẩm quyền cao hơn cho từng thuộc tính?
- Dữ liệu nào mới hơn và thời điểm hiệu lực là gì?
- Có cần người dùng xác nhận không?
- Có giữ cả hai giá trị trong lịch sử hoặc thuộc tính phụ không?
- Khi không thể quyết định, ai là owner và trạng thái nào được dùng?

Không dùng “lấy bản ghi cập nhật gần nhất” làm quy tắc chung nếu hệ thống nguồn không đáng tin về timestamp hoặc cập nhật gần nhất không đồng nghĩa dữ liệu đúng.

## 6. Quy tắc tách một trường thành nhiều trường

### 6.1. Tách họ tên

Nếu nguồn chỉ có full name, việc tách thành first/middle/last name không phải lúc nào cũng xác định duy nhất, đặc biệt với tên đa thành phần hoặc nhiều ngôn ngữ. Có thể:

- Giữ full name ở trường display/raw.
- Dùng parser hoặc quy tắc theo locale nếu đã được kiểm chứng.
- Đưa trường hợp mơ hồ vào xử lý thủ công.
- Không tự đảo thứ tự họ và tên dựa trên giả định một quốc gia.

### 6.2. Tách địa chỉ

Một chuỗi địa chỉ có thể được parse theo dấu phẩy, từ khóa hoặc dịch vụ chuẩn hóa địa chỉ. Tuy nhiên, dấu phẩy không phải lúc nào cũng biểu thị ranh giới hành chính. Cần kiểm tra theo quốc gia, ngôn ngữ, mã bưu chính và danh mục chính thức.

### 6.3. Tách mã sản phẩm

Một mã nguồn có thể mã hóa nhiều thuộc tính, ví dụ nhóm hàng, màu và kích cỡ. Nếu ERP đích quản lý biến thể riêng, cần mapping:

| Legacy SKU | Target item | Color | Size |
| --- | --- | --- | --- |
| TS-BLK-M | TS | Black | M |
| TS-BLK-L | TS | Black | L |
| TS-WHT-M | TS | White | M |

Mã nguồn phải được lưu như alternate key hoặc cross-reference để chứng từ lịch sử và tích hợp vẫn truy ngược được. Không tách bằng vị trí ký tự nếu quy tắc mã nguồn có ngoại lệ chưa được liệt kê.

### 6.4. Tách một đối tượng thành nhiều đối tượng đích

Ví dụ một mã khách hàng nguồn được dùng chung cho ba pháp nhân, nhưng ERP đích quản lý customer account theo pháp nhân và site theo địa điểm. Khi tách:

- Xác định một global party hoặc master identity chung.
- Tạo customer account riêng theo pháp nhân nếu nghiệp vụ yêu cầu.
- Tạo site/address theo địa điểm và mục đích giao nhận/thanh toán.
- Giữ quan hệ giữa global party, account, site và mã nguồn.
- Xác định quyền sửa thuộc tính global và local.

Không nhân bản toàn bộ master nếu chỉ cần tách điều khoản thanh toán hoặc địa chỉ; chọn mức tách nhỏ nhất đáp ứng mô hình đích.

## 7. Gộp hoặc tách bản ghi và đối tượng nghiệp vụ

Gộp/tách bản ghi phức tạp hơn gộp/tách trường vì có thể ảnh hưởng khóa, giao dịch đang mở, lịch sử, quyền và nghĩa vụ kế toán.

### 7.1. Gộp đối tượng

Ví dụ hai mã customer được xác nhận là trùng và cần hợp nhất. Trước khi gộp:

1. So sánh định danh pháp lý, mã số thuế, địa chỉ, tài khoản và lịch sử.
2. Xác định bản ghi sống sót (survivor) theo chính sách.
3. Kiểm tra chứng từ mở, công nợ, đơn bán, khiếu nại và hợp đồng.
4. Xác định cách chuyển quan hệ từ mã cũ sang mã đích.
5. Giữ bảng cross-reference và lịch sử alias.
6. Xác nhận owner nghiệp vụ và kế toán trước khi nạp.

Không gộp hai khách hàng chỉ vì tên gần giống; mã số thuế hoặc định danh pháp lý có thể khác.

### 7.2. Tách đối tượng

Ví dụ một mã supplier cũ đang đại diện cho hai pháp nhân hoặc hai đơn vị thanh toán. Cần:

- Xác định các chứng từ nào thuộc từng đối tượng mới.
- Ánh xạ tài khoản ngân hàng, điều khoản và tiền tệ.
- Giữ quan hệ với mã nguồn và lịch sử giao dịch.
- Xác định cách xử lý PO/invoice/payment đang mở.
- Đối soát công nợ trước và sau khi tách.

Không chia số dư công nợ theo tỷ lệ tùy ý. Phân bổ phải dựa vào chứng từ, pháp nhân, đối tác hoặc căn cứ kế toán được duyệt.

### 7.3. Một nguồn thành nhiều đích và nhiều nguồn thành một đích

| Trường hợp | Ví dụ | Điều kiện bắt buộc |
| --- | --- | --- |
| Một customer → nhiều customer account | Khách hàng chung cho nhiều pháp nhân | Có quy tắc phân chia giao dịch và công nợ |
| Một kho → nhiều kho/vị trí | Kho cũ được phân thành kho vật lý và khu QC | Có dữ liệu vị trí/trạng thái hoặc quyết định kiểm kê |
| Nhiều GL account → một account | Gộp tài khoản cũ theo chart mới | Chủ kế toán duyệt mapping và đối soát số dư |
| Nhiều supplier → một supplier | Hợp nhất mã trùng | Có định danh, survivorship và cross-reference |
| Một cost center → nhiều cost center | Tách đơn vị chi phí | Có quy tắc phân bổ và effective date |

## 8. Chuyển đổi cấu trúc phân cấp và quan hệ

### 8.1. Phân cấp cha-con

Nguồn có thể lưu cây tổ chức bằng parent_id; đích có thể yêu cầu hierarchy versioned hoặc nhiều loại quan hệ. Cần:

- Giữ khóa nguồn và target ID cho từng node.
- Xác định root, parent, depth và thứ tự.
- Phát hiện node mồ côi, vòng lặp và parent không tồn tại.
- Xử lý thay đổi tổ chức theo ngày hiệu lực.
- Không làm phẳng cây nếu báo cáo, phân quyền hoặc workflow cần cấp bậc.

### 8.2. Làm phẳng hierarchy

Nếu đích cần một số trường như level_1, level_2, level_3, có thể tính đường dẫn từ cây nguồn. Nhưng cần xác định độ sâu tối đa, node vượt cấp, node bị đổi parent và cách lưu đường dẫn lịch sử. Làm phẳng phù hợp cho một số báo cáo, không nhất thiết thay thế cấu trúc cây chuẩn.

### 8.3. Quan hệ nhiều-nhiều

Một sản phẩm có thể được bán bởi nhiều pháp nhân và một pháp nhân có nhiều sản phẩm. Nên tạo bảng liên kết với các thuộc tính như:

- Source product ID và target product ID.
- Company/legal entity.
- Vai trò quan hệ: bán, mua, sản xuất hoặc lưu kho.
- Ngày hiệu lực và ngày hết hiệu lực.
- Trạng thái, owner và nguồn phê duyệt.

Nếu tỷ lệ phân bổ là một phần của quan hệ, tổng tỷ lệ cần được kiểm tra theo đúng phạm vi và kỳ hiệu lực.

## 9. Chuyển đổi mức chi tiết: tổng hợp và phân rã

### 9.1. Tổng hợp (aggregation)

Nhiều bản ghi chi tiết có thể được tổng hợp thành một bản ghi đích khi mô hình đích quản lý ở mức tổng hoặc khi dữ liệu lịch sử được archive riêng.

Ví dụ tổng hợp số dư GL theo tài khoản, pháp nhân, tiền tệ và kỳ. Phải giữ chiều đủ để phục vụ báo cáo và kiểm toán; không cộng các số dư khác tiền tệ hoặc khác pháp nhân vào cùng một tổng không có quy tắc.

### 9.2. Phân rã (disaggregation)

Một bản ghi tổng có thể được phân rã thành nhiều bản ghi chi tiết nếu nguồn có thông tin phân bổ hoặc doanh nghiệp phê duyệt một quy tắc có căn cứ.

Ví dụ chi phí tổng của một bộ phận được phân bổ theo giờ công đã ghi nhận. Nếu không có dữ liệu giờ công hoặc driver hợp lệ, không thể tự chia đều cho nhân viên rồi coi là dữ liệu lịch sử thật.

### 9.3. Bảo toàn tổng và sai số làm tròn

Khi phân bổ số tiền:

- Xác định đơn vị tiền tệ và precision.
- Chốt phương pháp làm tròn.
- Quy định cách xử lý phần dư.
- Bảo đảm tổng các dòng đích bằng tổng nguồn trong ngưỡng được duyệt.
- Lưu driver phân bổ, version và bằng chứng.

Ví dụ 100.000 VND chia đều cho ba cost center theo tỷ lệ bằng nhau có thể tạo hai dòng 33.333 VND và một dòng 33.334 VND. Phần dư phải được xử lý theo quy tắc nhất quán, không để tổng đích lệch 1 VND mà không giải thích.

## 10. Chuẩn hóa kiểu dữ liệu, đơn vị và giá trị

Khác biệt cấu trúc thường đi kèm khác biệt định dạng. Cần quy định cách chuyển đổi có thể lặp lại và kiểm thử.

### 10.1. Ngày và thời gian

- Phân biệt date, local datetime và timestamp có timezone.
- Xác định timezone nguồn, timezone đích và quy tắc daylight saving nếu có.
- Phân biệt ngày chứng từ, ngày ghi sổ, ngày hiệu lực và thời điểm cập nhật.
- Xử lý chuỗi ngày mơ hồ như 03/04/2026 bằng metadata locale, không đoán.
- Giữ timestamp nguồn nếu cần audit hoặc truy vết.

### 10.2. Số lượng và đơn vị tính

Khi chuyển đổi đơn vị, phải dùng conversion factor đã được owner duyệt và xác định chiều quy đổi.

Ví dụ:

- 1 thùng = 12 chiếc.
- Nguồn có 10 thùng.
- Đích lưu đơn vị cơ sở là chiếc.

\[
10\ \text{thùng} \times 12\ \frac{\text{chiếc}}{\text{thùng}}
= 120\ \text{chiếc}
\]

Phải kiểm tra hiệu lực của quy đổi theo sản phẩm, ngày và đơn vị. Không dùng một hệ số chung cho mọi SKU nếu quy cách đóng gói khác nhau.

### 10.3. Tiền tệ và tỷ giá

- Không cộng trực tiếp các giá trị khác tiền tệ.
- Xác định currency code, rate type, rate date và nguồn tỷ giá.
- Phân biệt số tiền giao dịch, số tiền nội tệ và số tiền báo cáo.
- Quy định precision, rounding và xử lý chênh lệch tỷ giá.
- Giữ giá trị nguồn để đối soát.

### 10.4. Boolean và trạng thái

Nguồn có thể dùng Y/N, 1/0, Active/Inactive; đích có nhiều trạng thái hơn. Mapping phải xác định đầy đủ:

| Source value | Target value | Ghi chú |
| --- | --- | --- |
| Y | Active | Chỉ khi trạng thái nguồn đủ điều kiện |
| N | Inactive | Không đồng nghĩa Blocked |
| HOLD | On Hold | Giữ nguyên lý do nếu có |
| CLOSED | Closed | Cần phân biệt đã đóng nghiệp vụ và đã hủy |
| Unknown/null | Exception | Không tự chuyển thành Active |

Không ánh xạ mọi giá trị không nhận diện thành trạng thái mặc định an toàn giả định. Giá trị không rõ phải được báo lỗi hoặc đưa vào xử lý.

### 10.5. Độ dài, precision và encoding

Kiểm tra truncation, ký tự Unicode, dấu tiếng Việt, leading zero, số lượng chữ số thập phân và ký tự đặc biệt. Mã như 000123 không được chuyển thành số 123 nếu số 0 đầu là một phần của định danh.

## 11. Xây dựng crosswalk và mapping specification

### 11.1. Crosswalk là gì?

Crosswalk là bảng đối chiếu mã/định danh giữa hệ thống nguồn và hệ thống đích. Nó hỗ trợ chuyển đổi, tra cứu, đối soát và xử lý tích hợp sau cutover.

| Source system | Source key | Target key | Mapping type | Effective date | Status |
| --- | --- | --- | --- | --- | --- |
| LEGACY-A | C00045 | CUST-1001 | 1:1 | 2026-01-01 | Approved |
| LEGACY-B | 000778 | CUST-1001 | Many-to-one | 2026-01-01 | Approved |
| LEGACY-A | WH-01 | WH-VN-01 | 1:1 | 2026-01-01 | Approved |

Crosswalk cần khóa duy nhất theo nguồn và hệ thống, target key hợp lệ, version, hiệu lực và owner. Nếu một source key có thể ánh xạ tới nhiều target key theo pháp nhân hoặc thời gian, khóa crosswalk phải bao gồm chiều đó.

### 11.2. Mapping specification

Mỗi quy tắc mapping nên có:

| Trường | Nội dung |
| --- | --- |
| Mapping ID/version | Mã và phiên bản quy tắc |
| Source system/object/field | Nguồn và trường cụ thể |
| Target object/field | Đối tượng và trường đích |
| Relationship | 1:1, many-to-one, one-to-many, many-to-many |
| Grain | Mức chi tiết nguồn và đích |
| Transformation | Công thức, lookup, parse, aggregate hoặc split |
| Default/null handling | Cách xử lý thiếu dữ liệu |
| Conflict/survivorship | Cách giải quyết nhiều giá trị |
| Validation | Điều kiện hợp lệ và kiểm tra sau chuyển |
| Exception route | Owner và cách xử lý không ánh xạ được |
| Source lineage | Khóa nguồn, batch/run ID |
| Owner/approver | Chủ dữ liệu và người phê duyệt |
| Test evidence | Test ID, kết quả và run |

### 11.3. Phân biệt quy tắc kỹ thuật và quyết định nghiệp vụ

Ví dụ “trim khoảng trắng đầu/cuối” thường là quy tắc kỹ thuật có thể được chuẩn hóa. Nhưng “gộp hai nhà cung cấp có cùng tên” là quyết định nghiệp vụ có thể ảnh hưởng hợp đồng, tài khoản ngân hàng và công nợ. Phải có owner duyệt, không để ETL developer tự quyết.

## 12. Quy tắc chọn bản ghi sống sót (Survivorship)

Khi gộp nhiều bản ghi thành một, cần chọn giá trị nào được giữ cho từng thuộc tính. Không nhất thiết một bản ghi nguồn thắng toàn bộ thuộc tính.

### 12.1. Các tiêu chí thường dùng

- Nguồn có thẩm quyền cho thuộc tính đó.
- Trạng thái đã được xác minh.
- Ngày hiệu lực hoặc thời điểm xác nhận.
- Mức đầy đủ và chất lượng dữ liệu.
- Quan hệ với chứng từ đang mở.
- Xác nhận của chủ dữ liệu.

### 12.2. Survivorship theo thuộc tính

Ví dụ một supplier xuất hiện ở hai hệ thống:

| Thuộc tính | LEGACY-A | LEGACY-B | Quy tắc chọn |
| --- | --- | --- | --- |
| Tên pháp lý | Công ty ABC | ABC Co., Ltd. | Chọn theo hồ sơ pháp lý đã xác minh |
| Mã số thuế | 0101234567 | 0101234567 | Giữ giá trị đã đối chiếu |
| Địa chỉ | Địa chỉ cũ | Địa chỉ mới | Chọn địa chỉ hiệu lực theo chứng từ xác nhận |
| Tài khoản ngân hàng | ****1234 | ****5678 | Không tự chọn; cần xác minh và phê duyệt |
| Điều khoản thanh toán | 30 ngày | 45 ngày | Có thể phải giữ theo pháp nhân/site |

Một đối tượng có thể cần nhiều supplier site hoặc nhiều thông tin thanh toán theo pháp nhân. Không ép mọi thuộc tính vào một giá trị duy nhất nếu nghiệp vụ cho phép nhiều giá trị hợp lệ.

## 13. Xử lý null, thiếu dữ liệu và giá trị không ánh xạ

### 13.1. Phân biệt các trường hợp

- **Null:** không có giá trị trong nguồn.
- **Blank/empty:** chuỗi rỗng hoặc chỉ có khoảng trắng.
- **Unknown:** nguồn không biết giá trị.
- **Not applicable:** thuộc tính không áp dụng.
- **Not collected:** chưa từng thu thập.
- **Invalid:** có giá trị nhưng không đúng miền hoặc định dạng.
- **Not mapped:** chưa có quy tắc chuyển đổi hoặc crosswalk.

Các trạng thái này không nên bị gom thành một giá trị mặc định nếu có ý nghĩa khác nhau.

### 13.2. Chiến lược xử lý

| Trường hợp | Cách xử lý gợi ý |
| --- | --- |
| Trường tùy chọn, null hợp lệ | Giữ null theo schema đích |
| Trường bắt buộc nhưng thiếu | Quarantine hoặc yêu cầu owner bổ sung |
| Có default được nghiệp vụ duyệt | Áp dụng default, ghi rõ nguồn quy tắc |
| Mã nguồn không tồn tại trong crosswalk | Exception, không tự sinh mã đích |
| Giá trị sai định dạng | Cleanse theo quy tắc đã duyệt hoặc quarantine |
| Nhiều giá trị xung đột | Survivorship/manual review |
| Không áp dụng | Dùng trạng thái/flag rõ ràng nếu schema đích hỗ trợ |

### 13.3. Không biến dữ liệu thiếu thành dữ liệu có vẻ hợp lệ

Ví dụ, thiếu mã số thuế không nên tự điền một chuỗi giả để qua validation nếu không có quy tắc nghiệp vụ hợp lệ. Thiếu trạng thái QC không được mặc định thành Available. Việc “làm sạch” phải tăng độ tin cậy, không che giấu vấn đề.

## 14. Kiểm soát tính duy nhất và gộp dữ liệu trùng

### 14.1. Exact match và fuzzy match

- **Exact match:** so khớp chính xác theo khóa hoặc tập thuộc tính đã chuẩn hóa.
- **Fuzzy match:** so sánh gần đúng tên, địa chỉ, số điện thoại hoặc thuộc tính khác để phát hiện khả năng trùng.

Fuzzy match chỉ tạo candidate để rà soát, không tự động kết luận hai đối tượng là một nếu có rủi ro pháp lý/tài chính.

### 14.2. Quy trình deduplication

1. Chuẩn hóa thuộc tính phục vụ so khớp.
2. Chọn blocking key để giảm số cặp so sánh.
3. Tính điểm tương đồng theo thuộc tính và trọng số đã xác định.
4. Phân loại auto-match, manual review và no-match theo ngưỡng được phê duyệt.
5. Chủ dữ liệu xác nhận các trường hợp có rủi ro.
6. Chọn survivor và tạo crosswalk.
7. Chuyển quan hệ/chứng từ và kiểm tra duplicate sau nạp.

### 14.3. Ví dụ

Hai supplier cùng tên thương mại nhưng khác mã số thuế có thể là hai pháp nhân khác nhau. Hai supplier khác tên viết tắt nhưng cùng mã số thuế có thể là cùng pháp nhân nhưng khác site. Phải xác định entity resolution ở cấp legal party, account hay site trước khi gộp.

## 15. Bảo toàn lịch sử và hiệu lực thời gian

Gộp hoặc tách dữ liệu có thể làm mất lịch sử nếu chỉ giữ giá trị hiện tại.

### 15.1. Các loại thời gian

- **Transaction time:** thời điểm giao dịch được ghi nhận.
- **Effective time:** thời điểm thuộc tính có hiệu lực trong nghiệp vụ.
- **System update time:** thời điểm hệ thống cập nhật bản ghi.
- **Migration snapshot time:** thời điểm trích xuất dữ liệu.

Không dùng một timestamp duy nhất để đại diện cho tất cả nếu nghiệp vụ cần phân biệt.

### 15.2. Slowly Changing Dimension và lịch sử

Nếu ERP đích cần lưu lịch sử thay đổi thuộc tính, phải xác định:

- Chỉ giữ giá trị hiện tại hay giữ các phiên bản có hiệu lực?
- Ngày bắt đầu/kết thúc hiệu lực.
- Bản ghi nào là hiện hành.
- Cách xử lý khoảng thời gian chồng lấn hoặc bị hở.
- Có cần giữ giá trị nguồn trước chuyển đổi không?

Ví dụ địa chỉ nhà cung cấp thay đổi giữa năm. Nếu mọi hóa đơn lịch sử cần hiển thị địa chỉ tại thời điểm phát hành, chỉ lưu địa chỉ hiện tại sẽ không đủ.

### 15.3. Lưu dấu vết nguồn

Nên giữ source system, source object ID, source key, migration run ID và mapping version. Với đối tượng gộp, lưu tất cả source key đã hợp nhất. Với đối tượng tách, lưu quan hệ source-to-target và lý do phân chia.

## 16. Ví dụ end-to-end: gộp, tách và chuyển đổi dữ liệu nhà cung cấp

### 16.1. Bối cảnh giả định

Hai hệ thống nguồn quản lý nhà cung cấp:

| Nguồn | Mã | Tên | Mã số thuế | Pháp nhân sử dụng |
| --- | --- | --- | --- | --- |
| LEGACY-A | V001 | Công ty Minh An | 0101234567 | VN01 |
| LEGACY-B | 00077 | Minh An Co Ltd | 0101234567 | VN01 |
| LEGACY-B | 00078 | Minh An Co Ltd | 0101234567 | SG01 |

ERP đích có global supplier party, supplier account theo pháp nhân và supplier site theo địa điểm. Doanh nghiệp xác nhận V001 và 00077 là cùng party; 00078 là account dùng cho SG01, cùng party nhưng có điều khoản và site riêng.

### 16.2. Quyết định cấu trúc

- Gộp V001 và 00077 vào global party SUP-P-100.
- Gắn account VN01 là SUP-VN-100.
- Gắn account SG01 là SUP-SG-100.
- Tạo site riêng theo địa điểm và mục đích thanh toán/giao nhận.
- Lưu crosswalk từ cả ba source key về party/account đích tương ứng.
- Giữ điều khoản thanh toán theo từng account, không gộp thành một giá trị toàn cục.

### 16.3. Crosswalk minh họa

| Source key | Target party | Target account | Legal entity |
| --- | --- | --- | --- |
| LEGACY-A/V001 | SUP-P-100 | SUP-VN-100 | VN01 |
| LEGACY-B/00077 | SUP-P-100 | SUP-VN-100 | VN01 |
| LEGACY-B/00078 | SUP-P-100 | SUP-SG-100 | SG01 |

### 16.4. Kiểm tra sau chuyển đổi

- Tổng số party đích phản ánh số pháp nhân thực tế, không đếm trùng mã nguồn.
- Mỗi account thuộc đúng pháp nhân.
- Site, địa chỉ, tài khoản thanh toán và điều khoản không bị trộn.
- PO/invoice/AP open item tham chiếu đúng account.
- Tra cứu bằng mã nguồn cũ vẫn tìm được đối tượng đích.
- Công nợ theo VN01 và SG01 được đối soát riêng.

Ví dụ cho thấy **gộp ở cấp party không có nghĩa gộp account, site hoặc công nợ**. Cần chọn đúng cấp đối tượng để tránh mất ranh giới pháp nhân.

## 17. Ví dụ chuyển đổi cấu trúc tài khoản kế toán

### 17.1. Bối cảnh

Nguồn có một tài khoản chi phí 6420 dùng cho nhiều loại chi phí. ERP đích yêu cầu phân loại theo tài khoản và cost center. Nếu dữ liệu nguồn có mã bộ phận hoặc chứng từ chi tiết, có thể ánh xạ theo quy tắc. Nếu chỉ có số dư tổng tài khoản 6420 mà không có chi tiết, không thể tự phân bổ chính xác sang các cost center.

### 17.2. Trường hợp có dữ liệu chi tiết

| Source account | Source department | Amount | Target account | Target cost center |
| --- | --- | ---: | --- | --- |
| 6420 | SALES | 60.000.000 | 642100 | CC-SALES |
| 6420 | HR | 25.000.000 | 642200 | CC-HR |
| 6420 | IT | 15.000.000 | 642300 | CC-IT |

Tổng nguồn là 100.000.000 VND; tổng đích cũng phải là 100.000.000 VND:

\[
60.000.000 + 25.000.000 + 15.000.000 = 100.000.000
\]

### 17.3. Trường hợp chỉ có số dư tổng

Nếu nguồn chỉ có một dòng 6420 = 100.000.000 VND, cần một trong các quyết định:

- Giữ số dư ở tài khoản đích tổng hợp phù hợp.
- Dùng một cost center trung tâm nếu chủ kế toán phê duyệt.
- Tìm dữ liệu phụ trợ có căn cứ để phân bổ.
- Ghi nhận ngoại lệ và xử lý theo quyết định kế toán.

Không tự chia 60/25/15 theo tỷ lệ ví dụ khi không có bằng chứng nguồn. Điều đó tạo dữ liệu chi tiết giả và có thể ảnh hưởng báo cáo quản trị.

## 18. Đối soát và bảo toàn tổng sau gộp/tách

### 18.1. Các cấp đối soát

- **Record count:** số bản ghi nguồn, số bản ghi bị gộp, số bản ghi đích.
- **Distinct key:** số khóa duy nhất trước và sau.
- **Relationship count:** số quan hệ được tạo, chuyển hoặc loại.
- **Amount/quantity:** tổng số tiền, số lượng, số dư và phần dư làm tròn.
- **Distribution:** phân bố theo pháp nhân, trạng thái, đơn vị, tiền tệ, kho.
- **Lineage:** mỗi bản ghi đích có thể truy về nguồn nào.

### 18.2. Công thức

Với phép chuyển đổi cần bảo toàn tổng:

\[
\text{Variance} = \text{Target total} - \text{Expected source total}
\]

Với mapping gộp, expected source total phải được tính sau khi loại bản ghi trùng theo chính sách, không cộng hai lần cùng một đối tượng. Với mapping tách, tổng các bản ghi đích phải khớp giá trị nguồn nếu quy tắc không làm thay đổi giá trị.

### 18.3. Không chỉ đối soát tổng toàn hệ thống

Sai lệch +100 ở pháp nhân VN01 và -100 ở SG01 có thể triệt tiêu thành tổng bằng 0. Vì vậy phải đối soát theo các chiều quan trọng: pháp nhân, tài khoản, tiền tệ, kho, trạng thái, kỳ và loại chứng từ.

## 19. Xử lý ngoại lệ và quarantine

Các bản ghi không thể gộp/tách/chuyển đổi tự động cần được đưa vào luồng xử lý có chủ sở hữu.

### 19.1. Các loại ngoại lệ

- Không tìm thấy crosswalk.
- Một source key ánh xạ tới nhiều target key mà thiếu điều kiện phân biệt.
- Nhiều bản ghi có dữ liệu xung đột.
- Thiếu thông tin bắt buộc để tách.
- Không xác định được grain hoặc quan hệ.
- Giá trị vượt giới hạn field đích.
- Không thể bảo toàn tổng do dữ liệu nguồn không đầy đủ.
- Không có chủ dữ liệu phê duyệt quyết định.

### 19.2. Exception register

| Trường | Nội dung |
| --- | --- |
| Exception ID | Mã duy nhất |
| Source key/object | Đối tượng nguồn |
| Target object | Đối tượng đích dự kiến |
| Mapping ID/version | Quy tắc liên quan |
| Error category | Loại ngoại lệ |
| Impact/severity | Mức ảnh hưởng |
| Proposed resolution | Phương án đề xuất |
| Data owner | Người quyết định nghiệp vụ |
| Due date/status | Hạn và trạng thái |
| Retest run/evidence | Vòng chạy xác nhận |

Không âm thầm bỏ qua bản ghi lỗi hoặc dùng giá trị mặc định để ép nạp. Nếu cần loại khỏi phạm vi, phải có phê duyệt, số lượng, giá trị và tác động được báo cáo.

## 20. Kiểm thử quy tắc gộp, tách và chuyển đổi

### 20.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra hàm parse/normalize/convert | Tách mã sản phẩm, quy đổi UOM |
| Mapping test | Kiểm tra crosswalk và quy tắc field | Nhiều mã nguồn về một target ID |
| Referential test | Kiểm tra quan hệ cha-con | Invoice vẫn tham chiếu đúng supplier account |
| Data quality test | Kiểm tra duplicate, null, invalid | Mã số thuế thiếu hoặc trùng |
| Reconciliation test | Bảo toàn số lượng/giá trị | Tổng GL, AR/AP, tồn kho |
| Business process test | Giao dịch trên cấu trúc đích | Tạo PO và nhận hàng sau migration |
| Security test | Phạm vi dữ liệu và quyền | VN01 không truy cập account SG01 |
| Regression test | Không phá dữ liệu/quy trình đã chạy | Báo cáo và tích hợp hiện hữu |

### 20.2. Bộ test case mẫu

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| MAP-T01 | Trường 1:1 có giá trị hợp lệ | Chuyển đúng giá trị và datatype |
| MAP-T02 | Hai mã supplier đã xác nhận trùng | Gộp về đúng party, giữ crosswalk |
| MAP-T03 | Hai supplier cùng tên nhưng khác mã số thuế | Không tự gộp |
| MAP-T04 | Full address có đủ thành phần | Tách đúng theo locale và danh mục |
| MAP-T05 | Địa chỉ mơ hồ hoặc thiếu tỉnh | Quarantine/manual review |
| MAP-T06 | Một SKU có nhiều biến thể | Tạo đúng item/variant và alternate key |
| MAP-T07 | Tồn tổng không có dữ liệu lô | Không tự phân bổ lô |
| MAP-T08 | Đổi đơn vị thùng sang chiếc | Quy đổi đúng factor theo SKU |
| MAP-T09 | Giá trị tiền tệ có phần dư | Làm tròn theo rule, tổng không lệch ngoài ngưỡng |
| MAP-T10 | Nhiều source account gộp vào GL đích | Tổng số dư và chiều pháp nhân khớp |
| MAP-T11 | Một source account tách theo cost center | Chỉ phân bổ khi có driver được duyệt |
| MAP-T12 | Source key xuất hiện lại khi retry | Không tạo target record trùng |
| MAP-T13 | Bản ghi có ngày hiệu lực chồng lấn | Báo lỗi hoặc xử lý theo rule lịch sử |
| MAP-T14 | Một target record có nhiều source key | Lineage đầy đủ và tra cứu hai chiều |

### 20.3. Bằng chứng cần lưu

Mỗi test cần có source snapshot/run ID, mapping version, target version, dữ liệu đầu vào, kết quả kỳ vọng, kết quả thực tế, log, target key, sai lệch, người chạy và người xác nhận. Với các phép gộp/tách ảnh hưởng tài chính hoặc pháp lý, cần sign-off của owner tương ứng.

## 21. Quy trình triển khai mapping từ khảo sát đến cutover

~~~mermaid
flowchart TD
    A["Khảo sát cấu trúc và ngữ nghĩa nguồn"] --> B["Xác định grain và mô hình đích"]
    B --> C["Phân loại quan hệ 1:1 / N:1 / 1:N / N:M"]
    C --> D["Thiết kế crosswalk và transformation rules"]
    D --> E["Owner review: survivorship, split, merge, exceptions"]
    E --> F["Build mapping và validation"]
    F --> G["Mock migration / test"]
    G --> H{"Reconciliation và business test đạt?"}
    H -- "Không" --> I["Quarantine, sửa rule và tăng version"]
    I --> F
    H -- "Có" --> J["Sign-off và khóa mapping version"]
    J --> K["Cutover snapshot + delta migration"]
    K --> L["Đối soát, xác nhận và mở vận hành"]
~~~

### Bước 1 – Khảo sát nguồn

Thu thập data dictionary, schema, mẫu dữ liệu, quy tắc nghiệp vụ, quan hệ, volume, lịch sử và owner. Phân biệt dữ liệu thật, dữ liệu dẫn xuất và dữ liệu do người dùng tự nhập.

### Bước 2 – Xác định mô hình đích

Làm rõ object, grain, khóa, quan hệ, required field, phạm vi pháp nhân, hiệu lực và quy tắc chuẩn của ERP đích. Không để mapping tự quyết định mô hình đích.

### Bước 3 – Phân loại kiểu chuyển đổi

Gắn loại 1:1, many-to-one, one-to-many hoặc many-to-many; xác định có gộp/tách trường, bản ghi, quan hệ hay mức chi tiết.

### Bước 4 – Thiết kế và duyệt quy tắc

Viết công thức, lookup, survivorship, default, exception, lineage và validation. Chủ dữ liệu/phòng ban chuyên môn duyệt các quyết định nghiệp vụ.

### Bước 5 – Xây dựng và kiểm thử

Version hóa mapping, tạo test case, chạy mẫu, phân loại lỗi, xử lý ngoại lệ và chạy lại. Không sửa mapping ngoài quy trình change control.

### Bước 6 – Reconciliation và sign-off

Đối chiếu số lượng, khóa, quan hệ, giá trị, trạng thái và khả năng dùng trong quy trình. Ghi rõ các sai lệch được chấp nhận.

### Bước 7 – Khóa version và cutover

Khóa mapping/script version, xác định delta, freeze, thứ tự load và người chịu trách nhiệm. Mọi thay đổi sau sign-off phải đánh giá tác động và test lại.

## 22. RACI và quản trị quyết định mapping

| Hoạt động | Data Owner | Data Steward | Functional Lead | Data/ETL Lead | Finance/Control | PMO |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Xác nhận ý nghĩa dữ liệu nguồn | A | R | C | C | C | I |
| Chốt grain/mô hình đích | C | C | A/R | C | C | I |
| Đề xuất quy tắc mapping | C | R | A | R | C | I |
| Duyệt gộp/tách đối tượng | A | R | C | C | C | I |
| Duyệt phân bổ tài chính | C | C | C | R | A | I |
| Xây script và validation | I | C | C | A/R | C | I |
| Đối soát dữ liệu | A | R | C | R | A/R theo miền | I |
| Chấp nhận ngoại lệ | A | R | C | C | A theo thẩm quyền | I |
| Khóa mapping baseline | C | R | C | R | C | A |

RACI cần được điều chỉnh để mỗi quyết định có một người chịu trách nhiệm cuối cùng. Data/ETL Lead chịu trách nhiệm triển khai kỹ thuật; không tự quyết định gộp hai pháp nhân hoặc phân bổ số dư kế toán.

## 23. Chỉ số kiểm soát chất lượng mapping

| Chỉ số | Công thức gợi ý | Ý nghĩa |
| --- | --- | --- |
| Mapping coverage | Số source field/object có quy tắc đã duyệt / tổng phạm vi cần map | Mức hoàn chỉnh thiết kế |
| Auto-match rate | Số bản ghi được map tự động / tổng bản ghi trong phạm vi | Mức tự động hóa |
| Manual review rate | Số bản ghi cần quyết định thủ công / tổng bản ghi | Khối lượng xử lý ngoại lệ |
| Unmapped rate | Số bản ghi không có target mapping / tổng bản ghi | Khoảng trống mapping |
| Duplicate merge rate | Số bản ghi nguồn được gộp / tổng bản ghi nguồn | Theo dõi hợp nhất |
| Referential integrity rate | Số quan hệ hợp lệ / tổng quan hệ kiểm tra | Chất lượng liên kết |
| Reconciliation variance | Chênh lệch nguồn–đích theo chỉ tiêu | Độ chính xác |
| Lineage completeness | Số target record có source lineage / tổng target record được migrate | Khả năng truy vết |

Không dùng auto-match rate cao làm mục tiêu độc lập. Một quy tắc tự động gộp sai có thể gây hậu quả lớn hơn việc đưa bản ghi vào manual review. Cần theo dõi precision của match, tỷ lệ merge bị đảo và mức độ trọng yếu.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Mapping theo tên cột | Hai trường khác ngữ nghĩa bị coi là tương đương | Xác định business definition và owner |
| Gộp bản ghi chỉ vì tên giống | Hợp nhất nhầm pháp nhân/đối tác | Match theo định danh, site và xác nhận |
| Tách dữ liệu bằng vị trí ký tự không có rule | Tách sai mã hoặc tên | Parser theo cấu trúc, test ngoại lệ |
| Tạo chi tiết không có nguồn | Dữ liệu đích giả và khó kiểm toán | Chỉ phân rã khi có driver hoặc quyết định |
| Tổng hợp khác tiền tệ/đơn vị | Sai giá trị | Chuẩn hóa currency/UOM trước aggregate |
| Mất source key sau khi gộp | Không truy ngược chứng từ | Crosswalk và lineage hai chiều |
| Dùng default để lấp mọi null | Che giấu thiếu dữ liệu | Phân biệt null/unknown/invalid và quarantine |
| Gộp ở cấp party nhưng trộn account | Sai pháp nhân, điều khoản và công nợ | Tách party/account/site rõ ràng |
| Chỉ đối soát tổng | Sai lệch giữa đơn vị triệt tiêu lẫn nhau | Đối soát theo chiều chi tiết |
| Sửa mapping không version | Không tái hiện được kết quả run | Version và change log |
| Fuzzy match tự động gộp | Hợp nhất nhầm đối tượng | Ngưỡng và manual review theo rủi ro |
| Bỏ qua lịch sử hiệu lực | Mất khả năng giải thích dữ liệu quá khứ | Giữ effective date và source lineage |

## 25. Bài tập thực hành

### 25.1. Đề bài

Một doanh nghiệp chuẩn bị chuyển dữ liệu sang ERP mới. Các nguồn có cấu trúc:

- Hệ thống A lưu khách hàng theo một mã và một địa chỉ chuỗi.
- Hệ thống B lưu khách hàng theo mã riêng, có nhiều địa chỉ giao hàng và mã số thuế.
- ERP đích có global party, customer account theo pháp nhân và customer site theo địa điểm.
- Nguồn kho chỉ có số lượng theo SKU và kho; một file kiểm kê phụ có lô và trạng thái QC cho một phần hàng.
- Nguồn kế toán có một tài khoản chi phí tổng, một số chứng từ có cost center nhưng số dư đầu kỳ chỉ có tổng tài khoản.

Yêu cầu:

1. Xác định kiểu mapping cho khách hàng, địa chỉ, tồn kho và tài khoản chi phí.
2. Đề xuất khóa và crosswalk để gộp mã khách hàng trùng mà vẫn giữ được lịch sử.
3. Nêu trường hợp nào không đủ dữ liệu để tách thành customer site, lot hoặc cost center.
4. Viết ít nhất năm quy tắc chuyển đổi và điều kiện ngoại lệ.
5. Xác định cách đối soát số lượng, số dư và quan hệ sau migration.
6. Nêu quyết định nào phải do Data Owner/Finance Owner phê duyệt.

### 25.2. Gợi ý tự đối chiếu

- Khách hàng có thể cần gộp ở cấp global party nhưng vẫn tách account theo pháp nhân và site theo địa điểm. Mã số thuế, định danh pháp lý và chứng từ mở là căn cứ quan trọng; không gộp chỉ theo tên.
- Địa chỉ chuỗi chỉ có thể tách chắc chắn khi parser/danh mục địa lý đủ tin cậy. Địa chỉ mơ hồ cần giữ raw value và đưa vào review.
- Tồn kho tổng chỉ được tách theo lô/trạng thái khi file kiểm kê phụ có khóa liên kết và phạm vi đầy đủ. Phần không có chi tiết phải giữ ở mức tổng hoặc xử lý theo quyết định kho, không tự phân bổ.
- Số dư tài khoản chi phí tổng không thể phân rã theo cost center nếu không có driver được duyệt. Có thể giữ ở tài khoản/cost center tổng hợp theo quyết định kế toán.
- Crosswalk phải giữ mọi source key, target party/account/site và effective date.
- Đối soát theo pháp nhân, tài khoản, tiền tệ, SKU, kho, lô và trạng thái; không chỉ kiểm tra tổng toàn hệ thống.

## 26. Tiêu chí Go/No-Go cho mapping baseline trước cutover

Không nên khóa mapping baseline chỉ vì tất cả script đã chạy xong. Quyết định cutover phải dựa trên mức độ hoàn chỉnh của quy tắc, bằng chứng chất lượng, khả năng truy vết và việc xử lý ngoại lệ.

| Nhóm điều kiện | Go khi | No-Go khi |
| --- | --- | --- |
| Ngữ nghĩa và grain | Source/target definition, grain và quan hệ đã được owner xác nhận | Chưa rõ một dòng nguồn/đích đại diện cho điều gì |
| Quy tắc gộp/tách | Có rule, survivorship, driver và phê duyệt cho các phép biến đổi trọng yếu | Gộp/tách có thể làm mất pháp nhân, lịch sử hoặc chi tiết tài chính |
| Crosswalk/lineage | Source key truy được tới target key và ngược lại trong phạm vi cần thiết | Không truy được nguồn của bản ghi đích hoặc mã nguồn cũ |
| Chất lượng | Duplicate, null, invalid, quan hệ mồ côi được xử lý hoặc có quyết định | Còn lỗi nghiêm trọng chưa có owner/biện pháp |
| Đối soát | Số lượng, giá trị, trạng thái và chiều nghiệp vụ khớp trong ngưỡng đã duyệt | Sai lệch tài chính, tồn kho hoặc pháp nhân chưa giải thích |
| Kiểm thử | Test mapping, boundary, retry và quy trình đích đạt | Chưa kiểm tra trường hợp gộp/tách trọng yếu |
| Quản trị | Mapping version, change log, owner và sign-off đầy đủ | Có thay đổi chưa phê duyệt hoặc không rõ người chịu trách nhiệm |
| Vận hành | Có exception queue, runbook và người xử lý sau cutover | Ngoại lệ sẽ bị bỏ sót hoặc không có người tiếp nhận |

**Go có điều kiện** chỉ phù hợp khi sai lệch còn lại không ảnh hưởng gate pháp lý, tài chính, bảo mật hoặc khả năng vận hành; có owner, hạn, biện pháp bù và người có thẩm quyền chấp nhận. Không dùng tỷ lệ mapping coverage cao để che một nhóm dữ liệu trọng yếu chưa được xác minh.

## 27. Checklist nghiệm thu quy tắc gộp, tách và chuyển đổi

- [ ] Đã xác định business definition, grain và khóa nghiệp vụ của nguồn/đích.
- [ ] Đã phân loại quan hệ 1:1, many-to-one, one-to-many và many-to-many.
- [ ] Mọi phép gộp có rule survivorship, xử lý xung đột và owner phê duyệt.
- [ ] Mọi phép tách có đủ dữ liệu nguồn hoặc driver được duyệt; không tự tạo chi tiết.
- [ ] Đã phân biệt party, account, site, pháp nhân và các cấp đối tượng liên quan.
- [ ] Có crosswalk và source lineage để truy vết hai chiều.
- [ ] Đã xác định null, blank, unknown, invalid, default và exception riêng biệt.
- [ ] Đã xử lý datatype, precision, encoding, timezone, currency và UOM.
- [ ] Đã kiểm tra duplicate, referential integrity và quan hệ cha-con.
- [ ] Mapping có version, owner, approver, effective date và change log.
- [ ] Có test dữ liệu biên, xung đột, ngoại lệ, retry và idempotency.
- [ ] Đối soát theo số lượng, giá trị, trạng thái, pháp nhân và chiều nghiệp vụ.
- [ ] Các sai lệch có severity, owner, hạn và quyết định chấp nhận.
- [ ] Data Owner, Functional Owner và Finance/Control Owner ký đúng phạm vi.
- [ ] Mapping baseline được khóa trước cutover; thay đổi sau sign-off được kiểm soát.

**Nguyên tắc cần nhớ:** khi cấu trúc nguồn khác đích, đừng chỉ chuyển trường theo tên hoặc cố làm cho dữ liệu nạp được. Hãy xác định đúng **ngữ nghĩa, grain, quan hệ và ranh giới nghiệp vụ**, rồi mới chọn cách gộp, tách hoặc chuyển đổi. Mỗi quyết định phải có căn cứ, owner, version, source lineage, kiểm tra và đối soát. Nếu nguồn không đủ thông tin để tạo cấu trúc chi tiết ở đích, hãy giữ đúng mức dữ liệu đã biết và xử lý ngoại lệ có kiểm soát, thay vì tạo ra một sự thật không tồn tại.
