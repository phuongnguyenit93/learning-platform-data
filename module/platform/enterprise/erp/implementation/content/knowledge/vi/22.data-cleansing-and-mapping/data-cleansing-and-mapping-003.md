# Xử lý mã ngừng dùng, dữ liệu thiếu và tham chiếu không tồn tại

## 1. Mục tiêu và bối cảnh

Trong dự án **ERP_IMPLEMENTATION**, dữ liệu từ hệ thống cũ thường đã tích lũy qua nhiều năm, nhiều pháp nhân và nhiều lần thay đổi quy trình. Khi chuẩn bị migration, nhóm dự án có thể gặp mã nhà cung cấp đã ngừng giao dịch, cost center đã đóng, mã hàng đã thay thế, trường dữ liệu bắt buộc bị bỏ trống hoặc giao dịch tham chiếu tới một khách hàng/kho/tài khoản không còn tồn tại trong danh mục nguồn.

Những vấn đề này không thể xử lý bằng cách điền một giá trị mặc định hoặc thay mọi mã cũ bằng mã mới có tên gần giống. Một mã đã ngừng dùng có thể vẫn cần thiết để hiểu chứng từ lịch sử; dữ liệu thiếu có thể là thông tin chưa thu thập, không áp dụng hoặc không được phép cung cấp; tham chiếu không tồn tại có thể do dữ liệu nguồn sai, do thứ tự trích xuất, hoặc do bản ghi cha đã được hợp nhất. Mỗi nguyên nhân cần cách xử lý khác nhau.

**Làm sạch và mapping dữ liệu** là quá trình xác định chất lượng, chuẩn hóa, xác minh, liên kết và chuyển đổi dữ liệu từ nguồn sang mô hình đích theo quy tắc được chủ dữ liệu phê duyệt. Mục tiêu không phải làm cho mọi ô đều có giá trị, mà là bảo đảm dữ liệu đúng, có ý nghĩa, có nguồn gốc, có thể sử dụng cho nghiệp vụ và có thể giải thích khi đối soát.

Sau bài học, người học có thể:

- Phân biệt mã ngừng dùng, mã bị khóa, mã được thay thế, dữ liệu thiếu và tham chiếu không tồn tại.
- Nhận diện dữ liệu thiếu có thể chấp nhận, cần bổ sung hoặc phải chặn migration.
- Thiết kế mapping một-một, nhiều-một, một-nhiều và trường hợp không có mapping.
- Xử lý giao dịch lịch sử và giao dịch mới khi mã nguồn đã hết hiệu lực.
- Phát hiện orphan reference và xác định nguyên nhân trước khi khắc phục.
- Xây dựng quy trình profiling, cleansing, mapping, exception handling và phê duyệt.
- Bảo toàn khóa nguồn, audit trail và khả năng truy vết sau khi chuyển ERP.
- Kiểm thử chất lượng, tính toàn vẹn tham chiếu và kết quả đối soát trước cutover.

Bài học nằm trong phạm vi làm sạch và mapping dữ liệu của ERP, bao gồm dữ liệu chủ, dữ liệu tham chiếu, giao dịch và quan hệ giữa chúng. Các quyết định về thuế, pháp lý, kế toán hoặc dữ liệu cá nhân phải được xác nhận bởi đúng chủ sở hữu nghiệp vụ và chuyên gia có thẩm quyền.

## 2. Nhận diện đúng ba nhóm vấn đề

Ba nhóm trong tiêu đề thường xuất hiện cùng lúc nhưng không đồng nghĩa.

| Nhóm vấn đề | Định nghĩa | Ví dụ | Rủi ro nếu xử lý sai |
| --- | --- | --- | --- |
| **Mã ngừng dùng (retired/deprecated code)** | Mã từng hợp lệ nhưng hiện không còn được phép dùng cho giao dịch mới hoặc đã được thay thế | Cost center CC-110 đã đóng; mã hàng MAT-008 đã thay bằng ITEM-008 | Mất lịch sử, giao dịch mới dùng mã cũ hoặc mapping sai |
| **Dữ liệu thiếu (missing/incomplete data)** | Thuộc tính bắt buộc hoặc hữu ích không có giá trị, không rõ trạng thái hoặc không đủ độ tin cậy | Thiếu ngày đến hạn, thiếu UoM, thiếu mã số thuế trong trường hợp cần thiết | Không tính được, không định tuyến được hoặc vi phạm kiểm soát |
| **Tham chiếu không tồn tại (orphan reference)** | Bản ghi chứa khóa tham chiếu tới đối tượng không tìm thấy trong danh mục hoặc quan hệ đích | PO line trỏ tới item không có trong item master; invoice trỏ tới vendor ID không có | Không thể liên kết giao dịch, sai số dư hoặc mất tính toàn vẹn |

Một bản ghi có thể gặp nhiều vấn đề. Ví dụ PO có cost center đã đóng, mã hàng đã ngừng dùng và thiếu đơn vị tính. Cần tạo các issue riêng, xác định nguyên nhân và owner; không gộp thành một nhãn “dữ liệu lỗi” rồi sửa hàng loạt.

## 3. Phân biệt các trạng thái của mã đã ngừng dùng

Không phải mã không còn hoạt động đều có cùng ý nghĩa. Trước khi mapping, phải biết trạng thái và ngày hiệu lực của mã.

| Trạng thái | Ý nghĩa | Hành động thường gặp |
| --- | --- | --- |
| **Active** | Được phép sử dụng trong phạm vi và thời gian hiện tại | Cho phép giao dịch theo quyền |
| **Blocked** | Tạm thời không cho giao dịch do kiểm soát hoặc sự cố | Chặn giao dịch mới; giữ lịch sử |
| **Inactive** | Không còn hoạt động theo chính sách danh mục | Không dùng cho giao dịch mới; có thể giữ để tra cứu |
| **Deprecated** | Đã có mã hoặc cách biểu diễn thay thế được khuyến nghị | Hiển thị cảnh báo và mapping sang mã thay thế nếu hợp lệ |
| **End-dated** | Có ngày kết thúc hiệu lực cụ thể | Chỉ hợp lệ cho nghiệp vụ trong khoảng thời gian hiệu lực |
| **Merged** | Đã hợp nhất vào một bản ghi khác | Giữ alias/source ID và liên kết tới bản ghi nhận |
| **Superseded** | Được thay bằng mã khác, nhưng không nhất thiết là cùng đối tượng trong mọi khía cạnh | Kiểm tra quy tắc thay thế và phạm vi áp dụng |
| **Deleted** | Bản ghi bị xóa vật lý hoặc không còn truy xuất trong nguồn | Điều tra nguồn thay thế, archive hoặc bằng chứng trước khi xử lý |

