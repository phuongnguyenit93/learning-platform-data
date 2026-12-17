# Kiểm tra mapping bằng mẫu nghiệp vụ trước khi nạp diện rộng

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao phải kiểm tra mapping bằng dữ liệu và tình huống nghiệp vụ đại diện trước khi nạp hàng loạt vào ERP.
2. Xây dựng đặc tả source-to-target mapping có định nghĩa trường, quy tắc chuyển đổi, nguồn tham chiếu, điều kiện bắt buộc, owner và phiên bản.
3. Phân tích dữ liệu nguồn để nhận diện giá trị thiếu, trùng, sai định dạng, sai đơn vị, sai quan hệ và các ngoại lệ có thể làm mapping thất bại.
4. Chọn mẫu kiểm thử theo mức độ rủi ro, quy trình, loại dữ liệu, giá trị biên và trường hợp bất thường; tránh chỉ lấy một số dòng ngẫu nhiên dễ xử lý.
5. Kiểm tra mapping trên các luồng ERP như danh mục đối tác, hàng hóa, đơn mua, nhận hàng, hóa đơn, tồn kho và số dư kế toán.
6. Đối chiếu kết quả mong đợi với dữ liệu sau transform/nạp, bao gồm giá trị trường, số lượng, tổng tiền, quan hệ chứng từ, trạng thái và quyền truy cập.
7. Phân loại lỗi mapping, sửa quy tắc có kiểm soát, chạy lại mẫu hồi quy và đưa ra quyết định go/no-go trước khi nạp diện rộng.
8. Lưu bằng chứng kiểm thử và phê duyệt của data owner, chủ quy trình, kế toán, kho và đội triển khai.

Bài thuộc chương **Làm sạch và mapping** của **ERP_IMPLEMENTATION**. Dự án ERP phải chuyển dữ liệu từ các hệ thống hiện hữu sang mô hình dữ liệu mới, đồng thời bảo đảm giao dịch liên phòng ban, tích hợp, phân quyền, kiểm thử và đối soát hoạt động đúng. Mapping không chỉ là nối tên cột nguồn với tên cột đích; nó còn chuyển đổi ý nghĩa, đơn vị, mã tham chiếu, quan hệ, trạng thái và quy tắc nghiệp vụ. Kiểm tra trên mẫu nghiệp vụ trước khi nạp diện rộng giúp phát hiện sai lệch khi phạm vi còn nhỏ, giảm nguy cơ làm sai hàng loạt dữ liệu production.

## 1. Vì sao phải kiểm tra mapping trước khi bulk load?

Mapping là cầu nối giữa mô hình dữ liệu cũ và mô hình ERP đích. Hai trường có tên gần giống nhau không có nghĩa chúng có cùng ý nghĩa. Ví dụ, hệ thống cũ có trường Quantity nhưng có thể lưu số lượng đặt, số lượng đã nhận, số lượng khả dụng hoặc số lượng theo đơn vị đóng gói. ERP đích có thể tách các khái niệm đó thành nhiều trường và nhiều trạng thái.

Nếu mapping sai, hậu quả có thể lan qua nhiều quy trình:

- Khách hàng hoặc nhà cung cấp bị tạo trùng vì khóa định danh được chuẩn hóa không nhất quán.
- Hàng hóa được nạp sai đơn vị tính, làm sai tồn kho, giá trị và định mức.
- Mã kho hoặc pháp nhân bị ánh xạ nhầm, khiến giao dịch thuộc sai đơn vị.
- Ngày chứng từ bị lệch do định dạng hoặc timezone.
- Trạng thái đơn hàng bị chuyển thành trạng thái không tương đương trong ERP.
- Giá trị thuế, tiền tệ hoặc tài khoản kế toán bị ánh xạ sai.
- Header và line không còn liên kết, hoặc hóa đơn không truy được đơn mua/phiếu nhận.
- Người dùng nhận quyền truy cập không đúng do mapping nhóm người dùng hoặc tổ chức sai.
- Dữ liệu trùng hoặc thiếu làm tổng số lượng, số dư và báo cáo không khớp.

Một lỗi trong 5 dòng mẫu có thể sửa bằng một quy tắc. Cùng lỗi đó trong 500.000 dòng có thể tạo ra một đợt sửa dữ liệu lớn, ảnh hưởng đến cutover, vận hành và báo cáo. Vì vậy, phải chứng minh mapping đúng trên mẫu trước, rồi mới chạy pilot/batch nhỏ, sau đó mới mở rộng.

### 1.1. Mapping đúng không chỉ là dữ liệu nhìn có vẻ hợp lý

Một bản ghi có thể trông hợp lý nhưng sai về ý nghĩa. Ví dụ:

- Số lượng 12 được nạp thành 12 chiếc, trong khi nguồn là 12 thùng, mỗi thùng 10 chiếc.
- Trạng thái nguồn “C” có nghĩa là đã đóng, nhưng mapping sang “Confirmed” thay vì “Closed”.
- Ngày 04/05/2026 được hiểu là ngày 4 tháng 5 ở nguồn nhưng thành ngày 5 tháng 4 ở đích.
- Mã nhà cung cấp giống nhau ở hai pháp nhân nhưng thực tế là hai đối tượng khác nhau.
- Tổng tiền khớp nhưng giá trị bị phân bổ sai giữa các dòng hoặc sai tài khoản.

Do đó, kiểm tra mapping cần xác nhận ít nhất bốn lớp:

1. **Đúng trường:** dữ liệu vào đúng thuộc tính đích.
2. **Đúng giá trị:** định dạng, đơn vị, mã và phép tính đúng.
3. **Đúng ý nghĩa nghiệp vụ:** trạng thái, vai trò và tác động đúng.
4. **Đúng quan hệ:** các bản ghi liên kết với đúng đối tượng và chứng từ.

## 2. Phân biệt data cleansing, mapping và transformation

Ba hoạt động có liên quan nhưng cần quản lý riêng:

| Hoạt động | Mục đích | Ví dụ |
|---|---|---|
| **Data profiling** | Khảo sát cấu trúc, phân bố và chất lượng dữ liệu nguồn | Đếm mã khách hàng trống, giá trị trạng thái, ngày không hợp lệ |
| **Data cleansing** | Sửa hoặc chuẩn hóa dữ liệu lỗi theo quy tắc được duyệt | Chuẩn hóa khoảng trắng, định dạng điện thoại, loại bản ghi trùng đã xác minh |
| **Mapping** | Xác định trường/đối tượng nguồn tương ứng với trường/đối tượng đích | Legacy Vendor Code → ERP Supplier Number |
| **Transformation** | Biến đổi giá trị theo công thức, bảng quy đổi hoặc quy tắc | BOX → EA, chuyển ngày, chuẩn hóa mã, quy đổi tiền tệ |
| **Validation** | Kiểm tra dữ liệu sau chuyển đổi có đáp ứng điều kiện không | Số lượng dương, mã kho tồn tại, tổng tiền khớp |
| **Reconciliation** | Đối chiếu nguồn, staging và đích ở mức dữ liệu/nghiệp vụ | Tổng tồn theo mã hàng và kho trước/sau nạp |

