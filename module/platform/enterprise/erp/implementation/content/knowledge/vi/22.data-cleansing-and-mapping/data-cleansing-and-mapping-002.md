# Chuẩn hóa mã, tên, địa chỉ và thuộc tính phân loại

## 1. Mục tiêu và bối cảnh trong triển khai ERP

Khi triển khai ERP, dữ liệu từ các hệ thống cũ thường được hình thành qua nhiều năm, nhiều phòng ban và nhiều cách nhập liệu. Cùng một nhà cung cấp có thể xuất hiện dưới tên viết tắt ở hệ thống mua hàng, tên pháp lý ở kế toán và tên giao dịch ở kho. Một vật tư có thể có nhiều mã nội bộ, đơn vị tính hoặc cách mô tả. Địa chỉ có thể thiếu phường/xã, viết tắt không thống nhất hoặc dùng địa danh theo các mốc hành chính khác nhau. Thuộc tính phân loại có thể được nhập bằng văn bản tự do thay vì danh mục chuẩn.

Nếu chuyển nguyên trạng những khác biệt này vào ERP, doanh nghiệp dễ tạo bản ghi trùng, sai đối tượng giao dịch, sai thuế hoặc đơn vị tính, lỗi tích hợp và báo cáo không thể tổng hợp. **Chuẩn hóa dữ liệu (data standardization)** là quá trình đưa cách biểu diễn dữ liệu về quy tắc thống nhất; **làm sạch dữ liệu (data cleansing)** phát hiện và xử lý dữ liệu sai, thiếu, trùng, lỗi thời hoặc không nhất quán; **mapping dữ liệu (data mapping)** xác định cách chuyển giá trị và cấu trúc từ nguồn sang mô hình đích mà vẫn bảo toàn ý nghĩa nghiệp vụ.

Bài học thuộc chương **Làm sạch và mapping** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, chuẩn hóa mã, tên, địa chỉ và thuộc tính phân loại cần gắn với data owner, master data governance, system of record, quy trình migration, phân quyền, tích hợp và đối soát sau go-live.

Sau bài học, người học có thể:

- Phân biệt profiling, cleansing, standardization, enrichment, matching và mapping.
- Xây dựng chuẩn mã và định danh ổn định cho customer, supplier, material, location và các domain khác.
- Chuẩn hóa tên pháp lý, tên giao dịch, tên cá nhân, địa chỉ và thuộc tính phân loại mà vẫn giữ dữ liệu gốc.
- Thiết kế quy tắc xử lý viết tắt, dấu tiếng Việt, ký tự, khoảng trắng, đơn vị, mã vùng và giá trị thiếu.
- Phát hiện bản ghi trùng bằng exact match, rule-based matching và fuzzy matching có kiểm soát.
- Xây dựng crosswalk/source-to-target mapping, quản lý quan hệ một-một, nhiều-một và một-nhiều.
- Thiết lập validation, exception handling, lineage, version, kiểm thử và tiêu chí nghiệm thu dữ liệu.

**Lưu ý:** các ví dụ tên, mã và địa chỉ trong bài là dữ liệu giả định để minh họa. Chuẩn pháp lý, định dạng hóa đơn, mã số thuế, mã bưu chính, địa giới hành chính và quy tắc định danh phải được xác nhận theo nguồn chính thức, thời điểm hiệu lực, ngành nghề và chính sách doanh nghiệp. Chuẩn hóa cách viết không có nghĩa được tự ý thay đổi nội dung pháp lý hoặc dữ liệu gốc.

## 2. Phân biệt các hoạt động xử lý dữ liệu

Các bước thường được gọi chung là “làm sạch” nhưng có mục tiêu khác nhau.

| Hoạt động | Mục tiêu | Ví dụ |
|---|---|---|
| **Data profiling** | Khảo sát cấu trúc, phân bố, lỗi và chất lượng dữ liệu | Đếm supplier thiếu mã số thuế, material trùng UOM |
| **Data cleansing** | Phát hiện và sửa lỗi hoặc xử lý bản ghi không đạt | Loại khoảng trắng thừa, sửa giá trị sai theo bằng chứng |
| **Standardization** | Đưa cách biểu diễn về quy ước chung | Chuẩn hóa format số điện thoại, viết hoa mã, chuẩn UOM |
| **Parsing** | Tách một chuỗi thành các thành phần | Tách địa chỉ thành số nhà, đường, phường/xã, tỉnh/thành |
| **Enrichment** | Bổ sung thuộc tính từ nguồn có thẩm quyền | Bổ sung mã quốc gia từ danh mục tham chiếu |
| **Matching/entity resolution** | Xác định các bản ghi có cùng thực thể hay không | Nhận diện hai mã supplier thực chất cùng doanh nghiệp |
| **Deduplication** | Xử lý các bản ghi trùng đã được xác nhận | Chọn bản ghi chuẩn và hợp nhất tham chiếu |
| **Mapping** | Chuyển cấu trúc/giá trị nguồn sang đích | Mã nhóm hàng cũ sang product category ERP |
| **Validation** | Kiểm tra dữ liệu có đáp ứng rule và nghiệp vụ không | Cost center còn hiệu lực tại ngày giao dịch |

Các hoạt động này có thể lặp lại. Profiling trước giúp xác định phạm vi; standardization giúp matching hiệu quả hơn; matching xác định ứng viên trùng; owner quyết định merge; mapping chuyển dữ liệu sang ERP; validation và reconciliation chứng minh kết quả.

Không nên tự động sửa mọi giá trị bất thường. Có trường hợp dữ liệu khác nhau là hợp lệ vì khác pháp nhân, địa điểm, đơn vị kinh doanh, ngôn ngữ hoặc thời điểm hiệu lực. Một phép chuẩn hóa chỉ được áp dụng khi hiểu ý nghĩa trường và có rule được owner phê duyệt.

## 3. Quy trình chuẩn hóa và mapping đầu-cuối

Một quy trình triển khai tham khảo:

~~~text
Nguồn dữ liệu / Extract
          |
          v
  Giữ bản gốc và metadata
          |
          v
  Profiling / DQ assessment
          |
          v
  Parsing + Standardization
          |
          v
  Reference validation
          |
          v
  Matching / Duplicate review
          |
          v
  Owner decision / Survivorship
          |
          v
  Source-to-target mapping
          |
          v
  Transform / Load to staging
          |
          v
  Validation / Reconciliation
          |
          v
  ERP master / transaction data
          |
          v
  Monitor quality and exceptions
~~~

Mỗi bước cần xác định:
- Input và nguồn chuẩn.
- Rule/version được sử dụng.
- Owner phê duyệt và người thực hiện.
- Log các giá trị trước/sau.
- Cách xử lý dữ liệu không đủ căn cứ.
- Số lượng/giá trị bản ghi vào và ra.
- Bằng chứng kiểm thử và đối soát.

Nên lưu riêng các lớp:
1. **Raw/source:** dữ liệu nguyên gốc trích từ hệ thống nguồn.
2. **Parsed:** các thành phần được tách ra nhưng chưa nhất thiết được xác minh.
3. **Standardized:** giá trị đã áp dụng quy tắc biểu diễn.
4. **Verified/enriched:** giá trị đã được xác minh với nguồn có thẩm quyền hoặc người có trách nhiệm.
5. **Mapped/target-ready:** giá trị đã chuyển đổi sang cấu trúc ERP đích.
6. **Loaded:** bản ghi đã được nạp và có target ID/trạng thái.

Không ghi đè raw data bằng giá trị chuẩn hóa. Khi có khiếu nại, audit hoặc lỗi migration, đội dự án phải có khả năng quay lại dữ liệu nguồn và tái tạo phép biến đổi.