Cần phân biệt **ngừng dùng** với **xóa dữ liệu**. Một nhà cung cấp không còn giao dịch có thể bị block để ngăn PO mới, nhưng hóa đơn và thanh toán cũ vẫn phải truy xuất. Một cost center đóng từ ngày 01/07 có thể vẫn xuất hiện trên chi phí tháng 6. Một mã hàng thay thế có thể không tương đương hoàn toàn về quy cách, thuế, định giá hoặc đơn vị tính.

### 3.1. Mã cũ có thể vẫn hợp lệ cho giao dịch lịch sử

Nếu mã CC-110 có hiệu lực đến hết ngày 30/06/2026 và CC-130 bắt đầu từ ngày 01/07/2026, giao dịch phát sinh ngày 20/06 vẫn có thể hợp lệ với CC-110. Không được đổi tất cả giao dịch CC-110 sang CC-130 chỉ vì tại thời điểm migration CC-110 đã inactive.

Cần xét tối thiểu:

- Ngày nghiệp vụ của giao dịch.
- Ngày ghi nhận vào hệ thống.
- Ngày bắt đầu/kết thúc hiệu lực của mã.
- Loại giao dịch và quy tắc chuyển tiếp.
- Mục đích sử dụng: lịch sử, số dư, giao dịch mở hay giao dịch mới.

## 4. Nguyên tắc xử lý dữ liệu trước khi sửa

Một quy trình làm sạch tốt cần tuân thủ các nguyên tắc sau:

1. **Giữ nguyên dữ liệu nguồn:** lưu snapshot hoặc bản trích xuất ban đầu, không sửa đè file nguồn.
2. **Xác định nguyên nhân trước khi sửa:** phân biệt mã hết hiệu lực, thiếu dữ liệu, sai mapping, lỗi thứ tự load và dữ liệu không áp dụng.
3. **Không suy đoán giá trị nghiệp vụ:** tên gần giống, địa chỉ tương tự hoặc mã có số gần nhau không đủ căn cứ để gộp.
4. **Dùng quy tắc có owner:** mỗi mapping hoặc giá trị bổ sung phải có chủ dữ liệu xác nhận.
5. **Giữ hiệu lực theo thời gian:** mapping và mã thay thế cần có ngày bắt đầu/kết thúc khi nghiệp vụ thay đổi.
6. **Không làm biến dạng lịch sử:** chứng từ đã ghi sổ phải giữ tham chiếu gốc trừ khi có điều chỉnh được duyệt.
7. **Quarantine thay vì nạp sai:** bản ghi chưa đủ căn cứ được cách ly để xử lý, không ép vào một mã mặc định.
8. **Có thể tái lập:** lưu rule version, source ID, target ID, người xử lý và bằng chứng.
9. **Đối soát trước và sau:** chứng minh số lượng, giá trị, quan hệ và trạng thái không bị mất hoặc nhân đôi.
10. **Phân quyền đúng:** người làm sạch không mặc nhiên có quyền quyết định thông tin pháp lý, tài chính hoặc quyền truy cập.

Một trường dữ liệu được điền đầy đủ nhưng sai vẫn là dữ liệu chất lượng kém. Tỷ lệ completeness cao không thể thay thế kiểm tra validity, accuracy, uniqueness và referential integrity.

## 5. Profiling để tìm mã ngừng dùng, dữ liệu thiếu và orphan reference

Trước khi chỉnh sửa, cần hiểu mức độ và phân bố của vấn đề. **Data profiling** là bước đo lường dữ liệu nguồn để phát hiện mẫu bất thường và xác định nơi cần điều tra.

### 5.1. Các phép kiểm tra profiling

| Phép kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Completeness | Trường bắt buộc có bị null/rỗng không? | PO line thiếu UoM |
| Validity | Giá trị có thuộc danh mục/quy tắc hợp lệ không? | Currency code không nằm trong danh mục chuẩn |
| Uniqueness | Có trùng khóa hoặc bản ghi nghi trùng không? | Hai vendor ID cùng mã số đăng ký đã xác minh |
| Referential integrity | Khóa tham chiếu có tồn tại và đúng phạm vi không? | Invoice.vendor_id không có vendor master |
| Timeliness | Dữ liệu có còn hiệu lực tại ngày nghiệp vụ không? | Cost center đã end-date trước ngày PO |
| Consistency | Các trường liên quan có mâu thuẫn không? | Quantity theo thùng nhưng price UoM theo chiếc mà thiếu conversion |
| Accuracy | Giá trị có khớp chứng từ hoặc nguồn có thẩm quyền không? | Tài khoản ngân hàng khác hồ sơ đã xác minh |
| Conformity | Định dạng có tuân theo chuẩn không? | Mã tiền tệ sai độ dài hoặc ngày không đúng định dạng |

### 5.2. Phân tích theo tỷ lệ và tác động

Không chỉ đếm số bản ghi lỗi. Cần phân loại theo:

- Số lượng bản ghi và tỷ lệ trên tổng nguồn.
- Giá trị tài chính hoặc số lượng hàng bị ảnh hưởng.
- Số pháp nhân, đơn vị, kho và quy trình liên quan.
- Có ảnh hưởng đến giao dịch đang mở hay không.
- Có ảnh hưởng đến posting, thu/chi, định giá hoặc thuế không.
- Có thể tự sửa theo rule đã duyệt hay cần người xác minh.
- Có ảnh hưởng đến cửa sổ cutover và thứ tự migration không.

Ví dụ 2.000 bản ghi thiếu mô tả phụ có thể ít rủi ro hơn một invoice trị giá lớn bị orphan vendor reference. Ưu tiên theo **mức độ ảnh hưởng và khả năng kiểm soát**, không chỉ theo số lượng issue.

### 5.3. Phân biệt null, chuỗi rỗng và giá trị giả

Các biểu diễn sau không nhất thiết có cùng ý nghĩa:

- NULL: không có giá trị được lưu.
- Chuỗi rỗng: trường có tồn tại nhưng không có nội dung.
- “N/A”: có thể là không áp dụng, nhưng cần quy ước rõ.
- “UNKNOWN”: chưa biết hoặc chưa xác minh.
- “0”: một giá trị số thực, không đồng nghĩa thiếu.
- “000000”: có thể là mã giả hoặc giá trị hợp lệ theo hệ thống cũ; phải kiểm tra.
- “-”: có thể là ký hiệu trình bày hoặc giá trị nguồn.

Không tự động chuyển tất cả các dạng này thành NULL hoặc một mã chung. Cần định nghĩa cách chuẩn hóa và giữ trạng thái nguồn khi cần.

## 6. Phân loại dữ liệu thiếu trước khi bổ sung

Dữ liệu thiếu cần được phân loại theo lý do và yêu cầu nghiệp vụ.

