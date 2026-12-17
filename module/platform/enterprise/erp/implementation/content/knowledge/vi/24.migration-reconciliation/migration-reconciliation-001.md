# Đối chiếu số bản ghi, khóa chính và quan hệ tham chiếu

## 1. Mục tiêu đối soát cấu trúc sau migration

Trong dự án **ERP_IMPLEMENTATION**, dữ liệu được chuyển từ hệ thống nguồn sang ERP đích qua nhiều batch và nhiều nhóm đối tượng. Sau khi nạp, nhóm triển khai phải chứng minh dữ liệu đích phản ánh đúng phạm vi nguồn, mỗi bản ghi được nhận diện chính xác, các quan hệ tham chiếu không bị đứt và không có bản ghi bị nhân đôi hoặc gắn nhầm đối tượng.

Ba lớp kiểm tra nền tảng của đối soát cấu trúc là:

- **Số bản ghi (record count):** xác nhận số lượng bản ghi trong phạm vi nguồn và đích, theo loại, trạng thái, pháp nhân hoặc batch.
- **Khóa chính/khóa định danh (primary/business key):** xác nhận mỗi đối tượng có một định danh duy nhất, mapping nguồn–đích chính xác và không có va chạm do chuẩn hóa.
- **Quan hệ tham chiếu (referential integrity):** xác nhận bản ghi con trỏ đúng bản ghi cha, đúng pháp nhân và đúng đối tượng nghiệp vụ.

Ba lớp này phải được kiểm tra cùng nhau. Hai hệ thống có thể có cùng số lượng khoản phải thu và tổng tiền, nhưng các khoản có thể bị gắn nhầm khách hàng. Tổng số bản ghi và tổng giá trị vẫn khớp không đủ để kết luận migration đúng.

Trong CD-09, hai mã khách A-09 và B-09 bị rút thành cùng khóa 09 trong bước chuẩn hóa. Bảng mapping sau đó ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A. Tổng AR vẫn là 130 triệu đồng, bảng cân đối thử vẫn cân, nhưng khoản quá hạn thuộc sai đối tác. Đây là ví dụ điển hình cho lý do phải đối soát theo khóa và quan hệ, không chỉ theo tổng.

Sau bài học, người học có thể:

1. Xác định phạm vi và cách đếm bản ghi có thể so sánh giữa nguồn và đích.
2. Phân biệt khóa kỹ thuật, khóa nghiệp vụ và khóa mapping.
3. Phát hiện trùng, thiếu, thừa và va chạm khóa do chuẩn hóa.
4. Kiểm tra quan hệ cha–con và liên kết chứng từ.
5. Phân tích sai lệch dù tổng số lượng hoặc tổng tiền vẫn khớp.
6. Sửa mapping, chạy lại có kiểm soát và chứng minh không nạp trùng.
7. Lập báo cáo đối soát và bằng chứng để data owner ký xác nhận.

## 2. Phạm vi và nguyên tắc đối soát

### 2.1. Xác định đúng phạm vi so sánh

Trước khi đếm, phải xác định hai tập dữ liệu có cùng phạm vi hay không:

| Thuộc tính phạm vi | Câu hỏi cần trả lời |
|---|---|
| Hệ thống nguồn/đích | Đang so sánh đúng instance, tenant và pháp nhân nào? |
| Mốc dữ liệu | Cutoff, thời điểm extract và thời điểm load là khi nào? |
| Trạng thái | Có bao gồm bản ghi active, inactive, closed, cancelled, draft hoặc archived không? |
| Loại đối tượng | Có cùng loại master, open item hoặc transaction không? |
| Bộ lọc | Có cùng điều kiện ngày, kỳ, công ty, kho và trạng thái không? |
| Phiên bản mapping | Hai phía đang dùng đúng mapping version đã phê duyệt không? |
| Đơn vị và tiền tệ | Số lượng, giá trị và quy đổi đang ở cùng đơn vị/currency chưa? |
| Delta | Bản ghi sau cutoff được tách riêng hay đã cộng vào tập so sánh? |

Không so tổng số bản ghi nguồn tại 20:00 với đích sau khi đã nhận thêm delta mà không tách phần phát sinh. Với CD-09, nguồn CT09 được chốt lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Mọi báo cáo đối soát số dư cutoff phải dùng đúng mốc này. Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 là giao dịch sau cutoff, phải theo dõi riêng và không được cộng vào ảnh chốt 20:00.

### 2.2. Định nghĩa một bản ghi được tính là gì

Một số đối tượng có thể có nhiều dòng kỹ thuật nhưng chỉ một đối tượng nghiệp vụ. Ví dụ, một hóa đơn có header và nhiều invoice line; một đối tác có nhiều địa chỉ; một sản phẩm có nhiều đơn vị tính hoặc nhiều tổ chức sở hữu. Cần xác định đơn vị đếm:

- Đếm header hay đếm từng dòng?
- Đếm đối tượng duy nhất hay đếm phiên bản?
- Bản ghi inactive có nằm trong phạm vi không?
- Bản ghi bị reject/quarantine có được tính vào tổng nguồn đã trích xuất không?
- Một đối tượng được chia thành nhiều target record do khác pháp nhân có được xem là một hay nhiều?

Mỗi báo cáo phải ghi rõ grain (mức hạt) và điều kiện lọc. Không so số header nguồn với số dòng đích rồi kết luận thiếu dữ liệu.

### 2.3. Ba nguyên tắc không được bỏ qua

1. **Cùng phạm vi, cùng grain, cùng mốc:** mọi so sánh phải có định nghĩa thống nhất.
2. **Khóa trước tổng:** kiểm tra danh tính và quan hệ trước khi kết luận số lượng/giá trị đúng.
3. **Không dung sai cho sai khóa trên khoản mở:** trong CD-09, không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử.

Đối với số tiền tổng hợp, dung sai làm tròn chỉ được áp dụng nếu chính sách kế toán và phương pháp quy đổi cho phép. Không dùng dung sai tiền để bỏ qua việc một khoản 80 triệu bị gắn nhầm khách hàng.

## 3. Phân biệt khóa chính, khóa nghiệp vụ và khóa mapping