Không nên dùng cleansing để âm thầm thay đổi ý nghĩa dữ liệu. Nếu một mã trạng thái không rõ, cần hỏi data owner hoặc chủ quy trình thay vì tự đoán và đổi thành trạng thái “gần giống”. Nếu có nhiều bản ghi trùng, phải xác định trùng thật hay hai đối tượng hợp lệ trước khi hợp nhất.

## 3. Xây dựng đặc tả source-to-target mapping

Đặc tả mapping là tài liệu chuẩn để business, data team, nhà cung cấp ERP, đội tích hợp và kiểm thử cùng hiểu một cách chuyển đổi.

### 3.1. Các thành phần tối thiểu

| Thành phần | Nội dung |
|---|---|
| Mapping ID | Mã quy tắc mapping duy nhất |
| Entity/process | Đối tượng và quy trình liên quan |
| Source system/table/field | Hệ thống, bảng và trường nguồn |
| Source definition | Ý nghĩa, kiểu dữ liệu, đơn vị và ví dụ giá trị |
| Target entity/field | Đối tượng và trường ERP đích |
| Target definition | Ý nghĩa, kiểu, độ dài, miền giá trị và điều kiện |
| Transformation rule | Công thức, lookup, chuẩn hóa hoặc điều kiện chuyển |
| Reference data | Bảng mã, UOM, currency, tax code, chart of accounts hoặc crosswalk |
| Null/default rule | Cách xử lý thiếu dữ liệu; có được phép default không |
| Validation | Điều kiện hợp lệ và thông báo lỗi |
| Key/relationship | Khóa định danh và quan hệ với bản ghi khác |
| Owner/approver | Data owner, process owner và người duyệt |
| Test evidence | Mẫu, expected result, actual result và kết quả |
| Version/effective date | Phiên bản, ngày hiệu lực và lịch sử thay đổi |

### 3.2. Ví dụ mapping danh mục hàng hóa

| Source field | Target field | Quy tắc | Kiểm tra |
|---|---|---|---|
| LEGACY_ITEM_ID | External Item Reference | Giữ nguyên làm khóa truy vết nguồn | Không rỗng và duy nhất trong hệ thống nguồn |
| ITEM_CODE | Item Number | Chuẩn hóa chữ hoa/khoảng trắng theo chính sách; kiểm tra trùng | Không trùng trong phạm vi pháp nhân đã xác định |
| ITEM_DESC | Description | Trim; giữ ký tự có ý nghĩa; giới hạn độ dài theo ERP | Không bị cắt mất thông tin quan trọng |
| BASE_UOM | Base Unit of Measure | Lookup qua bảng UOM crosswalk | Mã đích tồn tại và đúng chiều quy đổi |
| ITEM_STATUS | Lifecycle Status | Ánh xạ theo bảng trạng thái đã duyệt | Trạng thái đích có ý nghĩa tương đương |
| PRODUCT_GROUP | Item Category | Lookup mã nhóm nguồn sang category đích | Category tồn tại và được phép dùng |
| SERIAL_CONTROL | Tracking Policy | Chuyển Y/N sang chính sách serial/none theo định nghĩa | Kiểm tra nghiệp vụ theo dõi serial |
| LOT_CONTROL | Tracking Policy | Chuyển theo quy tắc lot đã duyệt | Không xung đột với serial và loại hàng |

Không được tự giả định Y nghĩa là bật serial nếu hệ thống nguồn dùng Y để chỉ một chính sách khác. Data owner phải xác nhận định nghĩa và các giá trị thực tế.

### 3.3. Mapping theo entity và quan hệ

Mapping không chỉ ở cấp trường. Cần mô tả quan hệ giữa các entity:

- Customer và Customer Site/Address.
- Supplier và Supplier Bank Account.
- Item và UOM/Item Category/Warehouse.
- Purchase Order Header và Purchase Order Line.
- Goods Receipt và Purchase Order Line.
- Sales Order và Delivery/Invoice.
- Journal Header và Journal Line.
- Employee và User/Role/Organization.

Ví dụ, một khách hàng có nhiều địa chỉ giao hàng. Nếu nguồn có một bản ghi khách hàng và nhiều dòng địa chỉ, mapping phải xác định quan hệ một-nhiều, khóa của từng địa chỉ và địa chỉ mặc định. Nếu chỉ nạp tên khách hàng mà bỏ địa chỉ, dữ liệu master có thể được tạo nhưng quy trình bán/giao hàng chưa dùng được.

## 4. Khảo sát và profiling dữ liệu nguồn

Trước khi chọn mẫu, cần hiểu dữ liệu nguồn. Một mẫu nhỏ chỉ có giá trị nếu người thiết kế biết những loại giá trị nào đang tồn tại và loại nào có rủi ro cao.

### 4.1. Profiling tối thiểu

Với từng trường quan trọng, kiểm tra:

- Tổng số bản ghi và số giá trị distinct.
- Tỷ lệ null/blank.
- Giá trị min/max và phân bố.
- Độ dài ngắn/dài nhất.
- Mẫu định dạng và ký tự bất thường.
- Tỷ lệ trùng theo khóa ứng viên.
- Giá trị ngoài miền dự kiến.
- Mối quan hệ với bảng tham chiếu.
- Thời điểm cập nhật cuối và dữ liệu cũ.
- Số lượng bản ghi bị loại theo từng điều kiện.

Ví dụ profiling trạng thái đơn mua:

| Giá trị nguồn | Số bản ghi | Tỷ lệ | Ý nghĩa đã xác nhận? |
|---|---:|---:|---|
| O | 12.400 | 62% | Có: Open |
| C | 4.800 | 24% | Có: Closed |
| H | 1.900 | 9,5% | Cần xác nhận: Hold hay History |
| X | 700 | 3,5% | Có: Cancelled |
| Blank | 0 | 0% | — |

Nếu mã H chưa được xác nhận, không mapping sang Hold chỉ dựa vào chữ viết tắt. Có thể đó là trạng thái lịch sử, chờ xử lý hoặc một mã nội bộ. Cần tìm định nghĩa từ chủ quy trình và kiểm tra bản ghi mẫu.

### 4.2. Kiểm tra chất lượng theo quy tắc

| Loại kiểm tra | Câu hỏi |
|---|---|
| Completeness | Trường bắt buộc có bị thiếu không? |
| Uniqueness | Khóa có bị trùng trong phạm vi dự kiến không? |
| Validity | Giá trị có đúng kiểu, miền và định dạng không? |
| Consistency | Các trường liên quan có mâu thuẫn không? |
| Referential integrity | Mã tham chiếu có tồn tại trong entity cha không? |
| Timeliness | Dữ liệu có đủ mới cho thời điểm cutover không? |
| Accuracy | Giá trị có phản ánh thực tế nghiệp vụ không? |
| Conformity | Định dạng có theo chuẩn chung đã thống nhất không? |