## 4. Thiết kế chuẩn dữ liệu và quy tắc quản trị

### 4.1. Một chuẩn phải có định nghĩa và phạm vi

Mỗi trường cần có:
- Tên trường và định nghĩa nghiệp vụ.
- Domain/entity áp dụng.
- Kiểu dữ liệu, độ dài, precision và đơn vị.
- Quy tắc viết hoa/thường, dấu, ký tự và khoảng trắng.
- Danh mục giá trị hợp lệ hoặc pattern.
- Required/optional và điều kiện bắt buộc.
- System of record và nguồn tham chiếu.
- Ngày hiệu lực, version và owner.
- Cách xử lý ngoại lệ và dữ liệu lịch sử.

Ví dụ “Tên nhà cung cấp” cần phân biệt tên pháp lý, tên giao dịch, tên viết tắt và tên hiển thị. Không gom các khái niệm đó vào một field duy nhất nếu ERP hoặc quy trình cần sử dụng riêng.

### 4.2. Nguyên tắc chuẩn hóa

1. Chuẩn hóa biểu diễn nhưng giữ nguyên ý nghĩa.
2. Không xóa thông tin phân biệt có giá trị nghiệp vụ.
3. Không suy đoán trường pháp lý hoặc tài chính.
4. Giữ raw value, standardized value và nguồn xác minh.
5. Dùng reference data có owner và ngày hiệu lực.
6. Chuẩn hóa nhất quán giữa các nguồn và các lần chạy.
7. Rule phải có thể kiểm thử, version hóa và giải thích.
8. Bất kỳ merge hay thay đổi định danh nào cũng phải bảo toàn tham chiếu lịch sử.
9. Phân biệt lỗi dữ liệu với biến thể hợp lệ.
10. Có cơ chế review thủ công cho trường hợp mơ hồ.

### 4.3. Chuẩn toàn cục và biến thể địa phương

Tập đoàn có thể cần chuẩn chung cho mã, định dạng và phân loại, nhưng vẫn cần lưu biến thể theo quốc gia hoặc pháp nhân:
- Tên pháp lý theo ngôn ngữ đăng ký.
- Địa chỉ theo cấu trúc và cách biểu diễn địa phương.
- Mã số thuế hoặc định danh theo loại đối tượng.
- Đơn vị đo và quy đổi.
- Ngày tháng, số thập phân và tiền tệ.
- Cách viết tên người, tên tổ chức và thứ tự thành phần địa chỉ.

Không ép mọi quốc gia vào một format địa chỉ hoặc tên duy nhất nếu làm mất khả năng giao nhận, xuất hóa đơn hay đối chiếu pháp lý. Có thể dùng canonical fields để phân tích chung, đồng thời giữ nguyên formatted address theo nguồn hoặc chuẩn địa phương.

## 5. Chuẩn hóa mã và định danh

### 5.1. Phân biệt business code và technical ID

- **Technical ID/surrogate key:** định danh nội bộ ổn định do hệ thống tạo; thường không mang ý nghĩa nghiệp vụ.
- **Business code:** mã được người dùng nhận biết và dùng trong quy trình.
- **External identifier:** mã từ cơ quan, đối tác hoặc hệ thống ngoài.
- **Legacy code:** mã của hệ thống cũ cần giữ để tra cứu và mapping.
- **Alias:** tên/mã thay thế hoặc tên cũ giúp tìm kiếm.

Ví dụ supplier có ERP ID **SUP-000184**, mã nguồn cũ **VND-0921**, mã số thuế đã xác minh và tên giao dịch “An Phát”. Những giá trị này không thay thế nhau. ERP ID định danh bản ghi trong ERP; mã cũ phục vụ truy vết; mã số thuế là thuộc tính định danh pháp lý theo phạm vi phù hợp; tên giao dịch phục vụ tìm kiếm.

### 5.2. Nguyên tắc thiết kế mã

Mã nên:
- Duy nhất trong phạm vi đã định nghĩa.
- Ổn định trong suốt vòng đời.
- Có độ dài và tập ký tự phù hợp với ERP, interface và người dùng.
- Không nhúng thông tin thay đổi thường xuyên như tên người quản lý hoặc tên phòng ban.
- Không tái sử dụng mã đã retire nếu có thể gây nhầm lẫn lịch sử.
- Có rule cấp mã, owner và kiểm soát trùng.
- Hỗ trợ mã ngoài và alias khi cần.

Không tạo mã bằng cách ghép quá nhiều ý nghĩa như tỉnh + phòng ban + loại hàng + năm + số thứ tự nếu các thuộc tính đó có thể thay đổi. Hãy dùng ID ổn định và lưu các thuộc tính phân loại ở field riêng.

### 5.3. Chuẩn hóa format mã

Ví dụ rule tham khảo cho mã nội bộ:
- Chữ hoa A–Z, chữ số 0–9 và dấu gạch nối.
- Không có khoảng trắng đầu/cuối.
- Không có ký tự điều khiển.
- Độ dài nằm trong giới hạn đã duyệt.
- Prefix được cấp theo domain nếu cần.
- Mã không phân biệt chữ hoa/thường phải được so sánh theo quy tắc nhất quán.

Mã **sup 0018** có thể chuẩn hóa thành **SUP-0018** chỉ khi mapping/policy quy định rõ đây là cùng một mã và không có mã khác xung đột. Không tự thay ký tự hoặc bỏ số 0 đầu nếu số 0 là một phần định danh.

### 5.4. Mã cũ và cross-reference

Mỗi mã nguồn cần mapping đến target ID:
- Source system.
- Source entity và source code.
- Target entity và target ID.
- Mapping type và trạng thái.
- Effective from/to.
- Transformation rule/version.
- Người duyệt và bằng chứng.
- Alias hoặc mã thay thế.
- Lý do không mapping nếu bản ghi bị loại.

Một target record có thể liên kết nhiều legacy codes sau khi merge. Không xóa cross-reference sau migration vì giao dịch lịch sử, file đính kèm hoặc hệ thống vệ tinh vẫn có thể tham chiếu mã cũ.

## 6. Chuẩn hóa tên tổ chức và nhà cung cấp/khách hàng

### 6.1. Tách loại tên

Với tổ chức, nên phân biệt khi cần:
- Legal name: tên pháp lý theo hồ sơ.
- Trading/display name: tên giao dịch hoặc tên hiển thị.
- Short name: tên viết tắt đã được duyệt.
- Former name: tên cũ có hiệu lực lịch sử.
- Search alias: tên thường gọi, tên không dấu hoặc biến thể tìm kiếm.
- Branch/site name: tên chi nhánh hoặc địa điểm.

Tên hiển thị không được thay thế tên pháp lý trong hợp đồng hoặc chứng từ cần thông tin chính thức.

### 6.2. Chuẩn hóa cách viết

Các thao tác có thể áp dụng theo rule:
- Trim khoảng trắng đầu/cuối.
- Rút gọn nhiều khoảng trắng liên tiếp.
- Chuẩn hóa Unicode về dạng thống nhất để so sánh.
- Chuẩn hóa kiểu chữ theo trường.
- Chuẩn hóa dấu phân cách và dấu câu.
- Ánh xạ viết tắt đã được duyệt.
- Tách hậu tố pháp lý thành field riêng nếu mô hình yêu cầu.

Ví dụ:
- Raw: **CTY TNHH AN PHAT** với khoảng trắng thừa.
- Standardized display: **Công ty TNHH An Phát**.
- Legal name: giữ theo hồ sơ pháp lý đã xác minh.
- Search key: có thể tạo thêm phiên bản không dấu để hỗ trợ tìm kiếm.