### 3.1. Khóa chính ở hệ thống đích

Khóa chính (primary key) là định danh kỹ thuật duy nhất của một bản ghi trong cơ sở dữ liệu hoặc API đích. ERP có thể sinh ID nội bộ mới khi nạp dữ liệu. Khóa này thường không giống mã nguồn.

Ví dụ, nhà cung cấp có source key SUP-00871 được tạo thành target ID V-00128. Target ID chỉ duy nhất trong phạm vi mà sản phẩm quy định; không được tự suy ra target ID từ tên hiển thị.

### 3.2. Khóa nghiệp vụ

Khóa nghiệp vụ (business key) là tập trường nhận diện một đối tượng theo quy tắc nghiệp vụ. Ví dụ, một hóa đơn có thể được nhận diện bởi pháp nhân nhận, mã số thuế nhà cung cấp, loại hóa đơn, ký hiệu/series và số hóa đơn. Một mặt hàng có thể được nhận diện bởi mã hàng trong phạm vi công ty hoặc tenant.

Khóa nghiệp vụ phải được định nghĩa theo loại đối tượng và chính sách. Không có một khóa ghép dùng chung cho khách hàng, hóa đơn, tài sản và giao dịch kho.

### 3.3. Khóa nguồn và khóa migration

| Khóa | Vai trò | Ví dụ |
|---|---|---|
| Source key | Định danh bản ghi ở hệ thống nguồn. | AR-01 |
| Target key | Định danh đối tượng sau khi tạo ở ERP đích. | BP-A |
| Business key | Trường nghiệp vụ dùng nhận diện đối tượng. | Mã khách A-09 trong phạm vi pháp nhân |
| Migration/external key | Khóa ổn định để nối nguồn với đích và hỗ trợ retry. | CT09:AR-01 |
| Technical primary key | ID nội bộ do ERP đích quản lý. | ID đối tượng do hệ thống sinh |

Mapping phải lưu source key, target key và business key đã được xác minh. Không thay thế source key bằng target ID vì cần truy ngược dữ liệu nguồn và chạy lại batch an toàn.

### 3.4. Khóa ghép và phạm vi duy nhất

Một mã có thể chỉ duy nhất trong một pháp nhân hoặc một hệ thống. Ví dụ, mã khách 100 có thể tồn tại ở hai company độc lập. Vì vậy, khóa nghiệp vụ có thể cần ghép company/tenant với mã đối tượng.

Trước khi thiết kế kiểm tra uniqueness, xác định:

- Phạm vi duy nhất: toàn tenant, từng pháp nhân hay từng loại đối tượng.
- Trường cấu thành khóa và thứ tự/định dạng.
- Quy tắc chữ hoa/thường, dấu, khoảng trắng, ký tự đặc biệt và số 0 đầu.
- Có cho phép tái sử dụng mã sau khi đối tượng inactive không.
- Có trường hợp hợp pháp dùng chung một mã không.

Không loại bỏ số 0 đầu hoặc dấu phân cách chỉ vì muốn chuẩn hóa cho dễ so sánh. Một phép chuẩn hóa sai có thể biến hai đối tượng khác nhau thành cùng khóa.

## 4. Đối soát số lượng bản ghi

### 4.1. Đếm tổng theo loại và trạng thái

Đếm tổng là bước đầu để phát hiện thiếu/thừa quy mô lớn. Tuy nhiên, tổng cần được phân rã:

- Theo loại đối tượng: customer, supplier, item, invoice, asset.
- Theo pháp nhân, company, warehouse hoặc business unit.
- Theo trạng thái: active/inactive, open/closed, posted/unposted, rejected/quarantine.
- Theo kỳ/ngày hiệu lực và batch.
- Theo nguồn hoặc nhóm dữ liệu.

Ví dụ báo cáo AR cần có số khoản mở theo từng BP và trạng thái, không chỉ một dòng “2 khoản, 130 triệu”.

### 4.2. Công thức kiểm tra số lượng

Gọi:

- S là tập khóa nguồn trong phạm vi đã chốt.
- T là tập khóa đích đã được mapping.
- M là tập cặp source key–target key hợp lệ.

Các phép đo:

- Thiếu ở đích: khóa nguồn không có mapping/target hợp lệ.
- Thừa ở đích: bản ghi đích không có source key hợp lệ trong phạm vi migration.
- Trùng: một khóa nguồn tạo nhiều target record trái thiết kế, hoặc nhiều source record bị gộp vào một target khi không được phép.
- Reject: bản ghi bị từ chối có lý do và chưa được nạp.
- Quarantine: bản ghi đang chờ người có thẩm quyền phân loại.

Không gộp reject và quarantine vào “đã nạp thành công”. Báo cáo phải tách rõ số lượng nguồn, số hợp lệ, số thành công, số bị từ chối, số chờ xử lý và số bản ghi đích đã xác minh.

### 4.3. Vì sao tổng số lượng có thể che lỗi?

Giả sử nguồn có hai khoản AR: 80 triệu và 50 triệu. Đích cũng có hai khoản: 80 triệu và 50 triệu. Tổng số dòng là hai, tổng tiền là 130 triệu ở cả hai phía. Nhưng nếu target mapping bị hoán đổi BP-A/B, cả count và sum đều khớp.

Do đó, sau count phải kiểm tra set equality theo khóa và đối chiếu thuộc tính từng bản ghi. Đừng kết luận “100% thành công” chỉ từ tỷ lệ count.

## 5. Kiểm tra khóa duy nhất và va chạm do chuẩn hóa

### 5.1. Các lỗi khóa thường gặp

- Hai mã nguồn khác nhau bị rút gọn thành cùng một khóa.
- Bỏ số 0 đầu khiến 009 và 09 trở thành một.
- Xóa dấu gạch hoặc ký tự phân cách làm hai mã khác nhau bị nhập làm một.
- Chuẩn hóa chữ hoa/thường không phù hợp với quy tắc phân biệt mã.
- Loại dấu tiếng Việt hoặc khoảng trắng không đúng cách.
- Cắt chuỗi theo giới hạn độ dài làm mất phần phân biệt ở cuối.
- Dùng tên thay cho mã ổn định.
- Mapping thủ công đảo target key giữa hai đối tượng.