| Loại thiếu | Ý nghĩa | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Not captured** | Hệ thống cũ chưa từng thu thập | Một trường mới được thêm ở ERP đích | Tìm nguồn có thẩm quyền hoặc chấp nhận thiếu nếu policy cho phép |
| **Unknown** | Đã hỏi/đã tìm nhưng chưa xác định | Chưa biết ngày giao dự kiến | Gắn trạng thái chưa xác minh, không tự điền |
| **Not applicable** | Trường không áp dụng cho bản ghi | Serial number không áp dụng cho dịch vụ | Dùng trạng thái N/A có định nghĩa, không dùng chuỗi tùy ý |
| **Pending** | Đang chờ xác minh hoặc phê duyệt | Tài khoản ngân hàng nhà cung cấp chờ kiểm tra | Giữ trạng thái pending, không sử dụng cho giao dịch cần kiểm soát |
| **Withheld/restricted** | Có dữ liệu nhưng không được cung cấp cho phạm vi này | Thông tin cá nhân bị hạn chế | Tuân thủ quyền và mục đích sử dụng; không coi là dữ liệu lỗi |
| **Lost/corrupt** | Dữ liệu từng tồn tại nhưng bị mất/hỏng | File đính kèm không đọc được | Điều tra backup/archive, ghi issue và đánh giá tác động |

### 6.1. Quyết định trường nào bắt buộc

Một trường có thể:

- **Bắt buộc để tạo giao dịch:** thiếu thì không cho nạp hoặc không cho mở giao dịch.
- **Bắt buộc để hạch toán:** thiếu thì không được posting.
- **Bắt buộc theo loại hàng/pháp nhân:** chỉ một số phạm vi cần.
- **Bắt buộc để báo cáo:** có thể nạp giao dịch nhưng phải xử lý trước khi báo cáo.
- **Tùy chọn:** có thể để trống mà không ảnh hưởng mục tiêu migration.
- **Chỉ cần ở dữ liệu lịch sử:** có thể archive nếu không cần tái tạo trên hệ thống mới.

Ví dụ UoM và item ID có thể bắt buộc với PO line hàng hóa; mã thuế có thể bắt buộc theo loại giao dịch/pháp nhân; serial number chỉ bắt buộc cho nhóm hàng quản lý serial. Không nên áp dụng một bộ trường bắt buộc giống nhau cho mọi loại dữ liệu.

### 6.2. Không dùng giá trị mặc định để che dữ liệu thiếu

Các cách điền như “Other”, “999”, “Unknown vendor”, cost center mặc định hoặc ngày đầu tháng có thể làm bản ghi vượt qua validation nhưng tạo sai nghiệp vụ.

Chỉ dùng default khi:

- Có chính sách chính thức cho trường hợp đó.
- Giá trị mặc định có ý nghĩa rõ và không gây hiểu sai.
- Phạm vi sử dụng và owner được xác định.
- Báo cáo có thể phân biệt giá trị mặc định với giá trị thực.
- Có quy tắc thay thế khi dữ liệu thật được xác minh.

Nếu không đáp ứng, giữ bản ghi trong exception queue và yêu cầu bổ sung hoặc quyết định loại khỏi phạm vi migration.

## 7. Phát hiện và xử lý tham chiếu không tồn tại

### 7.1. Orphan reference là gì?

Một tham chiếu là orphan khi khóa ngoại hoặc quan hệ nghiệp vụ trỏ tới một bản ghi không thể tìm thấy trong tập dữ liệu đích hoặc không hợp lệ theo phạm vi/ngày hiệu lực.

Ví dụ:

- PO line tham chiếu ITEM-009 nhưng item master không có mã này.
- Invoice tham chiếu SUP-021 nhưng supplier master đã merge và mã cũ không có alias.
- Employee record tham chiếu department DEPT-07 đã bị xóa.
- Inventory balance tham chiếu warehouse WH-02 nhưng kho không thuộc pháp nhân tương ứng.
- Journal line tham chiếu GL account đã đóng trước ngày hạch toán.
- SO tham chiếu ship-to location không còn hiệu lực.

Orphan có thể do master bị thiếu, sai mã, dữ liệu cha-con không được trích xuất, mapping chưa hoàn tất hoặc dữ liệu được nạp sai thứ tự. Không phải mọi orphan đều là lỗi của người nhập giao dịch.

### 7.2. Phân loại nguyên nhân

| Nguyên nhân | Dấu hiệu | Cách điều tra |
| --- | --- | --- |
| Parent không được trích xuất | Nguồn có bản ghi nhưng file master không có | Kiểm tra extract scope và bộ lọc |
| Mã nguồn sai | Khóa tham chiếu không tồn tại cả trong nguồn | Tra chứng từ và hỏi Data Owner |
| Mã đã merge/retire | Có mã thay thế hoặc alias | Xác minh mapping và ngày hiệu lực |
| Sai thứ tự load | Parent sẽ được nạp ở batch sau | Kiểm tra dependency và load sequence |
| Sai phạm vi | Mã tồn tại nhưng thuộc pháp nhân/kho khác | Kiểm tra organizational scope |
| Khác định dạng | Leading zero, khoảng trắng, chữ hoa/thường | So sánh raw value và chuẩn hóa có kiểm soát |
| Mất đồng bộ | Event tạo parent đến sau event child | Kiểm tra timestamp, sequence và retry |
| Quan hệ không còn hợp lệ | Parent tồn tại nhưng end-date trước ngày nghiệp vụ | Kiểm tra valid time và transaction date |

### 7.3. Không tạo parent giả để hết orphan

Không nên tạo một vendor, item, cost center hoặc tài khoản GL giả chỉ để giao dịch được nạp. Bản ghi giả có thể làm sai báo cáo, công nợ, thuế, định giá và phân quyền. Nếu cần bản ghi tạm, phải có loại trạng thái riêng, owner, giới hạn sử dụng và quy trình thay thế được phê duyệt; không dùng bản ghi tạm để thực hiện giao dịch nhạy cảm nếu chưa có căn cứ.

### 7.4. Cách xử lý orphan theo thứ tự

1. Giữ nguyên khóa nguồn và ghi nhận bản ghi bị lỗi.
2. Kiểm tra parent có tồn tại ở nguồn nhưng bị bỏ khỏi extract hay không.
3. Kiểm tra mã có alias, merge record hoặc mã thay thế đã được phê duyệt.
4. Kiểm tra ngày hiệu lực và phạm vi pháp nhân/đơn vị.
5. Xác minh với Data Owner và chứng từ nguồn.
6. Tạo hoặc sửa mapping có version, người duyệt và lý do.
7. Nạp lại bản ghi trong batch kiểm soát.
8. Đối soát count, amount, quantity và quan hệ sau khi sửa.
9. Đóng issue khi có bằng chứng, không chỉ khi lỗi kỹ thuật biến mất.