Một trường có thể đúng định dạng nhưng sai nghiệp vụ. Ví dụ, mã kho WH-01 tồn tại nhưng thuộc pháp nhân khác. Vì vậy, validation phải xét cả tham chiếu và phạm vi tổ chức.

## 5. Chọn mẫu nghiệp vụ đại diện

Mục tiêu lấy mẫu là kiểm tra được những quy tắc quan trọng và rủi ro có thể xảy ra, không phải chỉ lấy vài dòng đầu tiên trong file.

### 5.1. Các nhóm mẫu nên có

| Nhóm mẫu | Mục đích | Ví dụ |
|---|---|---|
| Happy path | Kiểm tra giao dịch bình thường | Khách hàng đang hoạt động, đơn mua đủ trường, UOM chuẩn |
| Boundary | Kiểm tra ranh giới và giá trị sát ngưỡng | Số lượng 0/1, giá trị sát hạn mức, ngày cuối kỳ |
| Null/blank | Kiểm tra trường thiếu | Thiếu ngày giao, thiếu mã vùng, thiếu địa chỉ mặc định |
| Invalid | Kiểm tra dữ liệu không hợp lệ | Ngày sai, mã UOM không tồn tại, số lượng âm |
| Duplicate | Kiểm tra trùng khóa hoặc gần trùng | Hai khách hàng cùng mã số thuế, khác tên |
| Reference/dependency | Kiểm tra quan hệ | Đơn mua tham chiếu supplier/item chưa nạp |
| Status/lifecycle | Kiểm tra trạng thái và chuyển đổi | Đơn mở, đóng, hủy, bị giữ, đã nhận một phần |
| Cross-entity | Kiểm tra liên kết giữa entity | PO line – Goods Receipt – Supplier Invoice |
| High value/high risk | Kiểm tra dữ liệu có tác động lớn | Số dư lớn, tài khoản ngân hàng, giá vốn, hàng serial |
| Legacy exception | Kiểm tra mã đặc thù đã tồn tại lâu | Mã cũ có ký tự đặc biệt, đơn vị không còn dùng |
| Volume/performance | Kiểm tra xử lý khối lượng | Batch lớn, payload nhiều dòng, quan hệ nhiều cấp |

Một mẫu chỉ có happy path có thể chứng minh công thức cơ bản, nhưng không chứng minh xử lý dữ liệu thật. Phải có cả dữ liệu bất thường và ngoại lệ đã biết.

### 5.2. Lấy mẫu phân tầng theo rủi ro

Có thể chia tổng dữ liệu theo entity, pháp nhân, chi nhánh, loại giao dịch, trạng thái, mức giá trị và chất lượng dữ liệu; sau đó chọn mẫu trong từng nhóm.

Ví dụ, với 10.000 dòng đơn mua:

- Chọn một nhóm đơn mở thông thường.
- Chọn đơn nhận một phần.
- Chọn đơn đã đóng/hủy.
- Chọn đơn có nhiều dòng.
- Chọn đơn có UOM khác đơn vị cơ sở.
- Chọn đơn có tiền tệ khác đồng tiền hạch toán.
- Chọn đơn gần cuối kỳ kế toán.
- Chọn đơn có giá trị cao hoặc điều khoản đặc biệt.
- Chọn bản ghi có tham chiếu supplier/item/kho bất thường.

Tỷ lệ mẫu cụ thể tùy rủi ro, độ đa dạng và chất lượng dữ liệu. Không có một tỷ lệ phần trăm duy nhất phù hợp mọi dự án. Nếu mapping là quy tắc mới, phức tạp hoặc tác động tài chính, cần tăng số tình huống và kiểm tra độc lập.

### 5.3. Mẫu không chỉ là số lượng dòng

Một bộ mẫu tốt phải bao phủ **các nhánh quy tắc**. Nếu một mapping có 12 nhánh điều kiện, chọn 100 dòng nhưng cả 100 đều đi qua một nhánh thì độ bao phủ quy tắc vẫn thấp.

Có thể lập ma trận:

| Rule ID | Điều kiện | Mẫu kiểm thử | Đã có mẫu? |
|---|---|---|---|
| MAP-STATUS-01 | O → Open | Đơn mở bình thường | Có |
| MAP-STATUS-02 | C → Closed | Đơn đã đóng | Có |
| MAP-STATUS-03 | X → Cancelled | Đơn hủy | Có |
| MAP-STATUS-04 | H chưa rõ định nghĩa | Mã trạng thái H | Chưa, cần business xác nhận |
| MAP-UOM-01 | EA → PCS | Đơn vị cơ sở | Có |
| MAP-UOM-02 | BOX → PCS | Đơn vị đóng gói | Có |
| MAP-UOM-03 | UOM không có crosswalk | Mã lạ | Có, expected reject |
| MAP-DATE-01 | Ngày hợp lệ | Ngày thông thường | Có |
| MAP-DATE-02 | Ngày sát ranh giới kỳ/timezone | Ngày cuối kỳ | Chưa |

## 6. Chuẩn bị bộ dữ liệu mẫu và expected result

Mỗi dòng mẫu phải có **input, rule version, expected output, actual output và kết luận**. Không nên chỉ lưu ảnh màn hình sau khi chạy.

### 6.1. Cấu trúc sample test case

| Trường | Nội dung |
|---|---|
| Sample ID | Mã dòng mẫu |
| Business scenario | Tình huống nghiệp vụ |
| Source key | Khóa bản ghi nguồn |
| Source payload | Các giá trị nguồn cần thiết |
| Mapping ID/version | Quy tắc mapping được thử |
| Expected target | Giá trị và quan hệ đích mong đợi |
| Validation | Kiểm tra bắt buộc |
| Actual target | Kết quả transform/nạp thực tế |
| Difference | Sai khác nếu có |
| Verdict | PASS/FAIL/BLOCKED |
| Reviewer | Người kiểm tra và vai trò |
| Evidence | Log, file kết quả, target ID, screenshot đã bảo vệ |

### 6.2. Expected result phải độc lập với actual result

Người viết mapping không nên tự tạo expected result bằng cách chạy chính logic mapping rồi copy output. Khi đó, nếu logic sai, expected cũng sai theo.

Expected result cần được xây dựng từ:

- Quy tắc nghiệp vụ đã duyệt.
- Tài liệu định nghĩa trường và mã tham chiếu.
- Tính toán độc lập bằng bảng kiểm tra hoặc công cụ khác.
- Xác nhận của data owner/chủ quy trình.
- Các tổng kiểm soát từ hệ thống nguồn.

Với phép tính quan trọng, nên có người khác kiểm tra độc lập. Ví dụ quy đổi UOM phải được owner hàng hóa xác nhận; mapping tài khoản phải được kế toán xác nhận; trạng thái đơn phải được chủ quy trình xác nhận.

## 7. Kiểm tra quy tắc transformation thường gặp

### 7.1. Chuẩn hóa văn bản và mã

Có thể cần:

- Trim khoảng trắng đầu/cuối.
- Chuẩn hóa chữ hoa/thường theo quy tắc.
- Chuẩn hóa dấu phân cách hoặc ký tự không hợp lệ.
- Chuẩn hóa mã vùng/chi nhánh theo crosswalk.
- Xử lý ký tự Unicode và dấu tiếng Việt.
- Giữ nguyên số 0 đầu mã nếu đó là một phần của định danh.

Không tự loại bỏ dấu, ký tự hoặc số 0 đầu nếu có thể làm thay đổi mã hợp lệ. Ví dụ mã hàng 00125 và 125 có thể là hai mã khác nhau trong hệ thống nguồn.

### 7.2. Ngày, giờ và timezone

Kiểm tra:

- Định dạng nguồn: DD/MM/YYYY, MM/DD/YYYY, ISO 8601 hoặc định dạng khác.
- Trường là date hay timestamp.
- Timezone nguồn và timezone đích.
- Ngày nghiệp vụ so với thời điểm ghi nhận kỹ thuật.
- Ngày cuối tháng/năm, năm nhuận và thời điểm đổi timezone.
- Giá trị rỗng hoặc ngày mặc định bất hợp lệ.

Ví dụ, timestamp 2026-12-31T17:30:00Z có thể tương ứng ngày 01/01/2027 ở múi giờ UTC+7. Nếu trường đích là ngày chứng từ theo giờ địa phương, phải xác định quy tắc chuyển trước khi cắt phần ngày. Không chuyển timestamp thành date bằng cách bỏ timezone một cách máy móc.

### 7.3. Đơn vị tính (UOM)

Quy đổi UOM cần xác định:

- Đơn vị nguồn và đơn vị đích.
- Chiều quy đổi.
- Tỷ lệ quy đổi theo mặt hàng hay dùng chung.
- Quy tắc làm tròn và độ chính xác.
- Hiệu lực theo thời gian nếu quy cách đóng gói thay đổi.
- Đơn vị của số lượng và đơn giá có tương thích không.

Ví dụ 1 BOX = 12 EA:

\[
Q_{\text{EA}}=Q_{\text{BOX}}\times12
\]

Nếu nguồn có 15 BOX, số lượng đích là 180 EA. Nếu đơn giá nguồn là 960.000 VND/BOX, đơn giá tương đương là:

\[
P_{\text{EA}}=\frac{960.000}{12}=80.000\ \text{VND/EA}
\]

Giá trị dòng trước thuế/phí:

\[
15\times960.000=180\times80.000=14.400.000\ \text{VND}
\]

Phải kiểm tra cả số lượng, đơn giá và tổng dòng. Nếu chỉ quy đổi số lượng mà không quy đổi đơn giá tương ứng, giá trị giao dịch sẽ sai.

### 7.4. Tiền tệ, tỷ giá và làm tròn

Cần xác định:

- Currency code nguồn/đích.
- Đồng tiền giao dịch và đồng tiền hạch toán.
- Nguồn tỷ giá, ngày tỷ giá và loại tỷ giá.
- Quy tắc số chữ số thập phân.
- Làm tròn ở cấp đơn giá, dòng hay tổng chứng từ.
- Cách xử lý chênh lệch do làm tròn.

Không tự chọn tỷ giá hiện tại để chuyển lịch sử. Phải dùng tỷ giá và ngày hiệu lực theo chính sách kế toán được duyệt. Test các trường hợp nhiều dòng, chiết khấu, thuế và chênh lệch làm tròn theo mô hình ERP.

### 7.5. Mã trạng thái và enum

Mapping trạng thái cần dựa vào ý nghĩa nghiệp vụ, không dựa vào chữ cái:

| Mã nguồn | Ý nghĩa đã xác nhận | Trạng thái đích | Điều kiện |
|---|---|---|---|
| O | Đang mở | Open | Còn nghĩa vụ xử lý |
| P | Đã xử lý một phần | Partially Processed | Còn lượng/giá trị chưa hoàn tất |
| C | Hoàn tất | Closed | Đã hoàn thành theo quy tắc |
| X | Đã hủy | Cancelled | Có lý do và lịch sử hủy |
| H | Chưa xác định | Chưa mapping | Chờ owner xác nhận |

Bảng chỉ là ví dụ. Nếu nguồn dùng C với ý nghĩa “Confirmed” thay vì “Closed”, mapping phải theo định nghĩa thực tế. Trạng thái không rõ phải được quarantine hoặc chờ xác nhận, không gán mặc định.

### 7.6. Null, blank, zero và default

Phân biệt:

- NULL: không có giá trị.
- Blank: chuỗi rỗng hoặc chỉ có khoảng trắng.
- Zero: giá trị số bằng 0.
- Unknown: chưa biết hoặc chưa được xác nhận.
- Not applicable: không áp dụng.
- Default: giá trị do quy tắc chủ động gán.

Không đổi tất cả thành 0 hoặc chuỗi rỗng. Ví dụ số dư công nợ 0 khác với số dư chưa được nạp; ngày giao chưa biết khác với ngày 01/01/1900. Mỗi trường cần định nghĩa cách xử lý null/default và liệu có được phép tiếp tục nạp không.

## 8. Kiểm tra mapping master data

Master data là nền tảng để nạp giao dịch. Nếu mã tham chiếu sai, các batch đơn hàng, tồn kho và hóa đơn có thể thất bại hoặc liên kết sai.

### 8.1. Customer và Supplier

Mẫu nên bao gồm:

- Đối tượng đang hoạt động và đã ngừng.
- Một đối tượng có nhiều địa chỉ.
- Mã trùng hoặc gần trùng.
- Cùng tên nhưng khác pháp nhân.
- Thiếu mã số thuế hoặc thông tin bắt buộc theo policy.
- Người liên hệ có ký tự đặc biệt/Unicode.
- Điều khoản thanh toán hoặc hạn mức đặc biệt.
- Thông tin ngân hàng có yêu cầu kiểm soát riêng.

Kiểm tra khóa duy nhất theo đúng phạm vi: mã số thuế, quốc gia, pháp nhân, external ID hoặc quy tắc master data được duyệt. Không tự hợp nhất hai nhà cung cấp chỉ vì tên giống nhau.

### 8.2. Item và UOM

Mẫu nên có:

- Hàng tồn kho và hàng dịch vụ.
- Hàng theo lot/serial và hàng không theo dõi.
- Nhiều UOM và quy đổi.
- Hàng ngừng kinh doanh nhưng còn tồn hoặc chứng từ mở.
- Mã hàng có số 0 đầu/ký tự đặc biệt.
- Nhóm hàng và tài khoản kế toán khác nhau.
- Mã hàng trùng giữa pháp nhân hoặc hệ thống nguồn.

Kiểm tra item có đúng category, base UOM, tracking policy, valuation method và trạng thái sử dụng hay không. Một item tạo thành công nhưng sai policy lot/serial có thể gây lỗi ở kho sau go-live.

### 8.3. Organization, warehouse và chart of accounts