### 5.2. Kiểm tra collision trước khi nạp

Trước khi dùng hàm normalize:

1. Giữ nguyên giá trị nguồn.
2. Tạo thêm cột normalized key, không ghi đè source key.
3. Nhóm theo normalized key để tìm nhóm có hơn một source key.
4. Hiển thị tất cả source key, business key và thuộc tính nhận diện.
5. Yêu cầu data owner quyết định giữ riêng, đổi quy tắc hoặc gộp có phê duyệt.
6. Lưu quy tắc chuẩn hóa và kết quả kiểm tra.

Ví dụ CD-09: A-09 và B-09 bị rút thành 09. Hai mã khác nhau nhưng cùng normalized key. Đây là collision cần chặn trước khi lập mapping. Không được tự chọn một khách hàng làm đại diện hoặc gộp hai khoản phải thu.

### 5.3. Không dùng chuẩn hóa để thay đổi danh tính

Chuẩn hóa chỉ hỗ trợ so sánh và tìm ứng viên. Nó không được tự thay đổi khóa nguồn hay quyết định hai đối tượng là một. Nếu business key không còn duy nhất sau chuẩn hóa, phải dùng thêm trường nhận diện đã được phê duyệt như pháp nhân, mã số thuế hoặc source system ID.

## 6. Đối soát mapping nguồn – đích

### 6.1. Bảng mapping phải có khả năng truy vết

| Trường | Mục đích |
|---|---|
| Source system | Xác định hệ thống nguồn. |
| Source object/type | Xác định loại bản ghi. |
| Source key | Khóa nguồn ổn định. |
| Source business key | Mã nghiệp vụ và phạm vi nguồn. |
| Target object/type | Loại đối tượng đích. |
| Target key/ID | Định danh đối tượng đích. |
| Target business key | Mã nghiệp vụ sau chuyển đổi. |
| Mapping rule/version | Quy tắc và phiên bản mapping. |
| Batch/run ID | Lượt nạp tạo ra mapping. |
| Status | Mapped, rejected, quarantined, corrected hoặc verified. |
| Reviewer/evidence | Người xác nhận và bằng chứng. |

### 6.2. Kiểm tra một-một, một-nhiều và nhiều-một

Không phải mọi mapping đều là một-một:

- **Một-một:** một supplier nguồn sang một supplier đích; là trường hợp phổ biến khi giữ nguyên danh tính.
- **Một-nhiều:** một đối tượng nguồn tách thành nhiều đối tượng đích do phân chia pháp nhân hoặc tổ chức. Phải có quy tắc và tiêu chí phân bổ rõ.
- **Nhiều-một:** nhiều mã nguồn được hợp nhất thành một đối tượng đích. Chỉ được làm khi chủ dữ liệu xác nhận chúng thực sự cùng một đối tượng và mọi giao dịch phụ thuộc được xử lý.

Với open items tài chính, không được gộp hoặc tách tùy tiện vì tổng tiền có thể đúng nhưng quyền sở hữu, hạn thanh toán và đối tượng chịu trách nhiệm sẽ sai.

### 6.3. Đối chiếu hai chiều

Kiểm tra từ nguồn sang đích:

- Mỗi source key trong phạm vi có đúng mapping hoặc trạng thái reject/quarantine được giải thích.
- Target key tồn tại và đúng loại đối tượng.
- Thuộc tính quan trọng khớp.

Kiểm tra từ đích về nguồn:

- Mỗi target record do migration tạo có source reference.
- Không có bản ghi đích thừa hoặc không rõ nguồn gốc.
- Một source key không tạo nhiều target record ngoài thiết kế.
- Mapping không trỏ tới target đã bị xóa, thay thế hoặc thuộc sai pháp nhân.

Chỉ kiểm tra một chiều có thể bỏ sót bản ghi thừa hoặc mapping bị đảo.

## 7. Kiểm tra quan hệ tham chiếu

### 7.1. Quan hệ cha–con

Một bản ghi con thường tham chiếu bản ghi cha:

| Bản ghi con | Bản ghi cha cần có | Lỗi nếu sai |
|---|---|---|
| PO header/line | Company, supplier, item, currency, payment term. | Đơn mua không thuộc đúng pháp nhân/đối tác hoặc thiếu mặt hàng. |
| GR line | PO line, item, warehouse, UOM. | Nhận hàng không gắn đúng đơn mua/kho. |
| AP invoice | Supplier, PO/GR nếu bắt buộc, tax, currency, GL period. | Hóa đơn gắn nhầm đối tác hoặc không đối chiếu được. |
| AR open item | Customer/BP, invoice, payment term, currency. | Khoản phải thu gắn nhầm khách hoặc sai tuổi nợ. |
| Inventory balance | Item, warehouse, location, lot/serial, UOM. | Tồn kho không xác định được nơi và đơn vị sở hữu. |
| Fixed asset balance | Asset master, asset class, ledger/account. | Số dư không liên kết được tài sản và khấu hao. |
| Bank balance | Bank account, currency, statement/reference. | Số dư không thể đối chiếu với sao kê. |

### 7.2. Kiểm tra tham chiếu mồ côi

Orphan record là bản ghi con có khóa tham chiếu tới bản ghi cha không tồn tại hoặc không hợp lệ. Các phép kiểm tra cần gồm:

- PO tham chiếu supplier không tồn tại.
- GR tham chiếu PO line không có trong đích.
- Invoice tham chiếu BP hoặc tax code không hợp lệ.
- Inventory balance tham chiếu item/warehouse/location thiếu.
- Open item tham chiếu account/period không tồn tại hoặc không hiệu lực.

Không chỉ kiểm tra target ID tồn tại. Cần xác minh target ID đúng loại, đúng phạm vi pháp nhân và đúng trạng thái hiệu lực.

### 7.3. Kiểm tra tính toàn vẹn theo ngữ nghĩa