## 8. Thiết kế mapping cho mã ngừng dùng

### 8.1. Một-một (one-to-one)

Một mã nguồn tương ứng duy nhất với một mã đích.

Ví dụ vendor V-001 của hệ thống cũ được xác minh là cùng đối tượng với supplier SUP-100 trong ERP mới. Mapping cần lưu mã nguồn, mã đích, phạm vi, ngày hiệu lực, phương pháp match và người xác nhận.

### 8.2. Nhiều-một (many-to-one)

Nhiều mã nguồn được hợp nhất vào một mã đích.

Ví dụ hai mã khách hàng C-01 và C-02 đã được xác minh là cùng một khách hàng pháp lý, và Data Owner phê duyệt merge vào CUST-100. Cần giữ alias cho cả hai mã nguồn và kiểm tra giao dịch lịch sử, số dư, hợp đồng và địa chỉ trước khi gộp.

Không gộp chỉ vì hai bản ghi có tên gần giống. Hai chi nhánh, hai pháp nhân hoặc hai địa điểm thanh toán có thể là các đối tượng khác nhau dù tên thương mại tương tự.

### 8.3. Một-nhiều (one-to-many)

Một mã nguồn được phân tách thành nhiều mã đích.

Ví dụ cost center CC-200 tách thành CC-210 và CC-220. Không thể map mọi giao dịch CC-200 sang cả hai mã mới hoặc chia đều nếu không có quy tắc. Cần driver như danh sách nhân viên, dòng hàng, dự án, tài sản hoặc tỷ lệ phân bổ được chủ nghiệp vụ phê duyệt.

Nếu không đủ dữ liệu để phân loại giao dịch lịch sử, giữ mã cũ trong archive hoặc dùng mapping báo cáo tổng hợp có chú thích. Không tự gán ngẫu nhiên vào một đơn vị mới.

### 8.4. Không có mapping (no mapping)

Có những mã không còn đối tượng tương đương trong hệ thống mới:

- Một nhóm hàng không còn được kinh doanh.
- Một tài khoản cũ đã đóng và không được thay thế trực tiếp.
- Một cost center lịch sử chỉ phục vụ báo cáo cũ.
- Một mã trạng thái riêng của hệ thống cũ không còn trong mô hình mới.

Quyết định có thể là archive, loại khỏi phạm vi, giữ external reference, chuyển sang trạng thái lịch sử hoặc yêu cầu nghiệp vụ xác minh. Không được ép mọi mã nguồn phải có mã đích nếu không tồn tại đối tượng tương đương.

### 8.5. Bảng mapping tối thiểu

| Trường | Mục đích |
| --- | --- |
| source_system | Hệ thống nguồn |
| source_object_type | Loại đối tượng |
| source_id | Mã/ID gốc |
| source_status | Trạng thái mã ở nguồn |
| target_system | Hệ thống đích |
| target_id | Mã/ID đích |
| mapping_type | 1:1, N:1, 1:N, alias, archive, no mapping |
| valid_from / valid_to | Hiệu lực nghiệp vụ |
| match_rule | Căn cứ mapping |
| confidence/status | Trạng thái xác minh |
| owner/approver | Người chịu trách nhiệm và phê duyệt |
| evidence_reference | Chứng từ/căn cứ |
| mapping_version | Phiên bản quy tắc |
| created_at / approved_at | Dấu thời gian |
| exception_reason | Lý do chưa mapping hoặc ngoại lệ |

Một mapping không có source system, ngày hiệu lực và owner thường khó kiểm toán. Cần giữ cả raw ID và normalized ID; không ghi đè mất mã nguồn.

## 9. Xử lý mã cũ theo loại dữ liệu ERP

### 9.1. Nhà cung cấp và khách hàng

Khi mã đối tác ngừng dùng:

- Xác định mã bị block, merge, đổi mã hay chấm dứt quan hệ.
- Kiểm tra mã số pháp lý/định danh, địa chỉ, tài khoản thanh toán và pháp nhân.
- Giữ lịch sử hóa đơn, thanh toán, hợp đồng và tranh chấp theo mã gốc.
- Chuyển open AR/AP theo đối tác đích chỉ khi đã xác minh quan hệ và quyền sở hữu.
- Không gộp hai đối tác chỉ dựa trên tên hoặc số điện thoại.
- Nếu đối tác được hợp nhất, lưu alias và bảng liên kết chứng từ cũ.

Tài khoản ngân hàng, thông tin pháp lý và điều khoản thanh toán cần xác minh độc lập theo chính sách. Không tự chọn bản ghi mới nhất làm dữ liệu chuẩn nếu chưa xác minh.

### 9.2. Hàng hóa và đơn vị tính

Mã hàng cũ có thể bị thay bằng mã mới, nhưng sản phẩm có thể khác quy cách, phiên bản, chất lượng hoặc quy định quản lý. Cần kiểm tra:

- Mã hàng và mô tả kỹ thuật.
- Base UoM, purchase UoM, sales UoM và hệ số quy đổi.
- Lô/serial, hạn sử dụng và trạng thái chất lượng.
- Thuế, nhóm hàng, tài khoản định khoản và phương pháp định giá.
- BOM, routing, hợp đồng và PO/SO đang mở.

Nếu mã mới không tương đương hoàn toàn, không map tự động cho giao dịch mở. Cần quyết định giữ mã cũ cho đến khi hoàn tất, chuyển dòng hàng bằng change order hoặc xử lý theo quy trình thay thế sản phẩm.

### 9.3. Tổ chức và cost center

Mã tổ chức đã end-date vẫn có thể hợp lệ cho giao dịch trước ngày đóng. Cần phân biệt:

- Giao dịch lịch sử: giữ mã tại thời điểm phát sinh.
- Giao dịch mới: dùng mã mới từ ngày hiệu lực.
- Giao dịch mở: xác định owner, ngân sách và cách chuyển tiếp.
- Báo cáo quản trị: có thể dùng hierarchy version mới để quy đổi, nhưng phải giữ góc nhìn lịch sử.

### 9.4. Tài khoản kế toán và mã thuế

Tài khoản GL cũ có thể được gộp hoặc thay thế trong chart of accounts mới. Mapping phải do Finance/Controller phê duyệt, có kiểm tra bản chất tài khoản, chiều báo cáo, tiền tệ và yêu cầu statutory. Không map chỉ dựa vào tên mô tả.

Mã thuế hoặc tax code cần xác minh theo pháp nhân, loại giao dịch, ngày hiệu lực và quy định áp dụng. Nếu mã cũ không còn hiệu lực, không tự map sang mã hiện tại cho chứng từ lịch sử nếu việc đó làm thay đổi cách diễn giải thuế của kỳ cũ.