Không loại bỏ các từ như “TNHH”, “Cổ phần”, “Chi nhánh” chỉ để chuỗi trông ngắn hơn. Chúng có thể phân biệt loại hình pháp lý hoặc thực thể. Cũng không coi hai tên giống nhau sau khi bỏ hậu tố là cùng một pháp nhân nếu chưa xác minh mã số thuế, giấy tờ hoặc quan hệ pháp lý.

### 6.3. Tiếng Việt có dấu và không dấu

Tìm kiếm không dấu có thể giúp người dùng tìm bản ghi, nhưng không nên ghi đè tên gốc:
- Giữ tên có dấu từ nguồn xác minh.
- Tạo search key không dấu bằng phép biến đổi xác định.
- Dùng search key để tìm ứng viên, không dùng làm bằng chứng duy nhất để merge.
- Không bỏ qua khác biệt chữ cái có thể làm thay đổi tên riêng.
- Lưu ngôn ngữ và nguồn của tên nếu cần.

Ví dụ **Công ty An Phát** và **Cong ty An Phat** có thể được chuẩn hóa thành cùng search key. Điều đó chỉ cho thấy chúng là ứng viên cần so sánh; không chứng minh hai bản ghi là một thực thể.

### 6.4. Tên cá nhân

Tên cá nhân có thể có thứ tự họ/tên khác nhau theo quốc gia và nguồn. Cần:
- Giữ full name như nguồn được xác minh.
- Tách given/family/middle name chỉ khi quy tắc và nguồn cho phép.
- Không tự suy đoán giới tính hoặc thứ tự tên từ chuỗi.
- Không tự bỏ dấu hoặc đổi thứ tự trên giấy tờ.
- Dùng alias/search key riêng nếu hỗ trợ tìm kiếm.
- Bảo vệ dữ liệu cá nhân và giới hạn quyền truy cập.

Không dùng quy tắc viết hoa từng từ một cách máy móc cho mọi tên riêng, tên nước ngoài hoặc chữ viết tắt.

## 7. Chuẩn hóa địa chỉ và địa danh

### 7.1. Vì sao địa chỉ khó chuẩn hóa?

Địa chỉ có thể chứa nhiều thành phần:
- Quốc gia.
- Tỉnh/thành phố.
- Quận/huyện hoặc cấp tương ứng theo thời điểm.
- Phường/xã hoặc đơn vị hành chính tương ứng.
- Đường/phố, thôn/ấp/khu vực.
- Số nhà, tòa nhà, tầng, căn hộ.
- Mã bưu chính nếu có và được xác minh.
- Ghi chú giao hàng, cổng, khu công nghiệp hoặc điểm nhận.

Nguồn dữ liệu có thể dùng viết tắt, thiếu dấu, đảo thứ tự, tên cũ hoặc địa danh theo mốc thời gian khác nhau. Một chuỗi địa chỉ không thể parse chắc chắn chỉ bằng vị trí dấu phẩy.

### 7.2. Mô hình field đề xuất

| Field | Ý nghĩa | Kiểm soát |
|---|---|---|
| Country code/name | Quốc gia | Reference chuẩn |
| Administrative area level 1 | Tỉnh/thành hoặc cấp tương đương | Danh mục theo nguồn và thời điểm |
| Administrative area level 2 | Quận/huyện hoặc cấp tương đương nếu áp dụng | Không giả định cấp này luôn tồn tại |
| Administrative area level 3 | Phường/xã hoặc cấp tương đương nếu áp dụng | Hiệu lực theo địa giới |
| Street/road | Đường/phố hoặc tuyến | Giữ tên địa phương |
| House/building number | Số nhà/tòa nhà | Không tự suy ra |
| Unit/floor | Căn hộ/tầng/phòng | Giữ đúng định dạng |
| Postal code | Mã bưu chính | Chỉ điền từ nguồn tin cậy |
| Formatted address | Chuỗi địa chỉ hiển thị/giao nhận | Giữ nguyên hoặc dựng theo rule |
| Address type | Đăng ký, hóa đơn, giao hàng, liên hệ | Phân biệt mục đích |
| Validity/source | Ngày hiệu lực và nguồn | Truy vết thay đổi |

Đây là mô hình logic, không phải yêu cầu mọi ERP phải có đúng các field này. Cấu trúc đích phải phù hợp sản phẩm, quốc gia và quy trình giao nhận/hóa đơn.

### 7.3. Chuẩn hóa địa chỉ Việt Nam

Một số thao tác có thể hữu ích:
- Chuẩn hóa khoảng trắng, dấu phân cách và chữ hoa/thường.
- Tạo danh mục địa danh tham chiếu có version/ngày hiệu lực.
- Giữ cả tên địa danh theo nguồn và mã tham chiếu đã xác minh.
- Phân biệt địa chỉ đăng ký, hóa đơn và giao hàng.
- Lưu thông tin cũ khi có thay đổi địa giới hoặc đổi tên.
- Kiểm tra quan hệ cấp hành chính theo bộ danh mục được doanh nghiệp chọn.
- Không tự thêm mã bưu chính hoặc cấp hành chính bị thiếu nếu không có nguồn xác nhận.

Địa chỉ theo một mốc hành chính cũ có thể vẫn cần thiết để tra cứu chứng từ lịch sử. Khi địa giới thay đổi, nên lưu valid-from/valid-to hoặc mapping địa danh cũ–mới, không âm thầm viết lại mọi giao dịch quá khứ.

### 7.4. Chuẩn hóa địa chỉ nhưng bảo toàn giao nhận

Không được bỏ:
- Số nhà, số lô, tầng, căn hộ.
- Tên khu công nghiệp, tòa nhà hoặc cổng giao nhận.
- Hướng dẫn giao hàng có ý nghĩa.
- Mã bưu chính đã xác minh.
- Thông tin người nhận nếu quy trình cần.

Một địa chỉ có thể có formatted address để in chứng từ và các field cấu trúc để tìm kiếm, định tuyến, phân tích. Sau khi parse, phải so sánh chuỗi dựng lại với bản gốc và đưa trường hợp không chắc chắn vào review.

### 7.5. Xử lý địa chỉ thiếu hoặc mơ hồ

- Thiếu quốc gia: xác minh theo hồ sơ/đơn vị, không mặc định chỉ vì người dùng ở một quốc gia.
- Có nhiều địa danh trùng tên: cần mã tham chiếu hoặc thuộc tính phân biệt.
- Địa chỉ chỉ có tên tòa nhà: có thể chưa đủ cho giao hàng.
- Mã bưu chính không khớp: kiểm tra nguồn và thời điểm, không tự sửa theo suy đoán.
- Địa chỉ cũ: xác định dùng cho lịch sử, đăng ký hay giao hàng hiện tại.
- OCR đọc sai số nhà: yêu cầu đối chiếu chứng từ gốc.

## 8. Chuẩn hóa thuộc tính phân loại và taxonomy

### 8.1. Phân biệt thuộc tính và danh mục phân loại

**Classification attribute** là thuộc tính mô tả nhóm hoặc đặc tính của đối tượng. **Taxonomy/hierarchy** là cấu trúc phân cấp các nhóm. **Reference code** là giá trị mã được chuẩn hóa cho một khái niệm.

Ví dụ vật tư có thể có:
- Item type: raw material, finished good, spare part.
- Product family: điện, cơ khí, bao bì.
- Procurement category: direct, indirect, service.
- ABC class: A/B/C theo chính sách quản trị.
- Hazard/storage class: phân loại điều kiện lưu kho nếu áp dụng.
- Base UOM: EA, KG, L.
- Lifecycle status: active, obsolete, blocked.