Một foreign key hợp lệ về kỹ thuật vẫn có thể sai về nghiệp vụ. Ví dụ, invoice có target BP tồn tại nhưng thuộc pháp nhân khác; GR có warehouse hợp lệ nhưng không phải kho nhận của PO; asset có account tồn tại nhưng account không phù hợp asset class.

Vì vậy, kiểm tra tham chiếu gồm:

1. Tồn tại: đối tượng cha có trong đích.
2. Đúng loại: khóa trỏ tới đúng loại object.
3. Đúng phạm vi: company, tenant, currency hoặc warehouse phù hợp.
4. Đúng trạng thái: đối tượng cha đang hiệu lực tại ngày giao dịch.
5. Đúng quan hệ: cặp cha–con được phép theo rule nghiệp vụ.

~~~mermaid
flowchart TD
    A["Bản ghi nguồn"] --> B["Mapping source key -> target key"]
    B --> C{"Target record tồn tại?"}
    C -->|Không| X["Missing / Reject / Quarantine"]
    C -->|Có| D{"Đúng loại và phạm vi?"}
    D -->|Không| Y["Sai mapping hoặc sai pháp nhân"]
    D -->|Có| E{"Quan hệ cha-con hợp lệ?"}
    E -->|Không| Z["Orphan / Semantic reference error"]
    E -->|Có| F["Đối soát thuộc tính và trạng thái"]
    F --> G["Verified"]
~~~

## 8. Đối soát quan hệ tài chính và dữ liệu CD-09

### 8.1. Danh sách đối tượng và khóa đúng

CD-09 dùng công ty CT09, tiền tệ VND, cutoff **20:00 ngày 30/09/2026 theo giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các số tiền tính bằng triệu đồng.

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Thuộc tính phải đối chiếu |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 thuần | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Số dư đã đối chiếu sao kê |

Đây là các đối tượng được cung cấp trong tình huống. Không suy diễn rằng toàn bộ hệ thống chỉ có đúng từng ấy bản ghi. Khi lập báo cáo thực tế, phải dùng phạm vi và số lượng đầy đủ của nguồn.

### 8.2. Đối soát số lượng và giá trị theo đối tượng

| Miền | Kiểm tra số lượng/định danh | Kiểm tra giá trị/thuộc tính |
|---|---|---|
| AR | Có hai source key AR-01, AR-02; mỗi khóa có đúng một target mapping. | 80 cho BP-A, 50 cho BP-B; đúng hạn thanh toán và trạng thái quá hạn. |
| AP | AP-01 có đúng một mapping tới BP-C. | 70, trạng thái chưa thanh toán. |
| Inventory | ST-01 liên kết đúng PL1/K01/M01/L01. | 100 chiếc, 600.000 đồng/chiếc, tổng 60 triệu. |
| Fixed asset | FA-01 liên kết đúng TS-01. | Nguyên giá 120, hao mòn 30, giá trị thuần 90. |
| Bank | BK-01 liên kết đúng NH-01. | 40, trạng thái đã đối chiếu sao kê. |

Đối với tài sản, phải phân biệt dòng đối tượng có giá trị thuần 90 với các dòng GL nguyên giá 120 và hao mòn 30. Đối với tồn kho, không chỉ so tổng 60 mà phải xác minh 100 chiếc thuộc đúng mã hàng, kho, vị trí và đơn vị.

### 8.3. Đối soát bảng cân đối thử

| Nhóm tài khoản | Nợ (triệu VND) | Có (triệu VND) |
|---|---:|---:|
| Phải thu khách hàng | 130 | – |
| Tồn kho | 60 | – |
| Nguyên giá tài sản cố định | 120 | – |
| Tiền gửi ngân hàng | 40 | – |
| Hao mòn lũy kế | – | 30 |
| Phải trả nhà cung cấp | – | 70 |
| Vốn | – | 250 |
| **Tổng** | **350** | **350** |

TB cân bằng là một điều kiện cần nhưng chưa đủ. Đối soát cấu trúc phải tiếp tục đến từng source key, target key, đối tác, chứng từ, hạn thanh toán và quan hệ.

## 9. Phân tích lỗi R1: tổng đúng nhưng mapping sai

### 9.1. Nguyên nhân

Trong lượt R1, bước chuẩn hóa sai đã rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng hai khoản bị hoán đổi:

- AR-01 trị giá 80 triệu, thuộc khách A-09, bị gắn sang BP-B thay vì BP-A.
- AR-02 trị giá 50 triệu, thuộc khách B-09, bị gắn sang BP-A thay vì BP-B.

Hệ thống vẫn có hai khoản phải thu, tổng 130 triệu và sổ cái vẫn cân. Nhưng mỗi đối tác có số dư sai và khoản quá hạn thuộc sai khách hàng.

### 9.2. Bảng chênh lệch theo quy ước đích trừ nguồn

| Đối tác | Số dư nguồn đúng | Số dư R1 trên đích | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **-30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Hai chênh lệch triệt tiêu nhau ở cấp tổng. Đây là lý do báo cáo chỉ so tổng AR 130 không phát hiện được lỗi.

### 9.3. Tác động nghiệp vụ

- BP-A bị thiếu 30 triệu và khoản quá hạn AR-01 không nằm trên đúng khách hàng.
- BP-B bị thừa 30 triệu và nhận nhầm trạng thái quá hạn.
- Nhân viên thu hồi công nợ có thể liên hệ sai đối tác.
- Báo cáo tuổi nợ, hạn thanh toán, hạn mức tín dụng và đánh giá rủi ro khách hàng sai.
- Nếu thu tiền, cấn trừ hoặc gửi nhắc nợ trên dữ liệu R1, các giao dịch tiếp theo có thể gắn nhầm đối tượng.

Vì vậy, không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào trong bài thử. Không thể chấp nhận R1 chỉ vì TB cân.

### 9.4. Kiểm tra nào phải phát hiện lỗi?

1. So sánh mapping từng source key với target key đúng.
2. So số dư theo từng BP, không chỉ tổng tài khoản.
3. So số hóa đơn/chứng từ, hạn thanh toán và trạng thái.
4. So nhóm tuổi nợ, đặc biệt khoản quá hạn.
5. So mỗi source key có đúng một target record.
6. Kiểm tra log chuẩn hóa và thay đổi mapping thủ công.