## 10. Quy tắc xử lý dữ liệu thiếu theo mức độ trọng yếu

### 10.1. Phân loại mức độ

Có thể dùng ba mức:

- **Critical:** thiếu làm sai quyền sở hữu, số tiền, hạch toán, thuế, thanh toán, tồn kho hoặc kiểm soát. Phải chặn hoặc có quyết định chính thức trước khi nạp.
- **Major:** ảnh hưởng quy trình hoặc báo cáo quan trọng nhưng có thể xử lý theo một phương án tạm thời được phê duyệt và có owner.
- **Minor:** trường mô tả hoặc thông tin phụ không ảnh hưởng nghiệp vụ chính; có thể chấp nhận thiếu nếu policy cho phép.

Ví dụ:

| Trường thiếu | Mức tham khảo | Cách xử lý |
| --- | --- | --- |
| Vendor ID của open AP | Critical | Không nạp vào AP mở cho tới khi xác minh |
| Currency của số dư ngoại tệ | Critical | Chặn; không tự suy đoán |
| UoM của PO line hàng hóa | Critical | Xác minh chứng từ/Item Master |
| Cost center của chi phí cần phân bổ | Major/Critical tùy quy trình | Xác minh owner và quy tắc phân bổ |
| Mô tả bổ sung của item | Minor nếu không dùng cho kiểm soát | Có thể giữ trống theo policy |
| Email liên hệ phụ | Minor nếu không bắt buộc | Để trống, không tự tạo |
| Tax code | Critical khi giao dịch cần tính/khai thuế | Finance xác minh trước posting |

Mức độ phụ thuộc loại giao dịch, pháp nhân và quy định. Bảng chỉ là hướng dẫn phân loại, không thay thế đánh giá của chủ dữ liệu.

### 10.2. Quy trình bổ sung dữ liệu

1. Tạo issue với bản ghi, trường thiếu và nguồn trích xuất.
2. Xác định owner của thuộc tính.
3. Tìm nguồn có thẩm quyền hoặc chứng từ gốc.
4. Gửi yêu cầu xác minh nếu cần.
5. Owner xác nhận giá trị và ngày hiệu lực.
6. Data Steward cập nhật staging/cleansing layer theo rule.
7. Reviewer kiểm tra các trường trọng yếu.
8. Nạp lại batch hoặc bản ghi theo quy trình.
9. Đối soát và đóng issue bằng bằng chứng.

Không để người làm migration tự điền giá trị pháp lý hoặc tài chính chỉ dựa trên phán đoán. Nếu không thể bổ sung trước cutover, phải có quyết định loại bản ghi, archive, giữ trên hệ thống cũ hoặc phương án xử lý có giới hạn.

## 11. Làm sạch theo pipeline có kiểm soát

Nên tách dữ liệu nguồn, dữ liệu đã chuẩn hóa và dữ liệu đích để có thể tái lập và kiểm tra.

### 11.1. Các lớp dữ liệu

1. **Raw/source layer:** bản trích xuất nguyên trạng, có source system, extract time và checksum/manifest nếu phù hợp.
2. **Profiling/staging layer:** dữ liệu được phân tích, chuẩn hóa định dạng và gắn issue.
3. **Cleansed layer:** dữ liệu đã xử lý theo rule có version và owner.
4. **Mapping layer:** quan hệ source ID–target ID, alias, hiệu lực và bằng chứng.
5. **Target load layer:** dữ liệu sẵn sàng nạp theo schema ERP đích.
6. **Reject/quarantine layer:** bản ghi chưa đủ căn cứ, lỗi validation hoặc orphan chưa giải quyết.
7. **Reconciliation layer:** báo cáo count, amount, quantity, status và referential integrity.

### 11.2. Sơ đồ pipeline

~~~~mermaid
flowchart TD
    A["Extract từ hệ thống nguồn"] --> B["Raw layer: giữ nguyên bản gốc"]
    B --> C["Profiling: completeness, validity, duplicates, references"]
    C --> D["Phân loại issue và mức độ"]
    D --> E["Cleansing rules + mapping đã duyệt"]
    E --> F{"Validation đạt?"}
    F -->|Không| G["Quarantine / Exception queue"]
    G --> H["Data Owner xác minh và phê duyệt"]
    H --> E
    F -->|Có| I["Target staging"]
    I --> J["Load thử / Load đích"]
    J --> K["Reconciliation và sign-off"]
~~~~

Không chỉnh sửa trực tiếp raw layer. Mỗi lần chạy cleansing nên có version rule và batch ID để so sánh kết quả giữa các lần mock migration.

### 11.3. Idempotency và chạy lại

Cùng một batch với cùng input, mapping version và rule version nên tạo kết quả có thể tái lập. Nếu chạy lại do lỗi kỹ thuật, không được tạo duplicate target record hoặc nhân đôi số dư.

Cần có:

- Batch ID và source extract ID.
- Business key và source ID.
- Rule/mapping version.
- Trạng thái từng bản ghi.
- Số lần retry và lỗi cuối.
- Cơ chế upsert/duplicate detection được phê duyệt.
- Log số lượng đã nạp, bỏ qua, cách ly và cập nhật.

## 12. Xử lý exception và quản trị quyết định mapping

### 12.1. Exception register

Mỗi issue nên có:

| Trường | Nội dung |
| --- | --- |
| issue_id | Mã issue duy nhất |
| source_system / batch_id | Nguồn và batch |
| source_record_id | Bản ghi bị ảnh hưởng |
| object_type | Vendor, item, PO line, GL account... |
| issue_type | Retired code, missing field, orphan, duplicate, invalid value |
| severity | Critical, Major, Minor |
| business_impact | Ảnh hưởng tài chính, vận hành, báo cáo, kiểm soát |
| proposed_action | Mapping, bổ sung, archive, reject, hold |
| data_owner | Người chịu trách nhiệm |
| approver | Người phê duyệt quyết định |
| evidence | Chứng từ hoặc nguồn xác minh |
| due_date / status | Hạn và trạng thái xử lý |
| resolution_version | Phiên bản rule/mapping sau xử lý |

### 12.2. Trạng thái exception

- OPEN: mới phát hiện.
- INVESTIGATING: đang tìm nguyên nhân.
- WAITING_OWNER: chờ Data Owner xác minh.
- APPROVED_FOR_MAPPING: đã có quyết định mapping.
- APPROVED_TO_EXCLUDE: được phép loại khỏi migration trong phạm vi đã nêu.
- RESOLVED: đã xử lý và kiểm tra lại.
- REJECTED: đề xuất xử lý không được chấp nhận.
- DEFERRED: được phép để lại theo quyết định và có kế hoạch sau cutover.