Các trường có mục đích khác nhau; không gộp vào một “category” tự do.

### 8.2. Thiết kế taxonomy

Một taxonomy cần:
- Mục đích và phạm vi.
- Định nghĩa từng cấp và từng mã.
- Quan hệ cha–con và quy tắc kế thừa.
- Điều kiện một đối tượng được gán vào nhóm.
- Cho phép nhiều nhãn hay chỉ một nhóm chính.
- Owner, ngày hiệu lực và version.
- Cách xử lý nhóm mới, nhóm hết hiệu lực và chuyển nhóm.
- Mapping sang taxonomy của đối tác/hệ thống ngoài.

Không thiết kế cây quá sâu nếu người dùng không thể chọn chính xác. Cũng không tạo các nhóm ngang hàng có ý nghĩa chồng lấn mà không có quy tắc ưu tiên.

### 8.3. Thuộc tính đơn trị và đa trị

- **Đơn trị:** mỗi bản ghi có một giá trị tại một thời điểm, ví dụ base UOM.
- **Đa trị:** có thể có nhiều giá trị, ví dụ nhiều chứng nhận, nhiều kênh hoặc nhiều loại hình dịch vụ.
- **Phụ thuộc thời gian:** giá trị thay đổi theo ngày hiệu lực, ví dụ phân nhóm sản phẩm.
- **Phụ thuộc tổ chức:** một vật tư có thể có status khác nhau theo site.
- **Phụ thuộc thị trường/pháp nhân:** phân loại thuế hoặc category có thể khác theo phạm vi áp dụng.

Trước khi mapping phải xác định cardinality, phạm vi và ngày hiệu lực. Không ép nhiều giá trị vào một chuỗi phân cách bằng dấu phẩy nếu ERP cần truy vấn, phân quyền hoặc tích hợp từng giá trị riêng.

### 8.4. Chuẩn hóa thuộc tính kỹ thuật và đơn vị

Ví dụ vật tư:
- Material code.
- Description.
- Base UOM và purchase/sales UOM.
- Conversion factor.
- Brand/model.
- Dimension/weight.
- Material group.
- Storage condition.
- Lot/serial control.
- Lifecycle/status.

Đơn vị phải theo danh mục chuẩn và conversion có căn cứ. Ví dụ một thùng có thể chứa 24 chai, nhưng chỉ đúng với quy cách thực của mã hàng/nhà cung cấp tương ứng; không dùng một conversion chung cho mọi sản phẩm.

## 9. Chuẩn hóa giá trị phân loại và reference code

### 9.1. Code list có quản trị

Một code list cần:
- Code ổn định.
- Description và ngôn ngữ.
- Định nghĩa và phạm vi.
- Parent code nếu có hierarchy.
- Valid-from/valid-to.
- Status active/deprecated.
- Source/authority.
- Mapping sang hệ thống khác.
- Owner và version.

Không dùng description làm khóa vì người dùng có thể đổi cách diễn đạt hoặc dịch thuật. Tích hợp nên dùng code/ID và contract version.

### 9.2. Mapping mã phân loại

Ví dụ nhóm hàng cũ:
- NVL: nguyên vật liệu.
- TP: thành phẩm.
- CCDC: công cụ dụng cụ.
- DV: dịch vụ.

ERP mới có taxonomy:
- RAW_MATERIAL.
- FINISHED_GOOD.
- TOOL_EQUIPMENT.
- SERVICE.

Mapping cần được owner xác nhận; không chỉ thay chuỗi bằng từ tiếng Anh. Một mã cũ có thể chứa nhiều nhóm đích hoặc một nhóm cũ phải tách theo thuộc tính bổ sung. Trường hợp đó cần rule phân loại, dữ liệu bổ sung hoặc review.

### 9.3. Giá trị Unknown, Other và Not Applicable

Phải phân biệt:
- **Unknown:** chưa biết giá trị.
- **Not provided:** nguồn không cung cấp.
- **Not applicable:** thuộc tính không áp dụng cho đối tượng.
- **Other:** có giá trị hợp lệ nhưng chưa có mã riêng.
- **Pending verification:** có ứng viên nhưng chưa xác minh.

Không dùng một mã OTHER cho mọi trường hợp vì làm mất khả năng phân tích. Không dùng 0, N/A hoặc chuỗi rỗng thay thế lẫn nhau nếu ý nghĩa khác nhau.

## 10. Profiling và đánh giá chất lượng trước khi chuẩn hóa

### 10.1. Profiling theo domain

Với mỗi bảng/entity, thu thập:
- Tổng số bản ghi và số bản ghi active/inactive.
- Tỷ lệ null/blank theo field.
- Cardinality và top values.
- Độ dài min/max và format phổ biến.
- Ký tự bất thường, khoảng trắng, dấu và encoding.
- Duplicate candidate theo khóa và thuộc tính.
- Giá trị ngoài danh mục.
- Quan hệ tham chiếu bị thiếu.
- Phân bố theo nguồn, pháp nhân, site và thời gian.
- Giá trị cũ/hết hiệu lực.

### 10.2. Ví dụ kết quả profiling

| Field | Tổng bản ghi | Vấn đề phát hiện | Hướng xử lý |
|---|---:|---|---|
| Supplier legal name | 10.000 | 4% khoảng trắng/viết hoa không nhất quán | Chuẩn hóa format, giữ raw |
| Tax identifier | 10.000 | 1,2% thiếu; 0,3% trùng | Owner xác minh, không tự điền |
| Phone | 10.000 | Nhiều prefix/format | Parse quốc gia, chuẩn hóa format |
| Address | 10.000 | 18% thiếu thành phần | Parse và review theo mức tin cậy |
| Material UOM | 25.000 | 40 biến thể mô tả | Mapping sang UOM code chuẩn |
| Product category | 25.000 | 120 giá trị tự do | Thiết kế taxonomy và mapping |

Các tỷ lệ là ví dụ giả định, không phải benchmark. Cần đo trên dữ liệu thật và thống nhất population, thời điểm snapshot và cách tính.

### 10.3. Phân tầng lỗi theo mức ảnh hưởng

| Mức | Ví dụ | Xử lý |
|---|---|---|
| Critical | Sai legal entity, mã số thuế, bank account, UOM làm sai tồn/giá trị | Hold và xác minh độc lập trước khi nạp |
| High | Supplier/customer duplicate, địa chỉ giao hàng sai, mapping tài khoản sai | Owner review, kiểm tra giao dịch liên quan |
| Medium | Thiếu thuộc tính báo cáo, category chưa chuẩn | Sửa theo rule hoặc đưa vào backlog có kiểm soát |
| Low | Mô tả/viết hoa không nhất quán nhưng không đổi nghĩa | Batch standardization và sampling |

Không chỉ xếp mức theo số lượng lỗi. Một bản ghi sai bank account có thể nghiêm trọng hơn hàng nghìn mô tả chưa chuẩn.

## 11. Matching và phát hiện bản ghi trùng

### 11.1. Exact matching

Dùng khi có khóa đáng tin cậy và duy nhất trong đúng phạm vi:
- ERP source ID.
- Mã số thuế đã xác minh kết hợp loại pháp nhân/phạm vi.
- Mã định danh sản phẩm được xác nhận.
- Số serial theo nhà sản xuất.
- External ID có system/source namespace.

Exact match vẫn cần xem xét phạm vi và thời điểm. Hai hệ thống có thể dùng cùng chuỗi mã cho hai đối tượng khác nhau; mã chỉ duy nhất trong từng source system thì phải ghép thêm source identifier.

### 11.2. Rule-based matching