## 10. Sửa R1, chạy R2 và kiểm chứng không nạp trùng

### 10.1. Trình tự xử lý

1. Dừng các batch phụ thuộc vào mapping khách hàng sai.
2. Giữ nguyên nhật ký R1, payload, mapping sai và báo cáo chênh lệch.
3. Đánh dấu rõ AR-01 và AR-02 là hai dòng sai; không xóa dấu vết.
4. Sửa mapping: AR-01 → BP-A; AR-02 → BP-B.
5. Dùng thủ tục đặt lại hoặc đảo hợp lệ trong môi trường thử trước lượt R2.
6. Xác minh các dòng sai của R1 đã được xử lý, không còn khoản cũ nằm chồng.
7. Chạy lại cùng đầu vào trong R2.
8. Kiểm tra R2 có đúng một dòng cho từng khóa nguồn.
9. Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

Không nạp chồng hai khoản mới lên hai khoản R1 sai. Không sửa số dư tổng bằng bút toán tay để che lỗi mapping. Phải sửa nguyên nhân và chứng minh quan hệ nguồn–đích đã đúng.

### 10.2. Kiểm tra số dòng sau R2

Với hai khoản AR được cung cấp:

| Source key | Target key mong đợi | Số dòng target hợp lệ | Kết quả |
|---|---|---:|---|
| AR-01 | BP-A | 1 | Pass khi duy nhất và đúng thuộc tính |
| AR-02 | BP-B | 1 | Pass khi duy nhất và đúng thuộc tính |

Tổng số dòng là hai không đủ. Phải kiểm tra từng dòng, target key, giá trị, ngày đến hạn và trạng thái. Nếu AR-01 xuất hiện hai lần trên BP-A nhưng AR-02 bị thiếu, tổng dòng vẫn có thể bằng hai nhưng mapping vẫn sai.

### 10.3. Hai phương án thử và nhật ký riêng

CD-09 yêu cầu hai phương án có công cụ và nhật ký riêng. Mỗi phương án phải có run ID, phiên bản công cụ, đầu vào, mapping version, batch log và kết quả đối soát riêng. Không trộn nhật ký của hai phương án thành một kết quả không thể truy vết.

Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi để sửa R1. Trong môi trường thử, dùng thủ tục reset hoặc đảo hợp lệ theo phương án đang diễn tập; lưu log trước/sau và xác nhận trạng thái trước khi chạy R2. Quy trình sửa lỗi trên môi trường thử không được biến thành hướng dẫn nạp chồng dữ liệu vào hệ thống đã go-live.

## 11. Nhánh thử riêng: BP-B thiếu trường bắt buộc

Ngoài lượt R2 chuẩn, CD-09 yêu cầu một nhánh thử riêng để kiểm tra bản ghi bị từ chối và thứ tự tải lại.

### 11.1. Tạo tình huống reject

1. Dùng bản ghi AR-02 có mapping đúng tới BP-B.
2. Bỏ trường bắt buộc của BP-B trong dữ liệu đầu vào của nhánh thử.
3. Chạy bước validation/nạp theo công cụ thử.
4. Xác nhận bản ghi bị từ chối với mã lỗi và tên trường thiếu.
5. Kiểm tra không có khoản phải thu một phần, không có target record gắn nhầm BP-A và không phát sinh journal.
6. Ghi source key AR-02, batch/run ID, thời điểm, payload version và reject reason.

### 11.2. Sửa và tải lại đúng thứ tự

1. Bổ sung trường bắt buộc bằng dữ liệu đã được xác minh và phê duyệt.
2. Xác nhận BP-B và mọi dữ liệu chủ tiền đề đã tồn tại, đúng phạm vi.
3. Retry riêng AR-02 theo source key ổn định; không chạy lại toàn bộ batch đã thành công.
4. Kiểm tra AR-02 được tạo đúng một lần trên BP-B.
5. Đối chiếu 50 triệu, hạn 12/10 và trạng thái chưa đến hạn.
6. Lưu reject log, payload sửa, retry log và bằng chứng xác nhận.

Không chuyển lỗi thiếu trường thành warning để đạt tỷ lệ nạp cao. Nếu bản ghi bị từ chối, phải giữ trạng thái reject đến khi dữ liệu được sửa hợp lệ.

## 12. Thiết kế báo cáo đối soát

### 12.1. Báo cáo tổng hợp

Báo cáo tổng hợp cần có:

| Chỉ tiêu | Ý nghĩa |
|---|---|
| Source count | Số bản ghi nguồn trong phạm vi cutoff. |
| Eligible count | Số bản ghi hợp lệ sau validation trước nạp. |
| Loaded count | Số bản ghi được tạo/cập nhật ở đích. |
| Verified count | Số bản ghi đã xác minh cả khóa, thuộc tính và quan hệ. |
| Rejected count | Số bản ghi bị từ chối, kèm lý do. |
| Quarantined count | Số bản ghi chờ người xử lý. |
| Missing count | Bản ghi nguồn không có target hợp lệ. |
| Extra count | Bản ghi đích không có nguồn/migration reference hợp lệ. |
| Duplicate count | Bản ghi bị tạo lặp hoặc khóa bị trùng. |
| Orphan reference count | Bản ghi con có tham chiếu thiếu/sai. |

Không tính reject hoặc quarantine là verified. Nếu một bản ghi được bỏ qua có chủ đích, cần trạng thái và lý do rõ, không đưa vào số thành công.

### 12.2. Báo cáo chi tiết theo khóa

Mỗi dòng báo cáo nên gồm:

- Object type và source system.
- Source key, source business key.
- Target key/ID và target business key.
- Mapping rule/version và batch/run ID.
- Giá trị nguồn và giá trị đích cho các trường trọng yếu.
- Trạng thái nguồn/đích, ngày hiệu lực và pháp nhân.
- Reference key cha và kết quả kiểm tra tồn tại/phạm vi.
- Chênh lệch, mã lỗi, owner và hành động.

### 12.3. Quy ước chênh lệch

Luôn công bố công thức. Trong CD-09, chênh lệch là **đích trừ nguồn**:

~~~text
Delta = Target value - Source value
~~~

Với BP-A: 50 – 80 = -30 triệu đồng. Với BP-B: 80 – 50 = +30 triệu đồng. Nếu đổi sang nguồn trừ đích thì dấu đảo chiều; không trộn hai quy ước trong cùng báo cáo.

## 13. Đối soát theo quan hệ và giao dịch phát sinh sau cutoff

### 13.1. Kiểm tra các miền còn lại trong CD-09

Không dừng ở AR. Với cùng mốc nguồn và cùng nguyên tắc khóa:

- **AP-01:** phải ánh xạ tới BP-C, đúng một khoản 70 triệu đồng, trạng thái chưa thanh toán.
- **ST-01:** phải ánh xạ tới PL1/K01/M01/L01, 100 chiếc, đơn giá kiểm tra 600.000 đồng và tổng giá trị 60 triệu đồng.
- **FA-01:** phải ánh xạ tới TS-01; nguyên giá 120, hao mòn lũy kế 30, giá trị thuần 90 triệu đồng.
- **BK-01:** phải ánh xạ tới NH-01, 40 triệu đồng và trạng thái đã đối chiếu sao kê.

Với mỗi miền, kiểm tra số bản ghi, khóa nguồn, khóa đích, thuộc tính định danh, trạng thái và quan hệ. Ví dụ, tồn kho có thể đúng tổng 60 triệu nhưng sai kho hoặc vị trí; tiền gửi có thể đúng 40 triệu nhưng gắn nhầm tài khoản ngân hàng; tài sản có thể có giá trị thuần đúng nhưng thiếu nguyên giá/hao mòn chi tiết.

### 13.2. Đối chiếu giao dịch ngoại tuyến OFF-09

OFF-09 phát sinh lúc **21:55**, sau cutoff 20:00 ngày 30/09/2026. Đây không phải bản ghi thuộc snapshot nguồn tại cutoff.

Khi hệ thống mở lại:

1. Xác định hệ thống được chọn để sở hữu và tiếp nhận OFF-09.
2. Kiểm tra mã đơn và trạng thái ở các nguồn liên quan để xác nhận chưa được nhập/xử lý.
3. Nhập đúng một lần trên hệ thống đã chọn.
4. Ghi thời điểm phát sinh, thời điểm nhập, người nhập và external reference.
5. Đối chiếu trạng thái và các tác động sau cutover.
6. Theo dõi OFF-09 riêng trong báo cáo delta/post-cutover, không cộng vào số liệu cutoff 20:00.

Đối soát count phải phân biệt snapshot và delta. Nếu đưa OFF-09 vào count nguồn cutoff, số lượng sẽ không còn cùng phạm vi. Nếu nhập trên cả hệ thống cũ và mới, có nguy cơ tạo hai đơn hoặc hai tác động kho.

## 14. Kiểm soát batch, retry và khả năng tái lập

### 14.1. Batch ledger

Mỗi batch cần một ledger theo dõi:

| Trường | Nội dung |
|---|---|
| Run ID / Batch ID | Định danh lượt chạy và nhóm dữ liệu. |
| Source snapshot | Mốc, timezone và nguồn trích xuất. |
| Tool/version | Công cụ, phiên bản và cấu hình chạy. |
| Mapping version | Phiên bản mapping được phê duyệt. |
| Source count | Số dòng đầu vào trong phạm vi. |
| Loaded/rejected/quarantined | Số lượng theo từng trạng thái. |
| Target count | Số dòng đích được tạo/cập nhật. |
| Retry count | Số lần retry và phạm vi retry. |
| Evidence | Log, báo cáo khóa, báo cáo tham chiếu và đối soát giá trị. |
| Approval | Người thực hiện, người kiểm tra và người ký. |

CD-09 có hai phương án với công cụ và nhật ký riêng. Vì vậy, không dùng một batch ledger chung làm mất dấu vết phương án nào tạo ra kết quả nào.

### 14.2. Retry không tạo bản ghi trùng

Khi job timeout hoặc một số bản ghi bị lỗi:

1. Tra cứu source key và batch ID trong ERP đích.
2. Xác định bản ghi chưa được tạo, đã tạo đầy đủ hay tạo một phần.
3. Nếu đã tạo, lấy target ID và cập nhật mapping ledger; không tạo mới.
4. Nếu chưa tạo và dữ liệu hợp lệ, retry với cùng external key.
5. Nếu cùng key nhưng payload thay đổi, đưa vào review thay vì ghi đè tự động.
6. Chỉ chạy lại các bản ghi lỗi hoặc batch đã được reset hợp lệ.

Không chạy lại toàn bộ R1 lên dữ liệu đang có. Trước R2 trong môi trường thử phải reset/đảo theo thủ tục được phép, kiểm tra trạng thái sau reset rồi mới chạy lại.

### 14.3. Không nạp lại vào hệ thống đã chuyển đổi bằng công cụ của lượt thử

CD-09 yêu cầu hai phương án có công cụ và log riêng; đồng thời không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Cần phân biệt:

- Diễn tập trên môi trường thử có thể đặt lại: dùng thủ tục reset/đảo hợp lệ của phương án đó và giữ log từng lượt.
- Hệ thống đã go-live: mọi điều chỉnh phải theo quy trình sửa dữ liệu/điều chỉnh được phê duyệt, có backup, audit và đối soát. Không chạy lại Migration Cockpit hoặc import full batch chỉ để sửa mapping.

## 15. Quy trình đối soát từ đầu đến cuối

### Giai đoạn A – Chuẩn bị

1. Chốt cutoff, timezone, phạm vi pháp nhân và trạng thái dữ liệu.
2. Xác định grain đếm cho từng object.
3. Lưu source snapshot, source count và tổng kiểm soát.
4. Baseline mapping version, quy tắc normalize và business key.
5. Lập danh sách quan hệ cha–con và tiêu chí duy nhất.
6. Xác định owner cho từng miền dữ liệu.

### Giai đoạn B – Kiểm tra staging