Kiểm tra:

- Pháp nhân, chi nhánh, kho, location và bin.
- Quan hệ kho thuộc pháp nhân nào.
- Mã tài khoản và chiều phân tích.
- Kỳ kế toán, tiền tệ và trạng thái mở/đóng.
- Mapping tài khoản nguồn sang tài khoản đích.
- Quy tắc tài khoản kiểm soát và tài khoản phụ.
- Đối tượng được phép giao dịch tại từng tổ chức.

Không chỉ kiểm tra mã tài khoản tồn tại. Cần xác nhận đúng bản chất tài khoản, chiều debit/credit, loại số dư và quy tắc báo cáo.

## 9. Kiểm tra mapping transaction data theo luồng nghiệp vụ

Giao dịch thường có quan hệ nhiều cấp và tác động đến tồn kho, công nợ, sổ cái. Kiểm tra mapping phải chạy qua một chuỗi nghiệp vụ đại diện, không chỉ nạp riêng từng bảng.

### 9.1. Procure-to-Pay (P2P)

Một mẫu P2P nên đi qua:

1. Nhà cung cấp và điều khoản thanh toán.
2. Mặt hàng/UOM và kho nhận.
3. Đơn mua header và line.
4. Phiếu nhận hàng hoặc số lượng nhận một phần.
5. Hóa đơn nhà cung cấp.
6. Đối chiếu đơn mua – nhận hàng – hóa đơn.
7. Công nợ và tài khoản kế toán nếu nằm trong phạm vi migration.

Kiểm tra các liên kết bằng source key/external ID, không chỉ bằng số hiển thị. Đơn mua đã nhận một phần cần giữ đúng số lượng đặt, nhận, còn lại và trạng thái.

### 9.2. Order-to-Cash (O2C)

Mẫu O2C nên kiểm tra:

- Khách hàng, địa chỉ và hạn mức.
- Đơn bán nhiều dòng.
- Giá, chiết khấu và tiền tệ.
- Giữ hàng và xuất kho.
- Giao hàng một phần.
- Hóa đơn và công nợ.
- Thanh toán hoặc số dư còn lại nếu thuộc phạm vi.

Kiểm tra không tạo hóa đơn hoặc giảm tồn sai chỉ vì trạng thái nguồn bị ánh xạ nhầm. Nếu đơn đã giao một phần, phải bảo toàn quantity ordered, delivered, invoiced và remaining theo định nghĩa ERP.

### 9.3. Inventory và warehouse

Mẫu nên bao gồm:

- Tồn đầu kỳ theo item × warehouse × location.
- Lot/serial, trạng thái chất lượng và đơn vị tính.
- Hàng đang giữ, hàng khả dụng, hàng đang chuyển.
- Số lượng âm hoặc chênh lệch nguồn.
- Điều chuyển kho và giao dịch chưa hoàn tất.
- Giá trị tồn và phương pháp định giá nếu nằm trong scope.

Tổng số lượng toàn công ty có thể khớp nhưng phân bổ sai kho hoặc sai lot. Đối soát theo đúng các chiều kiểm soát.

### 9.4. Finance và opening balances

Mẫu tài chính nên kiểm tra:

- Pháp nhân, tài khoản, kỳ và currency.
- Debit/credit, số dư đầu kỳ và số dư chi tiết.
- Công nợ theo khách hàng/nhà cung cấp.
- Fixed assets, depreciation và dimension nếu thuộc scope.
- Số dư ngoại tệ và quy đổi.
- Tài khoản kiểm soát và subledger reconciliation.

Không chỉ kiểm tra tổng debit bằng tổng credit. Cần đối chiếu từng tài khoản và chiều phân tích, đồng thời bảo đảm subledger khớp general ledger theo quy tắc kế toán được duyệt.

## 10. Ví dụ mapping end-to-end cho đơn mua và nhận hàng

**Tình huống giả định:** Công ty An Phú chuyển một đơn mua từ hệ thống cũ sang ERP. Nguồn ghi:

- Mã nhà cung cấp: SUP-017.
- Mã hàng: SKU-C.
- Kho nhận: WH-01.
- Số lượng đặt: 15 BOX.
- Đơn giá: 960.000 VND/BOX.
- Đã nhận: 10 BOX.
- Trạng thái đơn: P (đã nhận một phần).
- Ngày giao dự kiến: 20/12/2026.
- Quy đổi đã được data owner xác nhận: 1 BOX = 12 EA.

### 10.1. Mapping và expected output

| Trường nguồn | Giá trị nguồn | Trường đích | Expected output |
|---|---|---|---|
| Supplier Code | SUP-017 | Supplier External Reference | SUP-017 liên kết đúng supplier đích |
| Item Code | SKU-C | Item Number | SKU-C liên kết đúng item đích |
| Warehouse | WH-01 | Warehouse Code | WH-01 thuộc đúng pháp nhân |
| Ordered Qty | 15 BOX | Ordered Quantity | 180 EA |
| Received Qty | 10 BOX | Received Quantity | 120 EA |
| Open Qty | 5 BOX | Remaining Quantity | 60 EA |
| Unit Price | 960.000 VND/BOX | Unit Price | 80.000 VND/EA |
| Currency | VND | Transaction Currency | VND |
| Status | P | Document Status | Partially Received |
| Due Date | 20/12/2026 | Requested Receipt Date | 20/12/2026 theo ngày nghiệp vụ đã xác nhận |

### 10.2. Kiểm tra số lượng và giá trị

\[
Q_{\text{đặt}}=15\times12=180\ EA
\]

\[
Q_{\text{đã nhận}}=10\times12=120\ EA
\]

\[
Q_{\text{còn}}=180-120=60\ EA
\]

Giá trị đặt trước thuế/phí:

\[
15\times960.000=14.400.000\ VND
\]

Giá trị tương đương theo đơn vị đích:

\[
180\times80.000=14.400.000\ VND
\]

Kết quả cần xác nhận:
- Đơn mua vẫn là Partially Received.
- Đã nhận 120 EA và còn 60 EA.
- Phiếu nhận liên kết đúng dòng đơn mua.
- Không tạo thêm một phiếu nhận mới chỉ vì migration nạp lại trạng thái.
- Đơn giá và tổng tiền không thay đổi do quy đổi UOM.
- Kho WH-01 và supplier SUP-017 liên kết đúng đối tượng.
- Chứng từ có source reference để truy ngược.

Các con số là ví dụ minh họa; dự án phải xác nhận quy tắc UOM, giá, trạng thái và cách biểu diễn lượng còn lại theo đúng sản phẩm ERP.

## 11. Kiểm tra bằng mẫu ở staging trước khi nạp ERP

Nên có ít nhất một vòng transform trên vùng staging trước khi ghi vào hệ thống ERP đích.