Kết hợp nhiều thuộc tính:
- Tên chuẩn hóa.
- Tax identifier.
- Địa chỉ.
- Điện thoại/email.
- Website.
- Quốc gia/pháp nhân.
- Tài khoản hoặc mã đối tác theo quyền truy cập.

Có thể dùng trọng số, nhưng rule phải phản ánh ý nghĩa của domain. Với supplier, mã số thuế đã xác minh thường có giá trị phân biệt cao hơn tên gần giống. Với material, manufacturer part number và brand có thể quan trọng hơn description.

### 11.3. Fuzzy matching

Fuzzy matching tìm các chuỗi gần nhau dù khác dấu, viết tắt, lỗi gõ hoặc thứ tự từ. Có thể dùng:
- Edit distance.
- Token similarity.
- Phonetic/normalized key.
- N-gram similarity.
- Kết hợp nhiều thuộc tính.

Similarity score chỉ tạo **candidate pair**, không tự động chứng minh cùng thực thể. Ngưỡng cần hiệu chỉnh theo domain và đo false positive/false negative. Không áp một ngưỡng chung cho supplier, customer, employee và material.

### 11.4. Chia vùng quyết định

| Kết quả matching | Cách xử lý |
|---|---|
| Exact match theo khóa tin cậy | Có thể tự liên kết nếu rule và scope được owner phê duyệt |
| Score cao và có nhiều thuộc tính độc lập trùng | Đưa review hoặc auto-merge trong phạm vi được phê duyệt, có audit |
| Score trung bình/thiếu bằng chứng | Human review |
| Score thấp | Giữ riêng, không merge |
| Có dấu hiệu xung đột pháp lý/định danh | Hold và xác minh độc lập |

### 11.5. Ví dụ candidate supplier

| Record | Tên | Tax ID | Địa chỉ | Nhận định |
|---|---|---|---|---|
| S-101 | Công ty TNHH An Phát | 0312345678 | Quận X, TP HCM | Bản ghi A |
| S-882 | CONG TY TNHH AN PHAT | 0312345678 | Địa chỉ viết tắt khác | Ứng viên trùng mạnh |
| S-903 | An Phát Trading | 0319876543 | Cùng tuyến đường | Có thể là thực thể khác |

S-101 và S-882 là ứng viên trùng mạnh do tax ID giống và tên gần nhau, nhưng vẫn phải kiểm tra phạm vi pháp lý, chi nhánh, trạng thái và chứng từ. S-903 không được merge chỉ vì tên và khu vực gần giống.

## 12. Survivorship và quyết định bản ghi chuẩn

Khi xác nhận trùng, phải xác định bản ghi nào được giữ và giá trị nào được chọn.

### 12.1. Nguyên tắc chọn survivor

Có thể cân nhắc:
- Bản ghi có định danh pháp lý đã xác minh.
- Bản ghi có nhiều giao dịch và quan hệ tham chiếu.
- Bản ghi đang active và có owner.
- Bản ghi có dữ liệu đầy đủ hơn.
- Bản ghi được system of record chỉ định.
- Bản ghi có lịch sử audit tốt hơn.

Không chọn chỉ vì bản ghi mới nhất hoặc có nhiều field nhất. Giá trị đầy đủ nhưng sai nguồn không tốt hơn giá trị thiếu đã xác minh.

### 12.2. Field-level survivorship

Các field khác nhau có thể lấy từ nguồn khác nhau:
- Legal name: hồ sơ pháp lý đã xác minh.
- Trading name: nguồn nghiệp vụ được owner xác nhận.
- Tax identifier: nguồn có thẩm quyền.
- Address: theo loại địa chỉ và ngày hiệu lực.
- Payment terms: hợp đồng/chính sách mua đã duyệt.
- Contact: nguồn liên hệ mới nhất đã xác minh.

Cần lưu field provenance để giải thích vì sao giá trị được chọn.

### 12.3. Hợp nhất không có nghĩa xóa lịch sử

Sau merge:
- Giữ survivor ID.
- Lưu old ID → survivor ID.
- Chuyển tham chiếu giao dịch theo cơ chế được ERP hỗ trợ.
- Giữ alias và legacy code.
- Không xóa audit hoặc chứng từ lịch sử.
- Đối chiếu hệ thống consumer.
- Có kế hoạch rollback/compensation nếu merge sai.

Nếu ERP không hỗ trợ merge an toàn, có thể block bản ghi cũ và dùng cross-reference thay vì xóa hoặc cập nhật trực tiếp database.

## 13. Chuẩn hóa và mapping mã, tên, địa chỉ: ví dụ tổng hợp

### 13.1. Dữ liệu nguồn giả định

| Source ID | Source name | Tax ID | Address | Category |
|---|---|---|---|---|
| V-01 | CTY TNHH AN PHAT | 0312345678 | 12 NGUYEN TRAI, P. 5, Q. 5, TPHCM | NCC-NVL |
| V-88 | Công ty TNHH An Phát | 0312345678 | 12 Nguyễn Trãi, Phường 5, Quận 5, TP. HCM | SUP-RM |
| V-90 | An Phát Trading | 0319876543 | 12 Nguyễn Trãi, P.5, Q.5, TP HCM | NCC-DV |

Dữ liệu trên chỉ minh họa. Tên và địa chỉ chưa được xem là pháp lý verified cho đến khi đối chiếu nguồn được chấp thuận.

### 13.2. Rule chuẩn hóa

1. Giữ nguyên source_name, source_address, source_category.
2. Trim và chuẩn hóa whitespace.
3. Tạo search key không dấu riêng.
4. Chuẩn hóa các viết tắt đã có trong dictionary: CTY → ứng viên Công ty, TPHCM → mã địa danh tham chiếu nếu xác minh.
5. Parse địa chỉ thành các field có thể xác định.
6. Đối chiếu tax ID và nguồn pháp lý.
7. So sánh candidate theo tên, tax ID, địa chỉ và source.
8. Yêu cầu Supplier Owner quyết định merge V-01/V-88.
9. Không merge V-90 nếu tax ID khác và chưa có bằng chứng cùng thực thể.
10. Mapping category cũ sang taxonomy ERP theo rule được Procurement Owner duyệt.

### 13.3. Kết quả chuẩn hóa đề xuất

| Target ID | Legal/display name | Legacy codes | Tax ID status | Category |
|---|---|---|---|---|
| SUP-000101 | Công ty TNHH An Phát (sau xác minh) | V-01, V-88 | Verified nếu đối chiếu đạt | SUPPLIER_RAW_MATERIAL |
| SUP-000245 | An Phát Trading (chưa xác minh tên pháp lý) | V-90 | Cần xác minh | SUPPLIER_SERVICE hoặc Pending |

Không tự gán category cuối cùng nếu dữ liệu nguồn mâu thuẫn. Có thể giữ Pending Classification cho đến khi owner xác nhận.

### 13.4. Những gì phải lưu

- Raw values và source system.
- Standardized values và rule version.
- Parsed address components và confidence/status.
- Match candidate, score và lý do.
- Merge decision, approver và ngày hiệu lực.
- Source-to-target crosswalk.
- Validation results và exception ID.
- Target ERP ID và kết quả load.

## 14. Source-to-target mapping

### 14.1. Mapping specification

Một mapping specification cần:
- Source system, entity, table/field và key.
- Target system, entity, field và key.
- Data type, length, precision, UOM.
- Transformation/standardization rule.
- Reference lookup và fallback.
- Required/nullable và default policy.
- Cardinality và mapping relationship.
- Effective date/version.
- Owner, approver và test case.
- Error handling và exception route.

### 14.2. Các dạng quan hệ mapping