1. Validate trường bắt buộc, định dạng và miền giá trị.
2. Kiểm tra source key trùng và business key collision.
3. Kiểm tra target mapping có đúng loại và phạm vi.
4. Kiểm tra reference key có đối tượng cha tương ứng.
5. Tách reject, quarantine và warning.
6. Chỉ chuyển batch khi lỗi trọng yếu đã xử lý.

### Giai đoạn C – Đối soát sau nạp

1. So count theo object, company, trạng thái và batch.
2. So set source key với mapping/target key theo hai chiều.
3. Kiểm tra uniqueness và duplicate target.
4. Kiểm tra foreign key, orphan và quan hệ nghiệp vụ.
5. So thuộc tính trọng yếu từng bản ghi: số tiền, số lượng, ngày, currency, trạng thái.
6. Đối chiếu tổng hợp với subledger/GL nhưng không dùng tổng để thay kiểm tra chi tiết.
7. Ghi chênh lệch, owner và quyết định xử lý.

### Giai đoạn D – Sửa và ký

1. Giữ log lượt lỗi và đánh dấu dòng sai.
2. Sửa nguyên nhân mapping hoặc dữ liệu nguồn.
3. Reset/đảo hợp lệ nếu cần trước khi chạy lại.
4. Retry có kiểm soát, bảo đảm một source key chỉ có target record đúng theo thiết kế.
5. Chạy lại toàn bộ phép kiểm tra bị ảnh hưởng.
6. Data owner và process/finance owner xác nhận kết quả.
7. Lưu báo cáo, bằng chứng, ngoại lệ và sign-off.

~~~mermaid
flowchart TD
    A["Chốt cutoff và phạm vi"] --> B["Đếm và kiểm tra khóa nguồn"]
    B --> C["Kiểm tra collision và mapping"]
    C --> D["Nạp batch theo dependency"]
    D --> E["Đếm target và so khóa hai chiều"]
    E --> F["Kiểm tra quan hệ và thuộc tính"]
    F --> G{"Tất cả tiêu chí đạt?"}
    G -->|Không| H["Giữ log, phân loại lỗi và sửa mapping/dữ liệu"]
    H --> I["Reset/đảo hợp lệ và retry có kiểm soát"]
    I --> E
    G -->|Có| J["Đối soát nghiệp vụ và tài chính"]
    J --> K["Owner ký xác nhận"]
    K --> L["Lưu evidence và mở bước tiếp theo"]
~~~

## 16. Tiêu chí chấp nhận và sign-off

### 16.1. Tiêu chí tối thiểu

- Số bản ghi nguồn, hợp lệ, nạp, reject và quarantine được giải thích đầy đủ.
- Không có source key bị mất hoặc tạo target record trùng ngoài thiết kế.
- Mapping nguồn–đích đúng cho mọi khoản mở.
- Không có khóa sai, số lượng sai hoặc tiền sai trên open items của CD-09.
- Không có orphan reference hoặc quan hệ sai pháp nhân.
- Các trường định danh, ngày đến hạn, trạng thái và thuộc tính trọng yếu khớp.
- Tổng hợp AR/AP, inventory, fixed asset, bank và GL đối soát được.
- Delta và OFF-09 được tách khỏi snapshot cutoff.
- R1 và R2 có log riêng; việc sửa lỗi có thể truy vết.

### 16.2. Người xác nhận

| Vai trò | Phạm vi xác nhận | Bằng chứng |
|---|---|---|
| Data owner/MDM owner | Khóa, mapping, số bản ghi và quan hệ master. | Mapping report, uniqueness/collision report, reference validation. |
| Trưởng tài chính | Công nợ, sổ cái và khoản mở. | AR/AP theo đối tác/chứng từ/hạn, TB và control account. |
| Trưởng kho | Số lượng và giá trị tồn. | Item, kho, vị trí, UOM, lot/serial và valuation. |
| Chủ tài sản | Nguyên giá, hao mòn và tài sản đích. | Asset register và GL. |
| Chủ ngân hàng/treasury | Tài khoản và số dư tiền gửi. | Bank reconciliation và statement reference. |
| Trưởng vận hành | Cutoff, log, công cụ, thời gian và khả năng phục hồi. | Runbook, batch log, restore/verification evidence. |
| Ban chỉ đạo | Quyết định cuối về tiếp tục/hoãn/mở lại. | Tổng hợp sign-off và rủi ro còn lại. |

Không dùng chữ ký của một nhóm để thay xác nhận chuyên môn của nhóm khác. Log kỹ thuật không thay thế xác nhận nghiệp vụ.

## 17. Bài tập thực hành CD-09

Sử dụng đúng dữ kiện CD-09:

- CT09 dùng VND; giờ Việt Nam; cutoff 20:00 ngày 30/09/2026.
- AR-01 → BP-A, 80 triệu, khách A-09, hạn 25/09, quá hạn.
- AR-02 → BP-B, 50 triệu, khách B-09, hạn 12/10, chưa đến hạn.
- AP-01 → BP-C, 70 triệu, chưa thanh toán.
- ST-01 → PL1/K01/M01/L01, 100 chiếc × 600.000 đồng = 60 triệu.
- FA-01 → TS-01, giá trị thuần 90 triệu; nguyên giá 120, hao mòn 30.
- BK-01 → NH-01, 40 triệu, đã đối chiếu sao kê.
- TB: Nợ 350, Có 350 triệu. Không ghi thêm giá trị thuần 90 vào GL; không nạp trùng số dư tổng nếu khoản mở đã tạo số dư tài khoản đối chiếu.

**Lỗi R1:** A-09 và B-09 cùng bị chuẩn hóa thành 09; AR-01 bị ghép BP-B, AR-02 bị ghép BP-A. Tổng AR vẫn 130, nhưng BP-A âm 30 và BP-B dương 30 theo quy ước đích trừ nguồn.

**Yêu cầu:**