~~~mermaid
flowchart TD
    A["Chọn mẫu nguồn theo rủi ro"] --> B["Lưu snapshot và source keys"]
    B --> C["Profiling và kiểm tra chất lượng"]
    C --> D["Áp mapping/transform version"]
    D --> E["Ghi kết quả staging"]
    E --> F["So expected với actual"]
    F --> G{"Đạt field, value, relation và business rule?"}
    G -- "Không" --> H["Ghi defect, xác định owner và sửa rule/dữ liệu"]
    H --> I["Tăng mapping version"]
    I --> D
    G -- "Có" --> J["Chủ dữ liệu/chủ quy trình xác nhận mẫu"]
    J --> K["Pilot batch nhỏ"]
    K --> L["Reconcile sau nạp"]
    L --> M{"Đạt tiêu chí go/no-go?"}
    M -- "Không" --> H
    M -- "Có" --> N["Phê duyệt nạp diện rộng"]
~~~

### 11.1. Phân biệt staging test với target load

- **Transform-only:** chạy mapping trên snapshot và tạo output kiểm thử, chưa ghi ERP.
- **Staging validation:** nạp vào vùng trung gian, kiểm tra schema, crosswalk, khóa và quan hệ.
- **Pilot load:** nạp một batch nhỏ vào môi trường đích được phê duyệt, có thể là UAT hoặc rehearsal production-like.
- **Bulk load:** nạp diện rộng sau khi pilot và tiêu chí nghiệm thu đạt.

Không dùng production làm nơi thử mapping ban đầu. Nếu bắt buộc phải thử production, cần phạm vi và dữ liệu được phê duyệt, phương án khôi phục, khóa giao dịch và kiểm soát riêng.

### 11.2. Kiểm tra trước và sau nạp

Trước nạp:
- Source count, checksum/snapshot, null/duplicate profile.
- Mapping version, crosswalk version và schema target.
- Expected totals và expected relationships.
- Dependency master data đã tồn tại.
- Danh sách reject/exception dự kiến.

Sau nạp:
- Target count và external key.
- Giá trị từng trường trọng yếu.
- Tổng số lượng/giá trị theo chiều nghiệp vụ.
- Quan hệ header-line và chứng từ tham chiếu.
- Trạng thái và quyền truy cập.
- Không có duplicate hoặc side effect ngoài dự kiến.
- Báo cáo lỗi và các ngoại lệ còn mở.

## 12. So sánh expected và actual một cách có hệ thống

Không nên chỉ nhìn file export đích rồi kết luận “trông đúng”. Hãy xây các assertion rõ ràng.

### 12.1. Kiểm tra cấp trường

- Giá trị đích đúng theo transform rule.
- Độ dài/kiểu dữ liệu không bị cắt hoặc ép sai.
- Null/blank/zero/default được xử lý đúng.
- Mã tham chiếu có tồn tại và thuộc đúng phạm vi.
- Ngày, timezone, UOM và currency đúng.
- Trường nhạy cảm không bị lộ ngoài phạm vi.

### 12.2. Kiểm tra cấp bản ghi

- External ID liên kết đúng source key.
- Không tạo duplicate.
- Bản ghi có trạng thái đúng.
- Quan hệ cha/con đúng.
- Trường audit/origin cho biết nguồn và lần migration.
- Bản ghi rejected không bị coi là loaded.

### 12.3. Kiểm tra cấp nghiệp vụ

- Có thể thực hiện luồng nghiệp vụ trên dữ liệu đã nạp.
- Trạng thái chứng từ và số lượng còn lại hợp lý.
- Báo cáo/tổng hợp cho kết quả đúng.
- Quyền truy cập đúng pháp nhân, chi nhánh, kho và vai trò.
- Tích hợp nhận đúng mã, trạng thái và số lượng.
- Giao dịch không phát sinh tác động lặp.

### 12.4. Kiểm tra tổng kiểm soát

Ví dụ với số lượng:

\[
N_{\text{source}}=N_{\text{loaded}}+N_{\text{rejected}}+N_{\text{skipped}}+N_{\text{unresolved}}
\]

Các nhóm phải loại trừ lẫn nhau theo định nghĩa báo cáo. Nếu một dòng bị reject và đồng thời bị tính vào skipped, tổng sẽ sai.

Với giá trị, đối soát theo:
- Pháp nhân.
- Currency.
- Kỳ.
- Tài khoản hoặc loại giao dịch.
- Kho/item/UOM đối với tồn.
- Customer/supplier đối với công nợ.
- Trạng thái và loại chứng từ.

Không chỉ so tổng toàn hệ thống. Sai lệch giữa hai kho hoặc hai tài khoản có thể bù trừ khi cộng chung.

## 13. Phân loại lỗi mapping và quản lý defect

Mỗi lỗi cần có mã, mức độ, owner, nguyên nhân, cách sửa và test hồi quy.

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Wrong field mapping | Địa chỉ thanh toán nạp vào địa chỉ giao hàng | Sửa source-to-target rule và kiểm tra luồng liên quan |
| Wrong transformation | 15 BOX không quy đổi thành 180 EA | Xác nhận UOM crosswalk, sửa công thức và test giá trị |
| Wrong code crosswalk | Trạng thái H bị map sang Closed khi thực tế là Hold | Business xác nhận nghĩa, cập nhật crosswalk |
| Missing reference | PO line tham chiếu supplier chưa nạp | Sửa dependency hoặc quarantine |
| Data quality | Mã nguồn trùng, trường bắt buộc trống | Data owner quyết định merge/sửa/reject |
| Date/time error | Ngày cuối kỳ lệch do timezone | Xác định date semantics và test ranh giới |
| Precision/rounding | Tổng dòng lệch do làm tròn | Chốt độ chính xác và điểm làm tròn |
| Relationship error | Header đúng nhưng line gắn sai PO | Sửa key mapping và kiểm tra liên kết |
| Status/lifecycle error | Đơn hủy thành đơn mở | Xác nhận state mapping và test trạng thái |
| Security/scope error | Dữ liệu pháp nhân E2 nạp vào E1 | Dừng batch, đánh giá phạm vi và sửa mapping tổ chức |

### 13.1. Severity

- **Critical:** sai dữ liệu tài chính/tồn kho diện rộng, lộ dữ liệu, sai pháp nhân hoặc tạo giao dịch không thể đảo an toàn.
- **High:** sai quan hệ chứng từ, sai trạng thái kiểm soát, sai UOM hoặc sai quyền có thể ảnh hưởng nhiều giao dịch.
- **Medium:** một nhóm trường/báo cáo bị sai nhưng có thể khoanh vùng và xử lý trước sử dụng.
- **Low:** lỗi hiển thị/metadata không làm thay đổi nghiệp vụ và có cách xử lý được phê duyệt.

Không dùng severity thấp chỉ vì số lượng record ít. Một bản ghi tài khoản ngân hàng hoặc một bút toán giá trị lớn vẫn có thể có tác động nghiêm trọng.

### 13.2. Defect record tối thiểu