| Dạng | Ý nghĩa | Ví dụ |
|---|---|---|
| One-to-one | Một source record thành một target record | Mã customer duy nhất chuyển sang ERP |
| Many-to-one | Nhiều source record được hợp nhất thành một target | Hai mã supplier trùng đã được xác minh |
| One-to-many | Một source record tách thành nhiều target | Một mã kho cũ tách thành nhiều site/location theo bằng chứng |
| Many-to-many | Nhiều nguồn và đích có quan hệ phức tạp | Product bundle được tách thành item và service component |
| No mapping | Không chuyển sang target | Bản ghi test, inactive không còn giá trị và được phê duyệt loại bỏ |
| Pending mapping | Chưa đủ căn cứ | Category không xác định hoặc địa chỉ không rõ |

### 14.3. Mapping không phải thay thế chuỗi đơn giản

Ví dụ mã category NCC-NVL có thể tương ứng nhóm supplier theo loại hàng cung cấp, nhưng ERP đích có thể phân loại supplier theo supplier group, procurement category và account group riêng. Một chuỗi nguồn không nhất thiết map vào một field đích. Cần phân tích ý nghĩa và xác định rule cho từng target attribute.

### 14.4. Mapping nhiều-một và một-nhiều

**Many-to-one:** chỉ merge khi có quyết định entity resolution và survivor. Nếu các bản ghi là chi nhánh/pháp nhân riêng, phải giữ riêng dù tên gần giống.

**One-to-many:** cần tiêu chí tách có thể tái tạo, ví dụ source code cũ chứa nhiều kho và có bảng chi tiết giao dịch xác định site. Không chia số dư hoặc giao dịch theo tỷ lệ không có căn cứ.

Mỗi quan hệ phải có crosswalk và cách xử lý lịch sử, giao dịch mở, hợp đồng, số dư và hệ thống consumer.

## 15. Quy trình chuẩn hóa dữ liệu theo domain

### 15.1. Supplier/Customer

- Phân biệt legal name, trading name, branch và contact.
- Chuẩn hóa tax identifier theo rule pháp lý và phạm vi.
- Xác minh địa chỉ đăng ký, hóa đơn, giao hàng.
- Chuẩn hóa điện thoại/email theo country/format.
- Matching bằng ID, tax identifier, tên và thuộc tính độc lập.
- Phân biệt duplicate với chi nhánh/pháp nhân có quan hệ.
- Kiểm soát bank/payment fields độc lập.
- Mapping nhóm khách hàng/nhà cung cấp và payment terms.
- Lưu lịch sử, alias và cross-reference.

### 15.2. Material/Product

- Chuẩn hóa mã, mô tả, brand/model và manufacturer part number.
- Chuẩn hóa base/purchase/sales UOM.
- Xác minh conversion factor.
- Chuẩn hóa product family, item type và procurement category.
- Kiểm tra lot/serial, shelf life, storage class.
- Phân biệt vật tư tương tự với vật tư thay thế được phê duyệt.
- Không merge hai item chỉ vì mô tả giống nhau.
- Kiểm tra BOM, inventory, PO, sales order và costing trước khi retire mã.

### 15.3. Location/Warehouse

- Chuẩn hóa country/administrative code và site.
- Phân biệt legal address, delivery address, warehouse và bin.
- Chuẩn hóa mã site/kho/vị trí.
- Kiểm tra quan hệ site–warehouse–location.
- Xác minh timezone, calendar và operating status nếu ảnh hưởng giao dịch.
- Mapping mã cũ và địa điểm mới.
- Giữ lịch sử địa chỉ/địa giới theo hiệu lực.

### 15.4. Finance/Organization

- Chuẩn hóa CoA, cost center, profit center và department code.
- Phân biệt mã kế toán với mã tổ chức.
- Kiểm tra hierarchy, legal entity và controlling scope.
- Mapping tài khoản cũ sang mới có phân tích bản chất.
- Không merge cost center chỉ vì tên gần nhau nếu owner/budget khác.
- Kiểm tra ngày hiệu lực và giao dịch mở.

## 16. Xử lý dữ liệu thiếu, sai và không thể chuẩn hóa tự động

Không phải dữ liệu nào cũng có thể sửa bằng rule.

### 16.1. Phân loại trạng thái

| Trạng thái | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Missing | Không có giá trị | Yêu cầu bổ sung hoặc để null nếu hợp lệ |
| Blank | Chuỗi rỗng/khoảng trắng | Chuẩn hóa thành null theo rule |
| Invalid | Không đạt format/domain | Từ chối hoặc chuyển review |
| Ambiguous | Có nhiều giá trị phù hợp | Người có thẩm quyền xác nhận |
| Conflicting | Nhiều nguồn mâu thuẫn | Xác định source of record |
| Stale | Giá trị hết hiệu lực | Xác minh giá trị hiện hành |
| Unverified | Có dữ liệu nhưng chưa có bằng chứng | Không dùng cho field trọng yếu |
| Not applicable | Thuộc tính không áp dụng | Dùng trạng thái/mã riêng được duyệt |
| Duplicate candidate | Có khả năng trùng | Chạy entity resolution và review |

### 16.2. Quy tắc xử lý ngoại lệ

Mỗi exception cần:
- Exception ID.
- Source/record/field.
- Raw value và lý do không đạt.
- Target field hoặc quy tắc bị ảnh hưởng.
- Severity và business impact.
- Owner/steward.
- Bằng chứng cần bổ sung.
- Workaround được duyệt (nếu có).
- Due date/SLA.
- Quyết định cuối cùng và audit.

Không tự gán giá trị mặc định cho tax ID, bank account, legal entity, UOM, currency, address hoặc classification trọng yếu khi chưa có căn cứ. Một trường null có ý nghĩa và được kiểm soát tốt hơn một giá trị đoán sai.

## 17. Mapping và chuyển đổi trong pipeline migration

### 17.1. Các lớp xử lý

| Lớp | Công việc | Đầu ra |
|---|---|---|
| Extract | Trích xuất snapshot, source key, timestamp | Raw dataset |
| Profile | Thống kê, phát hiện null/duplicate/invalid | DQ profile |
| Standardize | Parse, format, normalize | Standardized dataset |
| Match | Candidate generation, scoring, review | Match/merge decisions |
| Map | Lookup, crosswalk, transformation | Target-ready dataset |
| Validate | Schema, business rules, referential integrity | Validation report |
| Stage | Nạp staging và kiểm tra số lượng | Staged records |
| Load | Nạp ERP theo thứ tự dependency | Target records/IDs |
| Reconcile | Count, totals, sample, relationship | Reconciliation evidence |
| Monitor | Exception backlog và DQ trend | BAU controls |

### 17.2. Thứ tự nạp dữ liệu

Thường cần nạp theo dependency, ví dụ:
1. Legal entity và organization.
2. Reference data và code lists.
3. Customer/supplier/material/location master.
4. Terms, hierarchy và relationship.
5. Open orders/contracts/projects.
6. Inventory, balances và open transactions.
7. Các dữ liệu phụ thuộc khác.

Thứ tự cụ thể phải dựa trên dependency graph của ERP. Không nạp giao dịch tham chiếu một master chưa tồn tại hoặc chưa active.

### 17.3. Re-run và reproducibility

Mỗi batch cần:
- Batch ID và cut-off timestamp.
- Source snapshot/version.
- Mapping/rule version.
- Số record input, accepted, rejected, merged và skipped.
- Target ID và lỗi theo record.
- Log transformation và người phê duyệt.
- Cách resume/retry mà không tạo trùng.
- Báo cáo reconciliation.