1. Lập bảng đối soát số dòng và mapping cho AR-01, AR-02.
2. Nêu các kiểm tra phát hiện va chạm khóa trước khi nạp.
3. Giải thích vì sao count và tổng tiền đều khớp mà R1 vẫn không đạt.
4. Nêu quy trình giữ log, sửa mapping, reset/đảo và chạy R2.
5. Thiết kế nhánh thử thiếu trường bắt buộc của BP-B và cách tải lại.
6. Xác định cách đối soát AP, tồn kho, tài sản và ngân hàng.
7. Phân loại OFF-09 phát sinh lúc 21:55 và giải thích vì sao không nằm trong snapshot 20:00.
8. Nêu bằng chứng và vai trò ký trước khi xác nhận dữ liệu.

### 17.1. Hướng tự đối chiếu

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Số dòng AR trong tập tình huống | Hai source key, mỗi khóa có đúng một target record hợp lệ. |
| Mapping đúng | AR-01 → BP-A; AR-02 → BP-B. |
| Số dư BP-A/BP-B | BP-A 80; BP-B 50; tổng 130 triệu. |
| R1 | BP-A 50, chênh -30; BP-B 80, chênh +30; tổng vẫn 130. |
| Collision | A-09 và B-09 cùng normalized key 09 phải được phát hiện trước mapping. |
| R2 | Giữ log R1, reset/đảo hợp lệ, sửa mapping và chạy lại; không nạp chồng; mỗi source key đúng một dòng. |
| BP-B thiếu trường | Reject có lý do; không tạo record một phần; bổ sung trường và retry riêng AR-02 sau khi BP-B hợp lệ. |
| AP | AP-01 → BP-C, 70 triệu, chưa thanh toán. |
| Inventory | ST-01 → PL1/K01/M01/L01, 100 chiếc, 60 triệu. |
| Fixed asset | TS-01: nguyên giá 120, hao mòn 30, thuần 90 triệu. |
| Bank | NH-01: 40 triệu, đã đối chiếu sao kê. |
| TB | Nợ 350 = Có 350 triệu. |
| OFF-09 | Phát sinh 21:55 sau cutoff; quản lý như delta/post-cutover, nhập đúng một lần sau mở. |

## 18. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ so tổng số dòng | Không phát hiện hoán đổi khóa hoặc thiếu một dòng, thừa một dòng khác. | So set key và từng mapping. |
| Chỉ so tổng tiền | Sai đối tác/hạn thanh toán vẫn che được bởi tổng bằng nhau. | Đối chiếu theo đối tượng, chứng từ và thuộc tính. |
| Chuẩn hóa ghi đè source key | Mất khả năng truy nguồn và tạo collision. | Giữ source key nguyên bản, lưu normalized key riêng. |
| Dùng tên để mapping | Tên giống nhau hoặc thay đổi dẫn tới ghép sai. | Dùng khóa định danh và review ngoại lệ. |
| Chỉ kiểm tra foreign key tồn tại | Khóa có thể trỏ tới sai pháp nhân hoặc sai loại đối tượng. | Kiểm tra cả ngữ nghĩa và phạm vi. |
| Nạp chồng R2 lên R1 | Tạo khoản mở trùng. | Reset/đảo hợp lệ trước khi chạy lại. |
| Retry cả batch | Nhân đôi các bản ghi đã thành công. | Retry theo source key và trạng thái. |
| Gộp reject vào thành công | Che giấu bản ghi thiếu hoặc không hợp lệ. | Báo riêng reject/quarantine và điều kiện xử lý. |
| Đưa OFF-09 vào cutoff | Count và số dư nguồn bị sai phạm vi. | Tách snapshot và delta/post-cutover. |
| Dùng log kỹ thuật thay sign-off | Chưa có xác nhận của chủ dữ liệu/nghiệp vụ. | Lưu riêng batch log, báo cáo đối soát và chữ ký. |

## 19. Checklist đối chiếu số bản ghi, khóa và quan hệ

### Trước nạp

- [ ] Cutoff, timezone, pháp nhân, trạng thái và grain đã được xác định.
- [ ] Source key được giữ nguyên và có quy tắc business key rõ.
- [ ] Chuẩn hóa không ghi đè khóa nguồn; đã kiểm tra collision.
- [ ] Mapping source–target có version, owner và bằng chứng phê duyệt.
- [ ] Đồ thị quan hệ cha–con và điều kiện tham chiếu đã được lập.
- [ ] Dữ liệu staging đã kiểm tra trường bắt buộc, uniqueness và reference.

### Sau nạp

- [ ] Count được phân rã theo object, company, trạng thái và batch.
- [ ] So khóa hai chiều nguồn–đích; phát hiện missing, extra, duplicate.
- [ ] Mỗi open item có đúng target key, đối tác, chứng từ, hạn và số tiền.
- [ ] Không có orphan hoặc tham chiếu sai loại/pháp nhân/trạng thái.
- [ ] AP, inventory, asset, bank và AR được đối chiếu theo thuộc tính chi tiết.
- [ ] Tổng GL/subledger được đối chiếu nhưng không thay thế kiểm tra từng khóa.
- [ ] Reject/quarantine được tách riêng, có owner và hướng xử lý.
- [ ] R1/R2, mapping version, batch log và retry được lưu riêng.
- [ ] Delta và OFF-09 không bị cộng vào cutoff 20:00.

### Trước sign-off

- [ ] Không có sai khóa, sai số lượng hoặc sai tiền trên khoản mở.
- [ ] Mỗi source key có đúng số target record theo thiết kế.
- [ ] Quan hệ tham chiếu và mapping được xác nhận hai chiều.
- [ ] Báo cáo chênh lệch có công thức, đơn vị và quy ước dấu rõ ràng.
- [ ] Data owner, tài chính, kho, chủ tài sản/ngân hàng và vận hành ký đúng phạm vi.
- [ ] Ban chỉ đạo có đủ bằng chứng để quyết định tiếp tục, hoãn hoặc mở lại.

**Đầu ra cần đạt:** báo cáo count theo cùng phạm vi, bảng mapping nguồn–đích có khóa ổn định, báo cáo uniqueness/collision, kết quả kiểm tra quan hệ tham chiếu, danh sách reject/quarantine, đối soát thuộc tính từng khoản mở và biên bản sign-off. Khi số lượng, danh tính và quan hệ đều được xác minh, dự án mới có cơ sở kết luận dữ liệu đã chuyển đúng.