- Defect ID và mapping ID/version.
- Sample ID/source key và entity.
- Expected/actual đã loại dữ liệu nhạy cảm không cần thiết.
- Loại lỗi, severity và quy trình bị ảnh hưởng.
- Nguyên nhân: rule, source quality, reference, dependency hay target config.
- Owner và người quyết định.
- Phương án sửa, version mới và ngày hiệu lực.
- Test case hồi quy và bằng chứng đóng.
- Ảnh hưởng đến mẫu đã test, pilot batch và dữ liệu đã nạp.

## 14. Sửa mapping và chạy lại mẫu hồi quy

Không sửa trực tiếp output mẫu rồi đánh dấu PASS. Phải sửa rule nguồn, tăng version và chạy lại toàn bộ mẫu bị ảnh hưởng.

Quy trình:
1. Ghi nhận defect và giữ nguyên input/actual ban đầu.
2. Xác định nguyên nhân gốc và phạm vi mapping bị ảnh hưởng.
3. Chủ dữ liệu/chủ quy trình xác nhận quy tắc đúng.
4. Sửa source-to-target mapping/crosswalk/transform.
5. Tăng mapping version và ghi effective date.
6. Chạy lại mẫu lỗi và các mẫu liên quan.
7. Chạy regression trên toàn bộ sample set, không chỉ dòng vừa sửa.
8. So expected/actual và kiểm tra tổng kiểm soát.
9. Cập nhật test evidence và phê duyệt.
10. Đánh giá lại các batch đã nạp theo version cũ; quyết định sửa, rerun hoặc bù trừ.

Ví dụ, thay đổi UOM mapping có thể ảnh hưởng cả item master, PO line, receipt, tồn kho và giá trị. Không chỉ retest dòng item; cần retest các quy trình sử dụng UOM đó.

## 15. Tiêu chí go/no-go trước nạp diện rộng

Không có một ngưỡng thành công chung cho mọi loại dữ liệu. Tiêu chí phải theo rủi ro và được phê duyệt trước khi thử.

### 15.1. Điều kiện tối thiểu

- Mỗi mapping trọng yếu có owner và version.
- Các nhánh rule đã có mẫu kiểm thử.
- Expected result được xác nhận độc lập.
- Không còn defect critical/high chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Không có sai lệch về pháp nhân, kho, quyền, UOM, currency, trạng thái hoặc quan hệ trọng yếu.
- Tổng count/value và các chiều đối soát khớp theo ngưỡng được duyệt.
- Các record reject/exception được giải thích, có owner và quyết định.
- Pilot batch thành công trong môi trường phù hợp.
- Rerun không tạo duplicate hoặc side effect lặp.
- Cutover, rollback/compensation và reconciliation plan sẵn sàng.
- Data owner, process owner, IT, kế toán/kho và người có thẩm quyền ký xác nhận theo phạm vi.

### 15.2. Quyết định

| Kết quả | Quyết định |
|---|---|
| Tất cả tiêu chí trọng yếu đạt, defect còn lại trong ngưỡng được duyệt, có bằng chứng | GO theo phạm vi đã phê duyệt |
| Có lỗi mapping có thể khoanh vùng, sửa được nhưng chưa chạy regression | NO-GO; sửa và test lại |
| Có sai lệch số dư/tồn kho, quan hệ, quyền hoặc trạng thái trọng yếu chưa giải thích | NO-GO |
| Source data chưa rõ định nghĩa hoặc owner chưa xác nhận | BLOCKED; làm rõ trước khi tiếp tục |
| Một số record exception được chấp nhận có kiểm soát, có owner/hạn xử lý và không ảnh hưởng điều kiện go-live | Có thể GO có điều kiện nếu đúng thẩm quyền |

Không dùng tỷ lệ khớp cao để bỏ qua một lỗi nghiêm trọng. Ví dụ, 99,99% dòng đúng vẫn không đủ nếu phần còn lại làm sai tài khoản thanh toán hoặc tồn kho của một mặt hàng trọng yếu.

## 16. Ví dụ: kiểm tra mapping trước khi nạp danh mục và giao dịch

Một pilot có thể tổ chức theo thứ tự:

1. Nạp thử pháp nhân, chi nhánh, kho và UOM.
2. Nạp thử supplier/customer/item và xác nhận khóa tham chiếu.
3. Nạp thử PO header/line và kiểm tra liên kết.
4. Nạp thử receipt một phần và đối chiếu số lượng.
5. Nạp thử invoice và kiểm tra matching.
6. Nạp thử số dư hoặc tồn đầu kỳ trong phạm vi được phê duyệt.
7. Chạy báo cáo và đối soát theo pháp nhân/kho/tài khoản.
8. Thử quyền truy cập trên bản ghi đã nạp.
9. Kiểm tra integration payload và trạng thái đích.
10. Chạy lại mẫu để chứng minh idempotency nếu quy trình cho phép.

Thứ tự thực tế phụ thuộc dependency và phạm vi migration. Không đưa giao dịch downstream vào trước khi master data và reference cần thiết đã được xác nhận.

## 17. Bài tập thực hành: kiểm tra mapping trước khi nạp đơn mua

### Đề bài

Một doanh nghiệp chuyển đơn mua từ hệ thống Legacy sang ERP. Mapping draft hiện có:

- Mã nhà cung cấp nguồn → Supplier External Reference.
- Mã hàng nguồn → Item Number.
- Mã kho nguồn → Warehouse Code.
- Số lượng đặt nguồn → Ordered Quantity.
- Số lượng nhận nguồn → Received Quantity.
- Mã trạng thái nguồn → Document Status.
- Ngày giao nguồn → Requested Receipt Date.

Bộ dữ liệu mẫu:

| Sample | Supplier | Item | Warehouse | Ordered | Received | UOM | Status | Due Date |
|---|---|---|---|---:|---:|---|---|---|
| S-01 | SUP-01 | SKU-A | WH-01 | 100 | 100 | EA | C | 10/12/2026 |
| S-02 | SUP-02 | SKU-B | WH-01 | 15 | 10 | BOX | P | 20/12/2026 |
| S-03 | SUP-03 | SKU-C | WH-02 | 50 | 0 | EA | O | 31/12/2026 |
| S-04 | SUP-04 | SKU-D | WH-99 | 20 | 0 | EA | O | 15/12/2026 |
| S-05 | SUP-05 | SKU-E | WH-01 | 30 | 0 | PAL | O | 18/12/2026 |
| S-06 | SUP-06 | SKU-F | WH-01 | 10 | 12 | EA | P | 19/12/2026 |

Thông tin đã được data owner xác nhận cho bài tập:

- C = Closed; P = Partially Received; O = Open.
- 1 BOX = 12 EA đối với SKU-B.
- PAL chưa có UOM mapping.
- WH-99 không tồn tại trong ERP đích.
- Với S-06, số nhận lớn hơn số đặt; cần điều tra, không tự sửa.
- S-02 có đơn giá nguồn 960.000 VND/BOX.
- Không xét thuế/phí và không giả định số lượng nhận vượt được chấp nhận.

**Yêu cầu:**