Một pipeline phải có thể chạy lại trên cùng snapshot và rule version để tạo kết quả có thể giải thích. Nếu mapping thay đổi, cần version mới và đánh giá chênh lệch đầu ra.

## 18. Validation và đối soát sau chuẩn hóa

### 18.1. Validation theo nhiều lớp

- **Technical:** data type, length, precision, encoding, required, pattern.
- **Reference:** code có tồn tại và active không.
- **Entity:** ID có duy nhất và đúng phạm vi không.
- **Relationship:** parent-child, legal entity, site và foreign key hợp lệ không.
- **Business:** trường có phù hợp quy trình và giao dịch không.
- **Temporal:** ngày hiệu lực và trạng thái tại thời điểm giao dịch.
- **Security:** actor có quyền tạo/sửa/xem dữ liệu không.
- **Integration:** target/consumer nhận đúng mã và mapping không.

### 18.2. Đối soát định lượng

Tối thiểu:
- Tổng record theo source, domain và trạng thái.
- Số record mapped, merged, rejected, skipped và pending.
- Tổng giá trị số dư/giao dịch nếu mapping ảnh hưởng số liệu.
- Số lượng quan hệ/foreign key hợp lệ.
- Số mã duy nhất và duplicate còn lại.
- Số record target không có crosswalk.
- Số record source không có quyết định xử lý.
- So sánh theo pháp nhân, site, currency, UOM và kỳ.

### 18.3. Đối soát định tính

Lấy mẫu có phân tầng:
- Bản ghi active và high value.
- Bản ghi nhiều giao dịch.
- Bản ghi có merge hoặc mapping one-to-many.
- Bản ghi có địa chỉ parse không chắc chắn.
- Bản ghi có alias, tên cũ hoặc dữ liệu không dấu.
- Bản ghi exception đã được xử lý.
- Bản ghi theo từng source system và pháp nhân.

Người dùng nghiệp vụ cần xác nhận rằng kết quả đúng nghĩa và dùng được trong quy trình, không chỉ đạt kiểm tra kỹ thuật.

## 19. Quản trị rule, mapping và thay đổi sau go-live

### 19.1. Rule catalog

Mỗi rule cần:
- Rule ID/name.
- Domain/entity/field.
- Mục tiêu và logic.
- Source/target scope.
- Priority/order nếu nhiều rule.
- Effective date và version.
- Owner/approver.
- Test case và expected result.
- Exception behavior.
- Consumer/report chịu ảnh hưởng.

### 19.2. Thay đổi chuẩn hoặc taxonomy

Khi thêm code, đổi tên, đổi địa giới hoặc đổi phân loại:
1. Tạo change request.
2. Xác định owner và nguồn có thẩm quyền.
3. Đánh giá ảnh hưởng đến ERP, integration, BI, form và giao dịch mở.
4. Xác định ngày hiệu lực và cách giữ lịch sử.
5. Cập nhật code list/taxonomy/crosswalk.
6. Kiểm thử mapping và consumer.
7. Phê duyệt và triển khai.
8. Theo dõi DQ và reconciliation sau thay đổi.

Không sửa rule trên production mà không lưu version và bằng chứng. Không đổi mapping lịch sử chỉ để báo cáo mới trông đồng nhất nếu cần giữ cách hiểu tại thời điểm phát sinh.

### 19.3. Quản lý alias và mã cũ

Alias hỗ trợ tìm kiếm và tương thích, nhưng phải:
- Gắn với target ID và domain.
- Có nguồn, owner và trạng thái.
- Không gây xung đột với bản ghi khác.
- Có ngày hiệu lực nếu thay đổi.
- Được consumer sử dụng đúng mục đích.
- Không dùng alias thay cho legal identifier hoặc business key.

## 20. Phân quyền và bảo vệ dữ liệu trong cleansing/mapping

- Chỉ cấp quyền truy cập raw data cho nhóm cần thiết.
- Ẩn danh dữ liệu cá nhân/tài chính trong môi trường test khi có thể.
- Không chia sẻ file dữ liệu thô qua kênh không được phê duyệt.
- Phân tách người tạo rule, người duyệt merge và người nạp production.
- Giới hạn export/download theo domain và pháp nhân.
- Bảo vệ credential, token và file mapping có dữ liệu nhạy cảm.
- Ghi audit các thay đổi giá trị, merge và mapping quyết định.
- Retain raw snapshot và evidence theo chính sách lưu trữ.
- Không dùng dữ liệu cá nhân vượt mục đích đã được phê duyệt.

## 21. Ví dụ thực hành: chuẩn hóa Material Master trước migration

### 21.1. Bối cảnh giả định

Một doanh nghiệp có ba nguồn mã vật tư:
- Hệ thống mua hàng: VT-001, VT-002, mô tả tiếng Việt không thống nhất.
- Hệ thống kho: MAT001, MAT-001, có UOM khác nhau.
- File kỹ thuật: manufacturer part number và model.

ERP mới yêu cầu:
- Material ID duy nhất.
- Description, base UOM, material group và lifecycle status.
- Manufacturer part number nếu có.
- Purchase UOM và conversion factor.
- Lot/serial control theo nhóm hàng.

Một số bản ghi mẫu:

| Source | Source code | Description | UOM | Manufacturer part |
|---|---|---|---|---|
| Procurement | VT-001 | Bu long M8 | CÁI | MP-880 |
| Warehouse | MAT001 | Bu-lông M8 | EA | MP-880 |
| Engineering | ENG-88 | Bolt M8 zinc | PCS | MP-880 |
| Procurement | VT-002 | Dầu máy 20L | CAN | OIL-20 |
| Warehouse | MAT-002 | Dầu bôi trơn 20 lít | L | OIL-20 |

### 21.2. Phân tích và xử lý

- VT-001, MAT001, ENG-88 là candidate cùng vật tư vì manufacturer part number trùng và mô tả gần nhau; cần Engineering/Procurement xác nhận specification, coating và quy cách.
- VT-002 và MAT-002 có cùng part number nhưng UOM CAN và L. Không thể merge ngay nếu chưa biết một can chứa bao nhiêu lít, quy cách có thay đổi theo supplier hay không và base UOM nào được chọn.
- CÁI, EA, PCS có thể map cùng một UOM chuẩn nếu danh mục và ngữ nghĩa xác nhận là đơn vị đếm.
- CAN không được map thành L chỉ bằng thay chuỗi; cần conversion factor được xác minh.
- Material group phải được map theo taxonomy đích, không suy ra chỉ từ mô tả.

### 21.3. Target crosswalk minh họa

| Source code | Target material | Mapping decision | Điều kiện |
|---|---|---|---|
| VT-001 | MAT-000101 | Merge candidate | Engineering xác nhận MP-880/specification |
| MAT001 | MAT-000101 | Merge candidate | Xác nhận cùng vật tư và đơn vị |
| ENG-88 | MAT-000101 | Alias/reference | Giữ mã kỹ thuật và nguồn |
| VT-002 | MAT-000205 | Pending | Xác minh quy cách can và conversion |
| MAT-002 | MAT-000205 | Pending | Xác minh cùng product/specification |

Đây là mapping minh họa, chưa phải quyết định nạp thật. Target ID phải được cấp theo quy tắc ERP; source codes vẫn lưu trong cross-reference.

### 21.4. Tiêu chí nghiệm thu

- Không còn duplicate đã xác nhận trong phạm vi key được duyệt.
- Không merge vật tư khác specification.
- UOM và conversion factor có bằng chứng.
- Mỗi source record có target mapping hoặc exception decision.
- BOM, PO, inventory và lịch sử giao dịch tham chiếu đúng target.
- Báo cáo count/value trước và sau migration đối chiếu được.
- User từ Procurement, Warehouse và Engineering ký xác nhận.