Không đóng issue chỉ vì bản ghi đã qua validation kỹ thuật. Phải xác nhận quyết định nghiệp vụ, mapping đúng và tác động đã được đối soát.

### 12.3. Phân tách nhiệm vụ

Người đề xuất mapping không nên tự phê duyệt mapping trọng yếu nếu chính sách yêu cầu kiểm soát độc lập. Ví dụ Data Steward đề xuất gộp hai vendor, Procurement/Data Owner xác minh quan hệ, Finance xác nhận ảnh hưởng công nợ và người có thẩm quyền phê duyệt. IT có thể triển khai mapping nhưng không tự quyết định hai đối tác là một.

## 13. Ví dụ xuyên suốt: làm sạch mã nhà cung cấp và PO line

*Tình huống giả định:* doanh nghiệp chuẩn bị nạp dữ liệu mua hàng từ ERP cũ sang ERP mới.

Dữ liệu nguồn:

- Vendor V-001: trạng thái inactive, có hóa đơn lịch sử và một AP open item.
- Vendor V-002: tên gần giống V-001, nhưng chưa xác minh cùng pháp nhân.
- Vendor V-003: đã được xác nhận merge vào supplier SUP-100.
- PO-100 line 1 tham chiếu item MAT-008; item master cho biết MAT-008 đã superseded bởi ITEM-008 từ ngày 01/06.
- PO-101 line 1 thiếu UoM.
- PO-102 line 1 tham chiếu warehouse WH-09; kho này không có trong extract master.
- Cost center CC-110 end-date ngày 30/06; một chứng từ phát sinh ngày 20/06 và một chứng từ phát sinh ngày 05/07 vẫn đang tham chiếu CC-110.

### 13.1. Phân loại và quyết định

| Bản ghi | Vấn đề | Điều tra/ quyết định |
| --- | --- | --- |
| V-001 | Vendor inactive | Giữ cho lịch sử; kiểm tra AP open item và quyết định có tiếp tục dùng mã cũ hay chuyển theo quy trình |
| V-002 | Tên gần giống V-001 | Không merge khi chưa xác minh pháp nhân/định danh và quan hệ |
| V-003 | Đã merge vào SUP-100 | Tạo alias/mapping V-003 → SUP-100, giữ source reference |
| PO-100 | Item MAT-008 đã superseded | Kiểm tra ngày PO, tính tương đương và trạng thái giao hàng; không tự đổi nếu khác quy cách |
| PO-101 | Thiếu UoM | Chặn line, xác minh PO gốc/đơn giá và Item Master; không đoán đơn vị |
| PO-102 | Orphan warehouse WH-09 | Kiểm tra extract scope, mã kho, pháp nhân và alias; không tạo kho giả |
| Chứng từ 20/06 | CC-110 đã có ngày kết thúc tương lai | Có thể hợp lệ theo ngày nghiệp vụ; giữ lịch sử |
| Chứng từ 05/07 | CC-110 đã hết hiệu lực | Xác minh giao dịch đến trễ hay mã nguồn chưa cập nhật; áp dụng mapping theo policy |

### 13.2. Quyết định không giống nhau cho mọi bản ghi

- V-001 inactive không đồng nghĩa phải xóa hoặc đổi vendor trên mọi hóa đơn.
- V-002 chưa đủ căn cứ để gộp dù tên gần giống.
- V-003 có xác nhận merge thì có thể map vào SUP-100 nhưng phải giữ alias.
- MAT-008 có mã thay thế nhưng PO-100 cần kiểm tra liệu hàng mới có tương đương và có thể thực hiện phần còn mở không.
- PO-101 thiếu UoM là lỗi trọng yếu vì không tính được số lượng/giá trị đúng.
- WH-09 có thể bị bỏ khỏi extract do bộ lọc; phải điều tra trước khi kết luận kho không tồn tại.
- CC-110 trên chứng từ ngày 20/06 khác với chứng từ ngày 05/07; phải xét hiệu lực và ngày nghiệp vụ.

## 14. Đối soát sau cleansing và mapping

Một batch có thể chạy thành công nhưng vẫn sai về nghiệp vụ. Cần đối soát nhiều chiều.

### 14.1. Các kiểm tra chính

| Kiểm tra | Cách xác nhận |
| --- | --- |
| Record count | Số nguồn = số nạp + số cách ly + số loại trừ có phê duyệt (sau khi định nghĩa phạm vi) |
| Mapping coverage | Tỷ lệ mã cần mapping có target/decision hợp lệ |
| Duplicate control | Không tạo trùng business key hoặc target master |
| Referential integrity | Không còn orphan trọng yếu trong batch được nạp |
| Value reconciliation | Tổng giá trị theo tiền tệ/tài khoản/đối tác trước và sau |
| Quantity reconciliation | Số lượng theo item/kho/lô/vị trí |
| Status reconciliation | Trạng thái active/open/closed/blocked được chuyển đúng |
| Temporal validity | Mã được sử dụng phù hợp ngày nghiệp vụ |
| Source traceability | Mỗi bản ghi đích có source reference hoặc quyết định ngoại lệ |
| Exception closure | Issue trọng yếu đã có owner, quyết định và bằng chứng |

### 14.2. Công thức kiểm soát phạm vi

Có thể dùng phương trình kiểm soát:

~~~~text
Source records in scope
= Successfully loaded
+ Quarantined for resolution
+ Approved exclusions
+ Rejected with documented reason
~~~~

Phương trình này phải áp dụng cho cùng một phạm vi, cùng batch và cùng business key. Nếu một source record được split thành nhiều target records, cần reconciliation theo quan hệ mapping thay vì so count đơn giản.

### 14.3. Đối soát theo giá trị và số lượng

Với dữ liệu tài chính, đối chiếu theo pháp nhân, tài khoản, tiền tệ và kỳ. Với tồn kho, đối chiếu theo item, kho, vị trí, lô, trạng thái và UoM. Với open item, đối chiếu số gốc, đã thanh toán/đã thực hiện và số còn lại.

Không dùng một tổng toàn doanh nghiệp để kết luận đạt nếu chênh lệch giữa các tài khoản hoặc kho có thể bù trừ lẫn nhau.

## 15. Kiểm thử SIT/UAT cho dữ liệu đã làm sạch

### 15.1. Test case tham chiếu