1. Xác định sample nào có thể PASS, sample nào phải REJECT/BLOCKED hoặc đưa vào exception.
2. Tính Ordered, Received và Remaining của S-02 theo EA.
3. Tính đơn giá tương đương theo EA và kiểm tra tổng giá trị S-02 có đổi không.
4. Nêu mapping hoặc reference cần sửa cho S-04 và S-05.
5. Giải thích vì sao S-06 không thể tự động coi là đã nhận đủ.
6. Đề xuất ít nhất sáu test case bổ sung trước pilot batch.
7. Nêu điều kiện để chủ dữ liệu/chủ quy trình ký GO.

### Tự đối chiếu

- **S-01:** có thể PASS nếu supplier/item/warehouse tồn tại và trạng thái C được xác nhận là Closed; cần kiểm tra ngày và quan hệ chứng từ.
- **S-02:** có thể PASS sau khi áp đúng UOM crosswalk và kiểm tra giá trị.
- **S-03:** có thể PASS nếu các master/reference tồn tại; trạng thái O là Open và ngày hợp lệ.
- **S-04:** BLOCKED/REJECT do WH-99 không tồn tại; cần xác định kho đúng, không tự đổi sang WH-01.
- **S-05:** REJECT hoặc quarantine do UOM PAL chưa có mapping; data owner phải xác nhận quy đổi trước khi nạp.
- **S-06:** EXCEPTION; số nhận 12 lớn hơn số đặt 10, cần kiểm tra nhận vượt, sai UOM hoặc dữ liệu nguồn. Không tự sửa số đặt/nhận hoặc coi là hoàn tất.

S-02:

\[
Q_{\text{đặt}}=15\times12=180\ EA
\]

\[
Q_{\text{nhận}}=10\times12=120\ EA
\]

\[
Q_{\text{còn}}=180-120=60\ EA
\]

Đơn giá theo EA:

\[
P_{\text{EA}}=\frac{960.000}{12}=80.000\ VND/EA
\]

Tổng giá trị:

\[
15\times960.000=14.400.000\ VND
\]

\[
180\times80.000=14.400.000\ VND
\]

Giá trị không đổi khi quy đổi đúng cả số lượng và đơn giá.

Test bổ sung có thể gồm:
- Mã supplier không tồn tại.
- Item thuộc pháp nhân khác.
- Warehouse hợp lệ nhưng không thuộc pháp nhân của đơn mua.
- UOM có quy đổi theo item và UOM không có mapping.
- Ngày giao ở cuối tháng/năm và timezone.
- Số lượng bằng 0, âm và nhận lớn hơn đặt.
- Trạng thái bị hủy hoặc mã trạng thái chưa biết.
- Duplicate PO number/source key.
- Đơn nhiều dòng có header/line relationship.
- Chạy lại cùng sample để kiểm tra không tạo duplicate.

GO chỉ khi crosswalk, UOM, trạng thái, khóa và dependency được owner xác nhận; các sample trọng yếu đạt; S-04/S-05 được xử lý hoặc có quyết định ngoại lệ hợp lệ; S-06 được điều tra; expected/actual và tổng kiểm soát khớp; pilot load và reconciliation đạt; các bên chịu trách nhiệm ký xác nhận.

## 18. Bằng chứng cần lưu cho mapping test

Một bộ hồ sơ mapping test nên có:

- Source snapshot ID, checksum và thời điểm lấy dữ liệu.
- Data profile và danh sách chất lượng/ngoại lệ.
- Source-to-target mapping specification và version.
- Crosswalk/reference table và người phê duyệt.
- Sample set, tiêu chí chọn mẫu và coverage theo rule.
- Expected result được xác nhận độc lập.
- Actual transform output và target record IDs.
- So sánh field/value/relationship/business outcome.
- Defect log, severity, owner, quyết định và regression evidence.
- Count/value reconciliation và báo cáo reject.
- Kết quả pilot load, rerun/idempotency và rollback rehearsal nếu thuộc phạm vi.
- Sign-off của data owner, process owner và các bộ phận liên quan.
- Quyết định GO/NO-GO, scope được phép và các ngoại lệ còn mở.

Bằng chứng cần được lưu ở nơi được tổ chức phê duyệt, có quyền truy cập và thời hạn lưu. Không đưa dữ liệu cá nhân, credential hoặc thông tin tài chính nhạy cảm vào tài liệu chia sẻ rộng nếu không cần.

## 19. Checklist trước khi nạp diện rộng

1. **Source profile:** đã hiểu phân bố, null, duplicate, định dạng, reference và ngoại lệ của dữ liệu nguồn?
2. **Mapping specification:** mỗi trường có định nghĩa, nguồn, đích, transform, owner và version?
3. **Business meaning:** trạng thái, UOM, currency, date và mã tổ chức đã được chủ nghiệp vụ xác nhận?
4. **Crosswalk:** bảng mã tham chiếu có đầy đủ, duy nhất, có hiệu lực và được phê duyệt?
5. **Data cleansing:** quy tắc sửa/chuẩn hóa có bảo toàn ý nghĩa và có audit?
6. **Sample coverage:** có happy path, boundary, null, invalid, duplicate, dependency, high-risk và legacy exception?
7. **Expected result:** kết quả mong đợi được xây dựng độc lập và có người xác nhận?
8. **Field validation:** kiểu, độ dài, null, default, precision, timezone và UOM đã kiểm tra?
9. **Relationship:** header-line, master-transaction và source-target keys liên kết đúng?
10. **Business validation:** P2P/O2C/inventory/finance chạy được trên mẫu đại diện?
11. **Security:** pháp nhân, chi nhánh, kho, trường nhạy cảm và quyền truy cập đúng?
12. **Reconciliation:** count, key, value, status và quan hệ khớp theo từng chiều?
13. **Defects:** lỗi critical/high đã đóng; ngoại lệ có owner và phê duyệt?
14. **Regression:** mọi thay đổi mapping đã tăng version và chạy lại mẫu liên quan?
15. **Pilot:** batch nhỏ đã nạp, đối soát và thử rerun an toàn?
16. **Cutover:** dependency, rollback/compensation, checkpoint và người quyết định đã sẵn sàng?
17. **Sign-off:** data owner, process owner, kế toán/kho, IT và quản lý cutover đã ký đúng phạm vi?

## Ghi nhớ

Mapping dữ liệu ERP phải được kiểm tra bằng **mẫu nghiệp vụ có expected result độc lập**, bao phủ cả luồng bình thường, giá trị biên, dữ liệu thiếu/sai, dependency và ngoại lệ có rủi ro. Đặc tả source-to-target phải nêu rõ ý nghĩa trường, crosswalk, transformation, null/default, khóa và quan hệ. Sau khi chạy mẫu, so sánh field, value, status, relationship và kết quả nghiệp vụ; sửa rule phải tăng version và chạy regression. Chỉ chuyển sang pilot rồi bulk load khi chủ dữ liệu và chủ quy trình xác nhận bằng chứng, tổng kiểm soát khớp, lỗi trọng yếu đã xử lý và phương án đối soát/khôi phục sẵn sàng.