## 22. Bộ test case SIT/UAT cho chuẩn hóa và mapping

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| DCM-01 | Mã có khoảng trắng đầu/cuối | Chuẩn hóa theo rule, giữ raw value |
| DCM-02 | Mã khác nhau chỉ ở chữ hoa/thường | So sánh theo quy tắc case sensitivity đã duyệt |
| DCM-03 | Mã có số 0 đầu | Không tự bỏ số 0 nếu là thành phần định danh |
| DCM-04 | Tên tiếng Việt có dấu/không dấu | Tạo search key, không ghi đè legal/display name |
| DCM-05 | Tên tổ chức có hậu tố pháp lý khác nhau | Không merge nếu chưa xác minh thực thể |
| DCM-06 | Địa chỉ thiếu cấp hành chính | Đánh dấu missing/needs review, không tự điền |
| DCM-07 | Địa chỉ dùng tên địa danh cũ | Mapping theo version/effective date và giữ lịch sử |
| DCM-08 | Hai supplier có cùng tên nhưng tax ID khác | Không auto-merge; owner review |
| DCM-09 | Hai supplier có tax ID giống và tên gần nhau | Candidate match, xác minh scope/pháp lý trước merge |
| DCM-10 | Category nguồn không có mapping | Pending mapping, không map tùy tiện sang Other |
| DCM-11 | Nhiều source code map một target | Crosswalk đầy đủ và quyết định survivor được duyệt |
| DCM-12 | Một source code tách thành nhiều target | Có rule phân tách theo bằng chứng và transaction detail |
| DCM-13 | UOM source không tương đương UOM target | Chặn load hoặc yêu cầu conversion đã duyệt |
| DCM-14 | Mapping rule thay version | Batch cũ tái tạo được; batch mới dùng version mới |
| DCM-15 | Chạy lại cùng batch | Không tạo target duplicate; kết quả idempotent |
| DCM-16 | Bản ghi không đủ bằng chứng pháp lý | Hold/exception, không tự verified |
| DCM-17 | User không có quyền merge | Deny và audit |
| DCM-18 | Target reference code hết hiệu lực | Validation fail hoặc xử lý theo ngày giao dịch |
| DCM-19 | Target load thành công nhưng consumer chưa nhận | Reconciliation phát hiện trạng thái chưa đồng bộ |
| DCM-20 | Số record source/target chênh | Báo cáo count và disposition giải thích từng chênh lệch |

### 22.1. Tiêu chí pass/fail

- Mọi bản ghi nguồn có disposition: mapped, merged, excluded có phê duyệt hoặc pending exception.
- Không có mã target trùng trong scope.
- Không mất raw value và source lineage.
- Critical field không được tự suy đoán.
- Mapping và rule có version, owner và bằng chứng.
- Các quan hệ một-nhiều/nhiều-một được kiểm soát.
- Không có unauthorized merge hoặc load.
- Count/value/relationship reconciliation đạt ngưỡng đã phê duyệt.
- User nghiệp vụ xác nhận các mẫu quan trọng.

## 23. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Ghi đè dữ liệu gốc sau normalize | Mất khả năng audit và tái tạo | Giữ raw, standardized, verified riêng |
| Bỏ dấu hoặc viết hoa rồi coi là cùng thực thể | Merge nhầm tên riêng/pháp nhân | Dùng normalized key để tìm candidate, xác minh bằng thuộc tính độc lập |
| Dùng tên làm khóa | Trùng và thay đổi tên gây lỗi tham chiếu | Dùng technical ID ổn định và business/external identifier |
| Tái sử dụng mã đã retire | Giao dịch lịch sử trỏ sai đối tượng | Giữ mã cũ và cross-reference |
| Dùng fuzzy score để auto-merge mọi domain | False positive và sai master data | Ngưỡng theo domain, human review và đo precision/recall |
| Tự thêm địa chỉ hoặc mã bưu chính | Giao hàng/hóa đơn sai | Xác minh nguồn và lưu confidence/status |
| Gộp địa chỉ đăng ký với giao hàng | Mất thông tin phục vụ nghiệp vụ | Phân biệt address type |
| Map UOM bằng cách thay tên | Sai tồn kho và giá trị | Xác minh conversion factor và quy cách |
| Map category bằng mô tả gần giống | Sai báo cáo và quy trình | Taxonomy, owner approval và crosswalk |
| Xóa bản ghi duplicate | Mất lịch sử giao dịch | Survivor, alias, mapping và merge audit |
| Bỏ qua ngày hiệu lực | Giao dịch lịch sử dùng sai danh mục | Version và validity interval |
| Chỉ đối chiếu số lượng | Tổng đúng nhưng giá trị/quan hệ sai | Reconcile count, value, relationship và sample |
| Không quản lý mapping version | Không tái tạo được kết quả batch | Rule catalog, batch ID và source snapshot |
| Không có owner ngoại lệ | Bản ghi treo hoặc được xử lý tùy tiện | Exception register, SLA và escalation |

## 24. Checklist nghiệm thu chuẩn hóa mã, tên, địa chỉ và thuộc tính phân loại

- [ ] Có data profile theo domain, source, pháp nhân và thời điểm snapshot.
- [ ] Data dictionary định nghĩa rõ từng field, kiểu, format, scope và owner.
- [ ] Raw/source value được giữ nguyên và truy vết được.
- [ ] Standardization rule có ID, version, test và người phê duyệt.
- [ ] Mã nội bộ, external ID, legacy code và alias được phân biệt.
- [ ] Mã target duy nhất, ổn định và không tái sử dụng sai cách.
- [ ] Legal name, trading name, short name và search alias được tách khi cần.
- [ ] Xử lý tiếng Việt có dấu/không dấu không làm mất dữ liệu gốc.
- [ ] Địa chỉ được parse/chuẩn hóa theo field, loại địa chỉ và hiệu lực.
- [ ] Địa danh cũ/mới có nguồn tham chiếu và mapping theo thời gian.
- [ ] Taxonomy/reference code có owner, định nghĩa, hierarchy và validity.
- [ ] UOM, conversion, currency và các thuộc tính kỹ thuật được xác minh.
- [ ] Duplicate detection có exact/rule/fuzzy match và ngưỡng theo domain.
- [ ] Merge/survivorship có quyết định owner, audit và old-to-new cross-reference.
- [ ] Mapping specification bao gồm source/target, transformation, cardinality và exception.
- [ ] Missing, invalid, ambiguous, conflict và unverified có trạng thái xử lý riêng.
- [ ] Data migration có snapshot, batch ID, mapping version và khả năng chạy lại.
- [ ] Validation bao gồm technical, reference, relationship, business, temporal và security.
- [ ] Reconciliation bao gồm count, value, relationship, exception và sampling.
- [ ] SIT/UAT có negative case, merge case, UOM, address, mapping và permission.
- [ ] Người dùng nghiệp vụ và Data Owner xác nhận dữ liệu trọng yếu.
- [ ] Tài liệu, runbook, exception register và quy trình BAU được bàn giao.

**Ghi nhớ:** Chuẩn hóa làm cho dữ liệu có cách biểu diễn nhất quán; matching giúp tìm các bản ghi có thể cùng thực thể; mapping bảo đảm giá trị nguồn được chuyển đúng ý nghĩa sang ERP đích. Ba việc này phải dựa trên định nghĩa, nguồn chuẩn, owner và bằng chứng. Giữ raw data, quản lý rule/version, xác minh trường trọng yếu và đối soát sau nạp là điều kiện để dữ liệu sạch có thể tin cậy trong vận hành ERP.