| Test ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| CLN-01 | Mã vendor inactive có invoice lịch sử | Giữ lịch sử và không cho tạo giao dịch mới trái policy |
| CLN-02 | Vendor đã merge có mapping/alias được duyệt | Giao dịch được liên kết đúng target và vẫn truy được source ID |
| CLN-03 | Hai vendor tên gần giống nhưng chưa xác minh | Không tự merge; đưa vào exception |
| CLN-04 | Item code superseded trước ngày PO | Áp dụng mapping theo ngày hiệu lực và tính tương đương |
| CLN-05 | PO line thiếu UoM | Bị chặn/cách ly, không tự điền default |
| CLN-06 | PO tham chiếu warehouse không có trong extract | Kiểm tra parent/extract scope; không tạo kho giả |
| CLN-07 | Giao dịch trước end-date dùng mã cũ | Được chấp nhận theo hiệu lực lịch sử |
| CLN-08 | Giao dịch mới sau end-date dùng mã cũ | Bị chặn hoặc chuyển mapping theo policy |
| CLN-09 | Cost center one-to-many chưa có driver | Không tự chia đều; chờ owner xác nhận |
| CLN-10 | Mapping many-to-one đã được phê duyệt | Giữ alias và không nhân đôi số dư |
| CLN-11 | Batch chạy lại cùng source ID | Không tạo duplicate target |
| CLN-12 | Orphan do parent được load ở batch sau | Chỉ nạp sau khi dependency hợp lệ; không đóng issue sớm |
| CLN-13 | Parent tồn tại nhưng sai pháp nhân | Referential validation từ chối |
| CLN-14 | Giá trị N/A ở trường không áp dụng | Được xử lý theo quy ước, không bị nhầm với missing |
| CLN-15 | Mapping có ngày hiệu lực không bao phủ ngày chứng từ | Chặn hoặc đưa vào exception |
| CLN-16 | Record bị loại khỏi migration | Có lý do, owner phê duyệt và đường tra cứu nếu cần |

### 15.2. Phân biệt SIT và UAT

- **SIT:** kiểm tra pipeline, schema, mapping, lookup, dependency, duplicate handling, retry và referential integrity giữa các hệ thống.
- **UAT:** Data Owner và người dùng xác nhận đối tượng đích có đúng ý nghĩa nghiệp vụ, giao dịch tiếp tục được và lịch sử truy xuất được.
- **Finance sign-off:** xác nhận tài khoản, số dư, open AR/AP, thuế và mapping tài chính.
- **Operations sign-off:** xác nhận item, UoM, kho, lô/serial và giao dịch đang mở.
- **Security/Compliance:** xác nhận dữ liệu nhạy cảm, quyền và audit theo phạm vi.

### 15.3. Bằng chứng cần lưu

Mỗi test cần có source record ID, target ID, batch ID, mapping/rule version, ngày nghiệp vụ, giá trị trước/sau, issue ID, kết quả, log và người xác nhận. Với bản ghi bị loại, cần lưu lý do và quyết định của owner; không xóa khỏi báo cáo đối soát.

## 16. Chỉ số chất lượng và ưu tiên xử lý

| Chỉ số | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| Missing critical field rate | Bản ghi thiếu trường trọng yếu / tổng bản ghi trong phạm vi | Khả năng sẵn sàng migration |
| Retired code usage rate | Giao dịch mới dùng mã hết hiệu lực / tổng giao dịch mới | Mức tuân thủ danh mục |
| Orphan reference rate | Bản ghi có tham chiếu không tồn tại / tổng bản ghi | Tính toàn vẹn tham chiếu |
| Mapping coverage | Mã cần mapping đã có quyết định hợp lệ / tổng mã cần mapping | Độ hoàn chỉnh mapping |
| Mapping exception age | Tuổi issue chưa xử lý | Rủi ro tồn đọng |
| Duplicate rate | Bản ghi trùng theo business key | Rủi ro gộp/nạp lặp |
| Rejected record rate | Bản ghi bị từ chối hoặc loại có kiểm soát | Chất lượng nguồn và phạm vi |
| Reconciliation variance | Chênh lệch giá trị/số lượng sau nạp | Mức độ đúng đắn |
| Traceability coverage | Bản ghi có source reference và mapping version / tổng bản ghi đích | Khả năng kiểm toán |

Nên theo dõi xu hướng qua các lần mock migration. Một tỷ lệ orphan giảm từ 4% xuống 0,2% có ý nghĩa hơn một con số đơn lẻ, nhưng vẫn phải xem 0,2% còn lại có chứa bản ghi trọng yếu hay không.

### 16.1. Ưu tiên theo rủi ro

Một cách phân loại tham khảo:

- **P1 – chặn cutover:** sai tài khoản, đối tác, tiền tệ, UoM, quyền sở hữu, thuế, số dư hoặc giao dịch mở trọng yếu.
- **P2 – cần owner quyết định:** dữ liệu quan trọng nhưng có thể archive hoặc xử lý bằng phương án được phê duyệt.
- **P3 – có thể chấp nhận:** trường mô tả phụ hoặc dữ liệu không dùng cho giao dịch, có policy cho phép thiếu.
- **P4 – chỉ lưu tham chiếu:** bản ghi lịch sử ngoài phạm vi vận hành mới nhưng cần giữ để tra cứu.

Không hạ mức ưu tiên chỉ để đạt tỷ lệ pass migration. Mỗi ngoại lệ phải có owner và căn cứ.

## 17. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách xử lý đúng |
| --- | --- | --- |
| Thay mọi mã inactive bằng mã active hiện tại | Làm sai lịch sử và giao dịch mở | Mapping theo ngày hiệu lực và loại giao dịch |
| Merge bản ghi chỉ dựa trên tên | Gộp nhầm pháp nhân/đối tượng | Match theo định danh có thẩm quyền và owner sign-off |
| Điền UNKNOWN hoặc 0 cho mọi trường thiếu | Che lỗi và tạo sai nghĩa | Phân loại missing, N/A, pending, unknown |
| Tạo parent giả để hết orphan | Gây sai báo cáo và kiểm soát | Điều tra nguyên nhân, quarantine và xác minh |
| Bỏ qua orphan nhỏ về số lượng | Có thể mất một giao dịch trọng yếu | Ưu tiên theo giá trị và tác động |
| Xóa mã cũ sau khi mapping | Mất khả năng truy vết | Giữ source ID, alias và mapping history |
| Sửa raw source trực tiếp | Không tái lập được kết quả | Giữ raw layer, sửa ở cleansing layer |
| Dùng một mapping không có ngày hiệu lực | Giao dịch lịch sử bị đổi nghĩa | Effective dating và versioning |
| Chạy lại batch không idempotent | Duplicate master/giao dịch | Batch ID, source key và upsert có kiểm soát |
| Đóng exception khi chỉ hết lỗi kỹ thuật | Quyết định nghiệp vụ chưa được xác nhận | Owner sign-off và reconciliation |

## 18. Bài tập thực hành

### Đề bài

Một doanh nghiệp chuẩn bị migration dữ liệu mua hàng và kho từ hệ thống cũ sang ERP mới. Trong batch thử, nhóm phát hiện:

1. Vendor V-001 đã inactive từ ngày 01/01/2026 nhưng còn một hóa đơn AP mở.
2. Vendor V-002 có tên gần giống V-001; chưa có xác nhận cùng pháp nhân.
3. Vendor V-003 đã được Procurement xác nhận merge vào supplier SUP-100 từ ngày 01/04/2026.
4. PO-100 được tạo ngày 15/05/2026, tham chiếu item MAT-008; mã này được superseded bởi ITEM-008 từ ngày 01/06/2026.
5. PO-101 có số lượng 20 nhưng thiếu UoM và thiếu đơn vị của đơn giá.
6. PO-102 tham chiếu warehouse WH-09; warehouse master extract không có WH-09.
7. Cost center CC-110 hết hiệu lực ngày 30/06/2026; chứng từ A phát sinh ngày 20/06 và chứng từ B phát sinh ngày 05/07 vẫn dùng mã này.
8. Hai bản ghi khách hàng có cùng tên hiển thị nhưng khác mã số định danh và địa chỉ pháp lý.

**Yêu cầu:**

1. Phân loại từng vấn đề thành retired/deprecated code, missing data, orphan reference, duplicate candidate hoặc vấn đề hiệu lực.
2. Quyết định bản ghi nào có thể tự động mapping theo rule đã duyệt, bản ghi nào phải quarantine và ai cần xác nhận.
3. Thiết kế mapping cho V-003 → SUP-100, item MAT-008 → ITEM-008 và CC-110 theo ngày hiệu lực.
4. Nêu cách xử lý AP open item của V-001 và PO-101 thiếu UoM.
5. Đề xuất cách điều tra WH-09 trước khi kết luận kho không tồn tại.
6. Nêu cách giữ lịch sử cho chứng từ A và xử lý chứng từ B.
7. Viết ít nhất sáu test case SIT/UAT và các phép đối soát sau khi nạp.
8. Đề xuất tiêu chí go/no-go cho các issue còn mở.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- V-001: mã inactive không đồng nghĩa xóa; AP open item cần được xử lý theo chính sách đối tác và xác minh khả năng tiếp tục thanh toán. Không tự đổi vendor chỉ vì inactive.
- V-002: chưa đủ căn cứ merge; giữ riêng và yêu cầu Procurement/Data Owner xác minh.
- V-003: có quyết định merge; tạo alias/mapping V-003 → SUP-100, giữ source reference và kiểm tra công nợ/giao dịch mở.
- MAT-008: xét ngày nghiệp vụ 15/05 trước ngày superseded 01/06; không tự thay mã nếu PO đã cam kết hoặc sản phẩm không tương đương. Kiểm tra giao hàng và quyết định xử lý phần mở.
- PO-101: thiếu UoM và price UoM là lỗi trọng yếu; chặn/quarantine và xác minh PO gốc, không đoán.
- WH-09: kiểm tra bộ lọc extract, mã alias, pháp nhân, kho bị đóng và dependency load; không tạo kho giả.
- CC-110: chứng từ A ngày 20/06 có thể hợp lệ theo thời gian hiệu lực; chứng từ B ngày 05/07 cần điều tra giao dịch đến trễ, mã nguồn chưa cập nhật hoặc lỗi nghiệp vụ. Áp dụng mapping theo ngày và policy.
- Hai khách hàng cùng tên nhưng khác định danh pháp lý: không merge chỉ dựa trên tên.
- Test: mã inactive dùng cho giao dịch mới; alias đã duyệt; mapping một-nhiều thiếu driver; UoM thiếu; orphan do extract thiếu parent; giao dịch trước/sau end-date; batch chạy lại; record bị quarantine.
- Đối soát: count, value, quantity, mapping coverage, open AP, tồn theo kho và source traceability.
- No-go: thiếu vendor cho open AP, UoM không xác minh được cho PO mở, kho/đơn vị trọng yếu chưa xác định hoặc sai lệch tài chính chưa có owner/biện pháp được duyệt.

</details>

## 19. Bộ hồ sơ bàn giao và checklist

### 19.1. Hồ sơ cần bàn giao

1. Data profiling report theo miền và batch.
2. Danh sách mã active, blocked, inactive, deprecated, merged và end-dated.
3. Missing data register với loại thiếu, mức độ, owner và quyết định.
4. Orphan reference report và phân tích nguyên nhân.
5. Mapping table có source/target ID, hiệu lực, loại mapping, version và evidence.
6. Exception register và phê duyệt loại trừ/hoãn xử lý.
7. Cleansing rules và lịch sử phiên bản.
8. Raw/staging/cleansed/target batch manifest.
9. Reconciliation report về count, amount, quantity, status và reference.
10. SIT/UAT test result và sign-off.
11. Danh sách sai lệch còn mở, owner và thời hạn.
12. Runbook xử lý dữ liệu sau cutover và quy trình cập nhật mapping.

### 19.2. Checklist phê duyệt dữ liệu

- [ ] Raw source được lưu nguyên trạng và có batch/source reference.
- [ ] Mã ngừng dùng được phân loại đúng trạng thái và ngày hiệu lực.
- [ ] Mã lịch sử không bị đổi sang mã hiện tại nếu không có căn cứ.
- [ ] Missing data được phân loại unknown, N/A, pending, not captured hoặc lost/corrupt.
- [ ] Trường trọng yếu thiếu giá trị được chặn hoặc có quyết định được phê duyệt.
- [ ] Không dùng default giả để làm bản ghi vượt validation.
- [ ] Orphan reference đã được điều tra theo parent, scope, thời gian và thứ tự load.
- [ ] Mapping 1:1, N:1, 1:N và no mapping có rule/owner/evidence rõ.
- [ ] Alias và source ID được giữ để truy vết.
- [ ] Giao dịch đã ghi sổ và giao dịch mở được xử lý theo quy tắc riêng.
- [ ] Cleansing/mapping có version và chạy lại không tạo duplicate.
- [ ] Exception có owner, severity, SLA và trạng thái.
- [ ] Đối soát count, value, quantity, status và referential integrity đạt.
- [ ] SIT/UAT bao phủ mã retired, missing, orphan và ngày hiệu lực.
- [ ] Data Owner, Finance, Procurement, Operations và IT ký xác nhận theo phạm vi.

**Điểm cần ghi nhớ:** mã ngừng dùng cần được xử lý theo trạng thái và ngày hiệu lực; dữ liệu thiếu cần được hiểu đúng nguyên nhân; tham chiếu không tồn tại cần được điều tra trước khi tạo mapping hoặc nạp lại. Khi giữ nguyên dữ liệu nguồn, có owner cho từng quyết định, dùng mapping có hiệu lực và cách ly bản ghi chưa đủ căn cứ, dự án có thể làm sạch dữ liệu ERP mà vẫn bảo toàn lịch sử, tính toàn vẹn và khả năng kiểm toán.

