# Pháp nhân, đơn vị kinh doanh và các cấp tổ chức trong ERP

## 1. Vì sao cấu trúc tổ chức là nền tảng của ERP?

ERP ghi nhận giao dịch theo những đơn vị có trách nhiệm pháp lý, tài chính và vận hành. Một đơn bán cần biết pháp nhân nào bán, đơn vị nào chịu doanh thu, kho nào xuất hàng, bộ phận nào chịu chi phí và tài khoản nào ghi nhận. Một khoản mua cần xác định đúng pháp nhân ký hợp đồng, đơn vị mua hàng, địa điểm nhận, trung tâm chi phí và người có quyền phê duyệt. Nếu mô hình tổ chức không rõ, cùng một giao dịch có thể bị ghi sai công ty, sai báo cáo, sai quyền hoặc khó đối soát liên công ty.

Trong module **ERP_IMPLEMENTATION**, thiết kế cấu trúc tổ chức là công việc nền tảng trước khi cấu hình phân hệ, phân quyền, tích hợp, migration, kiểm thử liên phòng ban, cutover và nghiệm thu. Phải chuyển cách tổ chức thật của doanh nghiệp thành mô hình ERP đủ rõ để hệ thống biết **ai sở hữu giao dịch, ở đâu phát sinh, ai chịu trách nhiệm và báo cáo theo chiều nào**.

Sau bài học, người học có thể:

1. Phân biệt pháp nhân, đơn vị kinh doanh, chi nhánh, địa điểm, nhà máy, kho, tổ chức bán hàng/mua hàng và các chiều quản trị.
2. Thiết kế cấp tổ chức phù hợp với pháp lý, kế toán, vận hành và báo cáo quản trị.
3. Xác định quan hệ cha–con, quan hệ dùng chung và các chiều tổ chức ma trận.
4. Liên kết cấu trúc tổ chức với sổ cái, tiền tệ, thuế, tồn kho, bán hàng, mua hàng, tài sản và phân quyền.
5. Quản lý hiệu lực theo thời gian, thay đổi tổ chức, dữ liệu chủ và ánh xạ giữa hệ thống cũ–mới.
6. Chuyển thiết kế thành blueprint, cấu hình, ma trận quyền, kịch bản SIT/UAT và tiêu chí nghiệm thu.

**Đầu ra cần có** là sơ đồ tổ chức pháp lý và vận hành, danh mục mã tổ chức, ma trận quyền sở hữu dữ liệu, bản đồ phân hệ sử dụng từng cấp, quy tắc phân bổ/ghi nhận, kế hoạch migration, RTM và bộ kiểm thử. Cấu trúc phải hỗ trợ hiện tại nhưng cũng có khả năng thay đổi khi doanh nghiệp mở pháp nhân, sáp nhập, tách đơn vị hoặc mở địa điểm mới.

> Tên doanh nghiệp, mã pháp nhân, số lượng đơn vị và giao dịch trong bài là **giả định phục vụ học tập**. Cấu trúc pháp lý, đăng ký thuế, chế độ kế toán và yêu cầu báo cáo của từng quốc gia phải được bộ phận pháp lý/kế toán có thẩm quyền xác nhận trước khi cấu hình thực tế.

## 2. Phân biệt các khái niệm tổ chức thường gặp

Các sản phẩm ERP có thể dùng tên gọi khác nhau cho cùng một khái niệm, hoặc dùng một thuật ngữ cho nhiều mục đích. Không nên sao chép tên menu từ một sản phẩm rồi coi đó là cấu trúc pháp lý của doanh nghiệp.

| Khái niệm | Câu hỏi chính | Ví dụ | Vai trò trong ERP |
|---|---|---|---|
| **Tập đoàn/Group** | Đơn vị nào sở hữu hoặc điều phối nhiều pháp nhân? | Northstar Group | Hợp nhất, báo cáo quản trị và chính sách chung. |
| **Pháp nhân/Legal entity** | Chủ thể nào có quyền/nghĩa vụ pháp lý, hợp đồng và báo cáo riêng? | Northstar Việt Nam Co., Ltd. | Ranh giới pháp lý, sổ kế toán, thuế, ngân hàng và giao dịch liên công ty. |
| **Company code/Legal company code** | Đơn vị ghi nhận kế toán theo thiết kế ERP là gì? | VN01 | Có thể ánh xạ một-một với pháp nhân, nhưng cần kiểm tra mô hình sản phẩm và chính sách kế toán. |
| **Đơn vị kinh doanh/Business unit (BU)** | Doanh nghiệp quản trị hoạt động theo ngành hàng hoặc dòng kinh doanh nào? | Phân phối, dịch vụ kỹ thuật | Phân tích doanh thu, chi phí, lợi nhuận và trách nhiệm quản trị. |
| **Division/Business line** | Nhóm sản phẩm hoặc ngành hàng nào? | Thiết bị, phụ tùng | Phân tích kết quả theo ngành hàng; cách triển khai tùy ERP. |
| **Chi nhánh/Branch** | Đơn vị hoặc địa điểm hoạt động nào thuộc pháp nhân? | Chi nhánh miền Nam | Địa điểm kinh doanh, báo cáo nội bộ hoặc đăng ký pháp lý tùy thực tế. |
| **Địa điểm/Site/Plant** | Hàng hóa, sản xuất hoặc tài sản được quản lý ở đâu? | Nhà máy Bình Dương | Sản xuất, tồn kho, định giá, lập kế hoạch và điều phối. |
| **Kho/Storage location** | Tồn vật lý hoặc vị trí lưu trữ nào? | Kho nguyên liệu A | Nhập/xuất, kiểm kê, giữ hàng và truy vết tồn. |
| **Tổ chức bán hàng/Sales organization** | Đơn vị nào chịu trách nhiệm bán theo cấu hình? | Sales VN | Giá, khách hàng, đơn bán, doanh thu và vùng bán. |
| **Kênh phân phối/Distribution channel** | Bán qua kênh nào? | Đại lý, online, trực tiếp | Chính sách giá, kênh và báo cáo. |
| **Tổ chức mua hàng/Purchasing organization** | Đơn vị nào đàm phán/đặt mua? | Procurement Group | Nhà cung cấp, hợp đồng, đơn mua và kiểm soát chi tiêu. |
| **Cost center/Trung tâm chi phí** | Bộ phận nào chịu chi phí? | IT-OPS, HR-VN | Ngân sách, chi phí và trách nhiệm quản trị. |
| **Profit center/Trung tâm lợi nhuận** | Đơn vị nào chịu trách nhiệm kết quả lợi nhuận? | BU-Distribution | Doanh thu, chi phí trực tiếp và kết quả quản trị. |
| **Segment/Reporting dimension** | Báo cáo cần phân tích theo chiều nào? | Khu vực, sản phẩm, khách hàng | Báo cáo tài chính/quản trị theo yêu cầu. |

### 2.1. Pháp nhân không đồng nghĩa đơn vị kinh doanh

Một pháp nhân có thể kinh doanh nhiều dòng sản phẩm hoặc nhiều BU. Ngược lại, một BU có thể hoạt động ở nhiều pháp nhân. Ví dụ BU “Dịch vụ kỹ thuật” có thể có doanh thu và nhân sự ở cả VN01 và SG01; mỗi pháp nhân vẫn phải ghi nhận hợp đồng, doanh thu, thuế và công nợ của chính mình theo quy định.

Không tạo một pháp nhân mới chỉ vì muốn xem báo cáo lợi nhuận theo BU. Báo cáo quản trị thường có thể dùng profit center, segment hoặc dimension mà không làm thay đổi chủ thể pháp lý.

### 2.2. Địa điểm không phải pháp nhân

Nhà máy, văn phòng hoặc kho thường là địa điểm thuộc một pháp nhân. Một pháp nhân có thể có nhiều nhà máy/kho; một địa điểm có thể phục vụ nhiều BU theo mô hình dùng chung. Việc một địa điểm có đăng ký chi nhánh hoặc nghĩa vụ thuế riêng hay không phải được xác minh theo hồ sơ pháp lý, không thể suy ra từ mã plant hoặc mã kho.

### 2.3. Phân biệt cấu trúc báo cáo và cấu trúc phê duyệt

Sơ đồ tổ chức nhân sự (ai báo cáo cho ai) không nhất thiết trùng với cấu trúc hạch toán (ai chịu chi phí) hoặc cấu trúc phê duyệt (ai có quyền duyệt giao dịch). ERP thường cần nhiều chiều liên kết:

- **Organization hierarchy:** đơn vị và cấp quản lý.
- **Financial dimensions:** pháp nhân, cost center, profit center, segment, project.
- **Operational dimensions:** site, plant, warehouse, sales/purchasing organization.
- **Workflow/authority:** người tạo, người duyệt, giới hạn giá trị và phạm vi dữ liệu.

Một người có thể quản lý nhân sự của một phòng ban nhưng duyệt ngân sách cho nhiều cost center theo ủy quyền. Không nên suy quyền ERP chỉ từ chức danh hoặc quan hệ quản lý.

## 3. Các cấp tổ chức trong một mô hình ERP

Một cấu trúc tham chiếu có thể được hình dung như sau:

~~~mermaid
flowchart TB
    G["Tập đoàn / Group"] --> LE1["Pháp nhân VN01"]
    G --> LE2["Pháp nhân SG01"]
    LE1 --> BU1["BU Phân phối"]
    LE1 --> BU2["BU Dịch vụ"]
    LE2 --> BU3["BU Phân phối"]
    LE1 --> SITE1["Nhà máy / Plant VN-P01"]
    LE1 --> SITE2["Kho / Site VN-W01"]
    LE2 --> SITE3["Kho / Site SG-W01"]
    SITE1 --> WH1["Storage locations"]
    SITE2 --> WH2["Storage locations"]
    SITE3 --> WH3["Storage locations"]
~~~

Đây là sơ đồ **minh họa**, không phải cấu trúc bắt buộc của mọi ERP. BU có thể không nằm trực tiếp dưới legal entity trong cấu trúc kỹ thuật; một BU có thể trải qua nhiều pháp nhân và được biểu diễn bằng profit center/segment. Cần phân biệt **hierarchy quản trị** với **quan hệ sở hữu pháp lý** và **quan hệ sử dụng địa điểm**.

### 3.1. Một cấu trúc có thể là cây hoặc ma trận

**Cấu trúc cây** phù hợp với quan hệ cha–con tương đối ổn định, ví dụ tập đoàn → pháp nhân → nhà máy → kho. **Cấu trúc ma trận** phù hợp khi một chiều tổ chức cắt qua nhiều pháp nhân hoặc địa điểm:

- BU Phân phối hoạt động ở VN01 và SG01.
- IT Shared Services phục vụ cả hai pháp nhân.
- Một plant sản xuất cho nhiều BU.
- Sales organization phục vụ nhiều kênh bán và khu vực.

Không ép mọi quan hệ vào một cây duy nhất. Có thể cần một legal hierarchy, một management hierarchy, một plant/warehouse hierarchy và các dimension báo cáo độc lập.

### 3.2. Mã tổ chức và nguyên tắc định danh

Mã nên:

- Duy nhất trong phạm vi được xác định và không tái sử dụng cho đối tượng khác.
- Ngắn, ổn định, không mã hóa quá nhiều thông tin có thể thay đổi.
- Có mô tả, trạng thái, ngày hiệu lực, chủ sở hữu và quan hệ cha–con.
- Tách ID kỹ thuật khỏi tên hiển thị; tên có thể đổi/ngôn ngữ khác nhau.
- Có quy tắc mapping sang hệ thống cũ, ngân hàng, thuế, POS/WMS và hệ thống báo cáo.

Ví dụ mã VN01 có thể đại diện pháp nhân Việt Nam; VN-P01 đại diện plant; VN-W01 đại diện kho. Không nên đặt mã VN01-HCM-2027-BU1 nếu vị trí, năm hoặc BU có thể thay đổi, vì sẽ làm ID mất ổn định và gây khó khi đổi tổ chức.

## 4. Thiết kế pháp nhân và ranh giới kế toán

### 4.1. Khi nào cần một legal entity riêng?

Quyết định tạo/giữ một pháp nhân riêng phải căn cứ vào:

- Chủ thể ký hợp đồng, sở hữu tài sản và chịu nghĩa vụ pháp lý.
- Nghĩa vụ báo cáo tài chính, thuế, ngân hàng, hóa đơn và kiểm toán.
- Quyền sở hữu nhân sự, hàng hóa, hợp đồng và rủi ro kinh doanh.
- Quan hệ công ty mẹ/con, liên doanh hoặc chi nhánh theo cấu trúc pháp lý.
- Nhu cầu tách sổ, tiền tệ chức năng, lịch tài chính và quy định địa phương.

Không tạo legal entity chỉ để phân loại doanh thu, tách kho hoặc tạo quyền truy cập. Ngược lại, không gộp hai chủ thể pháp lý khác nhau vào một company code chỉ để giảm số lượng cấu hình nếu điều đó làm sai báo cáo, thuế hoặc hợp đồng.

### 4.2. Quan hệ giữa pháp nhân và company code/ledger

Tùy sản phẩm ERP:

- Một legal entity có thể tương ứng một company code và một hoặc nhiều ledger.
- Một hệ thống có thể dùng nhiều company code để ghi sổ các pháp nhân khác nhau.
- Một số sản phẩm dùng khái niệm legal entity, business unit, ledger và balancing segment khác nhau.

Thiết kế cần trả lời: **đơn vị nào tạo bút toán pháp lý, ledger nào là sổ địa phương, sổ nào là group/reporting, tài khoản cân bằng theo pháp nhân ra sao?** Không mặc định tên company code luôn bằng pháp nhân nếu mô hình sản phẩm định nghĩa khác.

### 4.3. Các thuộc tính pháp nhân cần quản lý

| Thuộc tính | Mục đích |
|---|---|
| Legal entity ID và tên pháp lý | Nhận diện chủ thể |
| Quốc gia/vùng pháp lý, địa chỉ đăng ký | Localization và hồ sơ |
| Mã số thuế/đăng ký, hồ sơ hóa đơn | Thuế và báo cáo địa phương |
| Functional currency | Đồng tiền chức năng/ghi sổ theo chính sách |
| Local chart of accounts và ledger | Sổ kế toán và định khoản |
| Fiscal calendar và posting periods | Kỳ tài chính và khóa sổ |
| Bank accounts/payment methods | Thu/chi và đối chiếu |
| Tax registrations và tax profiles | Nghĩa vụ thuế theo phạm vi |
| Legal representative/authorized approver | Trách nhiệm và phê duyệt |
| Parent/ownership relationship | Hợp nhất và báo cáo tập đoàn |
| Effective dates/status | Thành lập, đổi tên, sáp nhập, ngừng hoạt động |

Các trường nhạy cảm như mã số thuế, tài khoản ngân hàng và người đại diện phải có quyền truy cập, audit trail và nguồn xác thực.

## 5. Thiết kế business unit và chiều quản trị

### 5.1. BU dùng để quản trị điều gì?

Business unit thường đại diện dòng kinh doanh hoặc đơn vị chịu trách nhiệm quản trị. Ví dụ:

- BU Phân phối: doanh thu hàng hóa, giá vốn, biên lợi nhuận và chi phí bán.
- BU Dịch vụ: hợp đồng bảo trì, nhân công, vật tư dịch vụ và lợi nhuận hợp đồng.
- BU Sản xuất: sản lượng, chi phí chế biến, phế phẩm và hiệu suất.

BU không nhất thiết là đơn vị pháp lý. Một BU có thể hoạt động ở nhiều legal entity, và một legal entity có thể có nhiều BU.

### 5.2. Chọn profit center, cost center, segment hay project?

| Chiều | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| **Cost center** | Ai chịu chi phí thường xuyên? | Phòng IT, HR, Marketing |
| **Profit center** | Đơn vị nào chịu kết quả lợi nhuận? | BU Phân phối VN |
| **Segment** | Báo cáo cần phân tích theo nhóm nào? | Dòng sản phẩm, thị trường |
| **Project/WBS** | Chi phí/doanh thu thuộc dự án nào? | Triển khai ERP, xây nhà máy |
| **Department** | Đơn vị tổ chức nhân sự nào? | Phòng Mua hàng |
| **Location/Plant** | Hoạt động diễn ra ở đâu? | Nhà máy P01 |
| **Channel** | Bán qua kênh nào? | Đại lý, online, trực tiếp |

Không tạo một BU cho mỗi chiều phân tích. Nếu doanh nghiệp muốn xem chi phí theo phòng ban và địa điểm, có thể dùng cost center và location dimension. Nếu muốn xem lợi nhuận theo ngành hàng, dùng profit center hoặc segment phù hợp.

### 5.3. Nguyên tắc không nhân bản pháp nhân để tạo chiều báo cáo

Giả sử VN01 bán hai dòng sản phẩm Thiết bị và Phụ tùng. Tách thành hai company code chỉ để có báo cáo lợi nhuận theo sản phẩm sẽ tạo thêm tài khoản ngân hàng, thuế, công nợ và giao dịch nội bộ không cần thiết. Dùng dimension quản trị giúp phân tích mà vẫn giữ một pháp nhân ghi nhận đúng giao dịch.

Ngược lại, nếu hai công ty thực sự là hai pháp nhân riêng, không nên chỉ dùng một profit center để giả lập ranh giới pháp lý; profit center không thay thế nghĩa vụ báo cáo và thuế của legal entity.

## 6. Địa điểm, plant và kho

### 6.1. Phân biệt các cấp vật lý

| Cấp | Ý nghĩa | Ví dụ |
|---|---|---|
| Site/location | Địa điểm vận hành | Khu công nghiệp A |
| Plant | Đơn vị nhà máy/địa điểm nghiệp vụ theo mô hình ERP | Nhà máy sản xuất P01 |
| Storage location | Khu/kho logic trong một plant | Kho nguyên liệu RM01 |
| Warehouse number | Cấu trúc quản lý kho chi tiết trong WMS tùy sản phẩm | WH01 |
| Storage type/bin | Vùng và vị trí lưu trữ chi tiết | Kệ A, ô A-01-02 |
| Shipping/receiving point | Điểm giao/nhận hàng | Cổng xuất hàng 1 |

Không phải ERP nào cũng dùng đúng các thuật ngữ trên. Cần xác định mapping giữa ERP và WMS, tránh tạo hai mã kho khác nhau mà không có bảng ánh xạ.

### 6.2. Quan hệ plant–company–warehouse

Một plant thường được gán cho một company code/legal entity trong nhiều thiết kế ERP, nhưng quy tắc cụ thể phụ thuộc sản phẩm. Một pháp nhân có thể có nhiều plant; một plant có nhiều storage location. Nếu một địa điểm vật lý phục vụ nhiều pháp nhân, phải quyết định:

- Hàng tồn thuộc pháp nhân nào tại từng thời điểm?
- Ai sở hữu hàng khi nhận, lưu kho, chuyển kho hoặc giao?
- Chứng từ nào tạo giao dịch liên công ty?
- Phí lưu kho, nhân sự và chi phí dùng chung phân bổ thế nào?
- Tồn gửi bán, ký gửi, hàng của khách hoặc hàng đi đường được phân biệt ra sao?

**Địa điểm chung không có nghĩa hàng tồn chung.** Quyền sở hữu, pháp nhân và trạng thái hàng phải rõ.

### 6.3. Ví dụ kho dùng chung

Giả sử kho VN-W01 lưu hàng thuộc VN01 và SG01. ERP/WMS phải phân biệt owner/legal entity trên từng stock balance hoặc đối tượng tồn tương ứng. Khi SG01 yêu cầu xuất hàng, hệ thống kiểm tra tồn thuộc SG01, hoặc tạo quy trình bán/chuyển liên công ty được duyệt từ VN01. Không cho phép người dùng xuất hàng VN01 chỉ vì hàng nằm cùng một kệ vật lý.

## 7. Tổ chức bán hàng và mua hàng

### 7.1. Sales organization và các chiều bán

Tùy ERP, cấu trúc bán hàng có thể gồm sales organization, distribution channel, division, sales office, sales group và sales territory. Những chiều này phục vụ quản lý khách hàng, giá, đơn hàng, doanh thu, nhân viên và vùng bán.

Thiết kế cần trả lời:

- Pháp nhân nào ký hợp đồng và xuất hóa đơn?
- Tổ chức bán hàng nào sở hữu khách hàng/đơn?
- Kênh bán nào áp dụng giá, chiết khấu và chính sách khác?
- Kho nào có thể đáp ứng đơn và ai chịu trách nhiệm giao?
- Doanh thu/chi phí được phân bổ vào BU/profit center nào?
- Nếu một đơn được giao từ kho của pháp nhân khác, giao dịch liên công ty nào phát sinh?

### 7.2. Purchasing organization và trách nhiệm mua

Tổ chức mua hàng có thể tập trung ở tập đoàn hoặc phân tán theo pháp nhân:

- **Central purchasing:** đàm phán giá/hợp đồng tập trung, tận dụng quy mô.
- **Local purchasing:** mua theo nhu cầu, quy định và nhà cung cấp địa phương.
- **Hybrid purchasing:** tập đoàn quản lý danh mục/hợp đồng khung, pháp nhân phát hành PO và nhận hóa đơn.

Cần tách **ai đàm phán**, **ai phát hành PO**, **pháp nhân nào ký**, **địa điểm nào nhận**, **ai ghi AP**. Đơn vị mua tập trung không tự động trở thành pháp nhân mua hoặc chủ thể thanh toán.

### 7.3. Quan hệ giữa bán hàng, mua hàng và pháp nhân

| Tình huống | Cách xác định |
|---|---|
| Sales team tập đoàn tạo đơn, VN01 giao và xuất hóa đơn | Team là chiều quản trị; VN01 là pháp nhân giao dịch nếu đúng hợp đồng. |
| Purchasing group đàm phán chung, SG01 phát hành PO | Purchasing group quản lý nguồn cung; SG01 là bên mua và chịu AP. |
| Kho VN01 giao hàng cho khách của SG01 | Xác định chủ hàng, bên bán và quy trình intercompany trước khi xuất. |
| Một khách mua từ nhiều pháp nhân | Hợp đồng, hóa đơn, hạn mức và công nợ phải tách theo pháp nhân hoặc cấu trúc được duyệt. |

## 8. Kế toán, COA, ledger và các chiều tài chính

### 8.1. Cấu trúc tổ chức ảnh hưởng đến sổ kế toán

Mỗi pháp nhân có thể có:

- Local chart of accounts (COA).
- Ledger hoặc accounting book theo cơ sở ghi nhận.
- Đồng tiền chức năng, fiscal calendar và posting period.
- Tax registration, bank account và quy tắc thanh toán.
- Profit center, cost center, segment và project dimension.
- Quy tắc balancing theo legal entity/ledger.

Nếu tập đoàn có COA chung, phải thiết kế mapping từ tài khoản địa phương sang group COA và quản lý hiệu lực. Không ép mọi pháp nhân dùng cùng tài khoản địa phương nếu quy định hoặc chính sách không cho phép.

### 8.2. Phân bổ giao dịch vào dimension

Một journal line có thể mang nhiều dimension:

~~~text
Legal entity : VN01
Ledger       : LOCAL
Account      : Revenue
Profit center: BU-DIST-VN
Cost center  : SALES-VN
Segment      : PRODUCT-EQUIPMENT
Location     : VN-P01
Project      : (blank / not applicable)
Currency     : VND
Period       : FY2027-P05
~~~

Các trường trong ví dụ là minh họa. Không phải dòng GL nào cũng cần mọi dimension; phải quy định dimension bắt buộc theo tài khoản, loại giao dịch và báo cáo.

### 8.3. Dimension derivation và validation

ERP có thể tự suy ra profit center từ vật tư, plant, sales organization, cost center hoặc project. Cần kiểm tra:

- Thứ tự ưu tiên khi nhiều nguồn dimension khác nhau.
- Trường hợp không suy ra được hoặc suy ra nhiều giá trị.
- Có cho phép sửa tay hay cần phê duyệt?
- Ngày hiệu lực của mapping và cách xử lý chứng từ lịch sử.
- Dimension nào bắt buộc khi post; dimension nào chỉ phục vụ báo cáo.
- Cách xử lý giao dịch liên công ty và bút toán phân bổ.

Không đặt mặc định một profit center chung cho mọi giao dịch chỉ để tránh lỗi thiếu dimension; điều đó làm báo cáo quản trị sai nhưng có vẻ “post thành công”.

## 9. Quan hệ cha–con, quan hệ ma trận và phân bổ dùng chung

### 9.1. Tổ chức theo cây

Một cây tổ chức có thể dùng cho:

- Group → legal entity → branch/site → plant → warehouse.
- Group → business unit → department → cost center.
- Sales organization → sales office → sales group.
- Purchasing organization → purchasing group.

Mỗi cây cần một mục đích rõ, cấp cha, cấp con, quy tắc tạo mã, ngày hiệu lực và người sở hữu. Không ghép các nhánh khác bản chất vào một cây chỉ vì giao diện ERP có một trường “parent”.

### 9.2. Quan hệ ma trận

Trong doanh nghiệp đa pháp nhân, một đơn vị quản trị có thể phục vụ nhiều công ty:

~~~mermaid
flowchart LR
    LEVN["Pháp nhân VN01"] --> BU_DIST["BU Phân phối"]
    LESG["Pháp nhân SG01"] --> BU_DIST
    LEVN --> BU_SVC["BU Dịch vụ"]
    LESG --> BU_SVC
    SSC["Shared Services Center"] --> LEVN
    SSC --> LESG
    BU_DIST --> PC_DIST["Profit center Phân phối"]
    BU_SVC --> PC_SVC["Profit center Dịch vụ"]
~~~

Trong sơ đồ, BU là chiều quản trị xuyên pháp nhân; Shared Services Center phục vụ cả hai pháp nhân. Chi phí dịch vụ dùng chung có thể được phân bổ theo driver như số người dùng, số nhân viên, số giao dịch hoặc mức tiêu thụ. Driver phải có căn cứ, kỳ hiệu lực và người duyệt; không phân bổ tùy tiện chỉ để làm đẹp kết quả BU.

### 9.3. Thiết kế cost center và profit center

**Cost center** nên phản ánh trách nhiệm quản lý chi phí ổn định tương đối, ví dụ phòng ban hoặc bộ phận vận hành. **Profit center** nên phản ánh trách nhiệm về kết quả kinh doanh, có dữ liệu doanh thu/chi phí đủ để quản trị. Không tạo cost center cho từng nhân viên hoặc từng hóa đơn nếu dimension khác phù hợp hơn.

Các câu hỏi thiết kế:

1. Ai là cost center owner và có quyền duyệt ngân sách?
2. Cost center thuộc pháp nhân/đơn vị nào và có ngày hiệu lực ra sao?
3. Chi phí trực tiếp được ghi nhận ở đâu; chi phí dùng chung phân bổ theo driver nào?
4. Profit center nhận doanh thu từ nguồn nào và phân bổ giá vốn/chi phí ra sao?
5. Giao dịch liên BU hoặc liên pháp nhân có cần transfer pricing/intercompany không?
6. Báo cáo theo BU có thể đối soát với GL theo pháp nhân không?

### 9.4. Quy tắc phân bổ chi phí dùng chung

Giả sử IT Shared Services phát sinh chi phí tháng là **120.000.000 VND** cho hai BU. Chính sách giả định phân bổ 60% cho BU Phân phối và 40% cho BU Dịch vụ:

| Đối tượng nhận | Driver/tỷ lệ | Chi phí phân bổ |
|---|---:|---:|
| BU Phân phối | 60% | 72.000.000 VND |
| BU Dịch vụ | 40% | 48.000.000 VND |
| **Tổng** | **100%** | **120.000.000 VND** |

Trong thực tế, tỷ lệ có thể dựa trên số ticket, người dùng, nhân sự hoặc chi phí dịch vụ thực tế. Phải lưu nguồn driver, kỳ, version và quy tắc xử lý residual. Nếu hai BU thuộc hai pháp nhân khác nhau, cần xác định đây là phân bổ nội bộ trong cùng pháp nhân hay dịch vụ liên công ty có hóa đơn/thuế và giao dịch đối ứng.

## 10. Tổ chức và phân quyền: dữ liệu nào ai được xem và xử lý?

### 10.1. Pháp nhân là một chiều giới hạn truy cập

Người dùng cần được cấp quyền theo **vai trò, pháp nhân, đơn vị, địa điểm và loại giao dịch**. Nhân viên VN01 có thể xem giao dịch VN01; người thuộc shared service có thể được cấp quyền hỗ trợ cả VN01 và SG01 nhưng chỉ trong phạm vi công việc. Không cấp quyền toàn tập đoàn chỉ vì người dùng thuộc bộ phận tập đoàn.

### 10.2. Ma trận role–organization

| Vai trò | Phạm vi tổ chức | Quyền thường gặp | Kiểm soát |
|---|---|---|---|
| Kế toán pháp nhân | Một legal entity/ledger | Xem, nhập, đối soát, đề xuất bút toán | Không tự duyệt ngoại lệ của chính mình nếu SoD cấm |
| Kế toán tập đoàn | Các pháp nhân trong phạm vi hợp nhất | Xem số liệu, mapping COA, chạy báo cáo group | Hạn chế sửa chứng từ nguồn pháp nhân |
| Quản lý kho | Plant/warehouse được giao | Nhận, xuất, kiểm kê, điều chỉnh theo quyền | Không truy cập tồn của pháp nhân khác nếu không được phép |
| Quản lý BU | BU/profit center | Xem KPI, duyệt ngân sách và giao dịch theo ủy quyền | Không mặc nhiên được post GL |
| Nhân viên mua hàng | Purchasing org/group | Tạo yêu cầu/PO theo hạn mức | Tách người tạo NCC, sửa tài khoản ngân hàng và duyệt thanh toán |
| Nhân viên bán hàng | Sales org/channel/territory | Tạo đơn, xem khách hàng trong phạm vi | Kiểm soát hạn mức, giá và dữ liệu pháp nhân |
| Shared services | Nhiều pháp nhân theo ủy quyền | Xử lý nghiệp vụ dùng chung | Có audit, phạm vi dữ liệu và phân tách nhiệm vụ |
| Tài khoản tích hợp | API/object cụ thể | Gửi/nhận dữ liệu cần thiết | Quyền tối thiểu, secret riêng, giám sát |

### 10.3. Các câu hỏi SoD

- Người tạo nhà cung cấp có được tự sửa tài khoản ngân hàng và duyệt thanh toán không?
- Người tạo PO có được tự xác nhận nhận hàng hoặc duyệt hóa đơn vượt ngưỡng không?
- Người tạo bút toán có được tự duyệt/post hoặc mở kỳ không?
- Người dùng một pháp nhân có thể chuyển tồn sang pháp nhân khác mà không có chứng từ liên công ty không?
- Quản trị viên kỹ thuật có thể thay đổi dữ liệu tài chính mà không có audit trail không?

Phân quyền cần được kiểm thử bằng cả **ca cho phép** và **ca từ chối**. Nếu không đủ nhân sự để tách nhiệm vụ, phải có kiểm soát bù trừ, người rà soát độc lập và hồ sơ phê duyệt.

## 11. Dữ liệu chủ tổ chức và quản trị vòng đời

### 11.1. Danh mục tổ chức không chỉ là danh sách mã

Một record tổ chức cần có:

| Trường | Ý nghĩa |
|---|---|
| Organization ID | Mã ổn định |
| Organization type | Legal entity, BU, plant, warehouse, cost center… |
| Name/description | Tên hiển thị, đa ngôn ngữ nếu cần |
| Parent ID/hierarchy | Quan hệ cha–con trong đúng cây |
| Legal entity/ledger assignment | Phạm vi pháp lý và kế toán |
| Owner/approver | Người chịu trách nhiệm |
| Effective from/to | Ngày hiệu lực |
| Status | Draft, active, blocked, inactive, retired |
| Source system/external ID | Ánh xạ với hệ thống khác |
| Reporting/operational attributes | COA, currency, calendar, plant, sales/purchasing org… |
| Audit metadata | Người tạo/sửa, thời điểm, lý do, phiên bản |

Không phải mọi loại tổ chức đều có cùng trường. Dùng mô hình thuộc tính theo loại và kiểm tra trường bắt buộc.

### 11.2. Hiệu lực theo thời gian

Tổ chức thay đổi theo ngày: BU được tách, cost center chuyển chủ, nhà máy đổi pháp nhân, kho ngừng hoạt động hoặc công ty đổi tên. Phải phân biệt:

- **Effective date:** ngày thay đổi có hiệu lực nghiệp vụ/pháp lý.
- **Record/update timestamp:** thời điểm dữ liệu được nhập hoặc cập nhật trong ERP.
- **Transaction date/posting date:** ngày giao dịch và ngày ghi sổ.

Ví dụ, cost center CC-IT-01 chuyển từ BU Dịch vụ sang BU Phân phối kể từ 01/07/2027. Giao dịch trước ngày đó phải giữ quan hệ lịch sử theo quy tắc báo cáo đã duyệt; không tự động đổi toàn bộ chứng từ cũ sang BU mới chỉ vì master data hiện tại đã thay đổi.

### 11.3. Không tái sử dụng mã đã ngừng

Khi đóng warehouse WH-01, chuyển trạng thái inactive/retired và giữ lịch sử. Không dùng lại WH-01 cho một kho mới ở địa điểm khác vì chứng từ, báo cáo và tích hợp cũ có thể bị hiểu sai. Nếu cần mở lại cùng kho, dùng quy trình reactivation có phê duyệt và giữ audit trail.

### 11.4. Thay đổi tổ chức cần phân tích tác động

Trước khi tách/sáp nhập pháp nhân, chuyển plant, đổi BU hoặc thay cost center, kiểm tra:

1. Hợp đồng, hóa đơn, mã thuế, ngân hàng và quyền sở hữu hàng/tài sản.
2. Sổ cái, ledger, COA, currency, fiscal calendar và kỳ mở.
3. Đơn hàng mở, PO/GR/AP, SO/delivery/AR và giao dịch liên công ty.
4. Tồn kho, lô/serial, giá vốn, hàng đi đường và kiểm kê.
5. Người dùng, role, workflow, hạn mức và tài khoản dịch vụ.
6. Báo cáo lịch sử, profit/cost center, mapping và KPI.
7. Tích hợp, external ID, WMS/POS/BI và các hệ thống ngoài.
8. Migration, cutover, đối soát và kế hoạch quay lui.

Không thay đổi cây tổ chức trong production chỉ bằng cách đổi tên hoặc parent ID khi chưa đánh giá chứng từ mở và báo cáo lịch sử.

## 12. Liên kết cấu trúc tổ chức với các phân hệ ERP

| Phân hệ | Các cấp tổ chức thường liên quan | Câu hỏi thiết kế |
|---|---|---|
| GL/Finance | Legal entity, company code, ledger, COA, fiscal calendar, profit/cost center | Sổ nào ghi nhận, pháp nhân nào chịu trách nhiệm, kỳ nào mở? |
| AP/Procurement | Legal entity, purchasing org/group, plant, cost center | Ai mua, ai ký PO, nơi nhận và ai chịu chi phí/AP? |
| AR/Sales | Legal entity, sales org, channel, division, profit center | Ai bán, ai xuất hóa đơn, khách nợ pháp nhân nào? |
| Inventory/WMS | Legal entity/stock owner, plant, warehouse, storage location/bin | Tồn thuộc ai, ở đâu, trạng thái nào? |
| Manufacturing/MES | Legal entity, plant, production area, work center | Nhà máy nào sản xuất, chịu chi phí và ghi nhận sản lượng? |
| Fixed Assets | Legal entity, asset location, cost center, depreciation area | Ai sở hữu tài sản, nơi sử dụng và khấu hao theo sổ nào? |
| HR/Payroll | Legal employer, business unit, department, location, cost center | Ai là người sử dụng lao động, bộ phận nào chịu chi phí? |
| Projects/Services | Legal entity, project, BU, cost center, profit center | Hợp đồng thuộc pháp nhân nào, doanh thu/chi phí phân bổ ra sao? |
| Tax/e-invoice | Legal entity, tax registration, branch/establishment, document series | Ai phát hành hóa đơn và nghĩa vụ thuế ở đâu? |
| Consolidation/BI | Group, legal entity, group COA, segment, currency, period | Tổng hợp theo pháp nhân, BU, thị trường và kỳ nào? |

Các khái niệm và quan hệ chính xác phụ thuộc sản phẩm ERP. Ví dụ một sản phẩm có thể dùng business unit cho security boundary, sản phẩm khác dùng BU cho financial reporting; phải kiểm tra tài liệu và cấu hình thực tế trước khi map.

## 13. Giao dịch liên pháp nhân và quyền sở hữu

### 13.1. Khi giao dịch đi qua ranh giới pháp nhân

Ví dụ VN01 bán hàng cho SG01:

1. VN01 là bên bán nếu hợp đồng/hồ sơ xác định như vậy; ghi nhận đơn, xuất kho, hóa đơn và AR theo chính sách.
2. SG01 là bên mua; ghi nhận PO, nhận hàng, hóa đơn AP và tồn/chi phí.
3. Hai bên lưu cùng intercompany transaction ID và đối tác pháp nhân.
4. Đối soát số lượng, giá, tiền tệ, ngày, kỳ và số dư phải thu/phải trả.
5. Group finance thực hiện loại trừ giao dịch nội bộ theo chính sách hợp nhất.

Không dùng BU hoặc kho để thay cho pháp nhân bán/mua. Nếu hàng thuộc VN01 nhưng lưu tại kho dùng chung, việc SG01 lấy hàng phải đi qua quy trình sở hữu và chứng từ phù hợp.

### 13.2. Shared service và phân bổ chi phí

Một trung tâm dịch vụ dùng chung có thể làm kế toán phải trả, IT hoặc nhân sự cho nhiều pháp nhân. Cần phân biệt:

- Người thực hiện nghiệp vụ thuộc đơn vị nào.
- Pháp nhân nào là bên ký hợp đồng/ghi nhận giao dịch.
- Chi phí nhân sự/dịch vụ thuộc pháp nhân nào.
- Có phát sinh chargeback/intercompany invoice hay chỉ phân bổ quản trị nội bộ.
- Driver phân bổ và phê duyệt có phù hợp chính sách không.

Một shared service center không tự động là pháp nhân. Nếu là một pháp nhân riêng cung cấp dịch vụ, phải thiết kế giao dịch liên công ty và nghĩa vụ tương ứng.

### 13.3. Ví dụ phân biệt giao dịch nội bộ và phân bổ quản trị

| Tình huống | Bản chất | ERP cần |
|---|---|---|
| Hai BU cùng một pháp nhân chia chi phí IT | Phân bổ quản trị nội bộ | Cost center/profit center, driver và journal phân bổ theo policy |
| VN01 cung cấp dịch vụ IT cho SG01 | Giao dịch giữa hai pháp nhân | Intercompany invoice/AR/AP, tax và matching |
| Một kho giữ hàng thuộc hai pháp nhân | Chung địa điểm, khác chủ sở hữu | Stock ownership, legal entity, warehouse/bin, kiểm soát xuất |
| Một sales team phục vụ khách của hai pháp nhân | Chung tổ chức bán, khác bên ký hợp đồng | Sales org/territory, legal entity trên đơn và hóa đơn |

## 14. Phương pháp thiết kế cấu trúc tổ chức trong dự án ERP

### 14.1. Bắt đầu từ hoạt động và ranh giới trách nhiệm

Không bắt đầu bằng việc tạo mã tổ chức trong hệ thống. Trước tiên, thu thập:

1. Sơ đồ pháp lý và quyền sở hữu đã được xác nhận.
2. Danh sách pháp nhân, chi nhánh, đăng ký thuế và tài khoản ngân hàng.
3. Danh mục BU, ngành hàng, vùng bán, kênh và đơn vị chịu lợi nhuận.
4. Nhà máy, kho, địa điểm, WMS/MES và quyền sở hữu hàng hóa.
5. Phòng ban, cost center, project, profit center và driver phân bổ.
6. Cấu trúc mua hàng/bán hàng, shared service và ma trận phê duyệt.
7. COA, ledger, tiền tệ, fiscal calendar và báo cáo địa phương/tập đoàn.
8. Hệ thống nguồn, ID cũ, quan hệ tích hợp và lịch sử giao dịch.

Xác nhận mỗi danh mục với **business owner, finance, legal, tax, HR, operations và IT** theo phạm vi. Sơ đồ nhân sự hoặc danh sách mã từ một hệ thống cũ chỉ là đầu vào, không mặc nhiên là cấu trúc đích.

### 14.2. Phân loại ranh giới trước khi chọn cấp ERP

Với từng đơn vị, trả lời:

- Có phải chủ thể pháp lý độc lập không?
- Có sổ kế toán, báo cáo/thuế hoặc tiền tệ riêng không?
- Có chịu trách nhiệm doanh thu/lợi nhuận hay chỉ chịu chi phí?
- Có hoạt động như một địa điểm/nhà máy/kho không?
- Có phát sinh giao dịch mua/bán hoặc chuyển hàng qua pháp nhân khác không?
- Có cần tách dữ liệu/quyền truy cập không?
- Có cần báo cáo theo chiều này và có thể đo bằng dữ liệu nào?

Sau đó chọn đúng đối tượng ERP: legal entity/company code, BU/profit center, cost center, plant, warehouse, sales/purchasing organization hoặc reporting dimension.

### 14.3. Xây dựng mô hình as-is và to-be

| Thành phần | As-is cần khảo sát | To-be cần xác định |
|---|---|---|
| Pháp nhân | Hợp đồng, mã số thuế, sổ, ngân hàng | Legal entity, ledger, COA, currency, calendar |
| BU | Dòng kinh doanh và trách nhiệm hiện tại | BU/profit center/segment và mapping |
| Chi nhánh/site | Địa điểm, đăng ký, hoạt động | Branch, plant, site và owner |
| Kho | Kho vật lý, mã WMS, stock owner | Plant, warehouse, storage location, bin |
| Mua/bán | Ai đàm phán, phát hành, ký, xuất hóa đơn | Purchasing/sales org, channel, approval |
| Chi phí/lợi nhuận | Bộ phận chịu chi phí/doanh thu | Cost center, profit center, project |
| Quyền | Ai tạo/sửa/duyệt/post | Role theo legal entity, BU, site và SoD |
| Báo cáo | File tổng hợp và chiều phân tích | Group hierarchy, COA mapping, reporting dimensions |

### 14.4. Chọn mức chi tiết vừa đủ

Một cấp tổ chức mới nên được tạo khi có nhu cầu quản trị, pháp lý, vận hành hoặc kiểm soát thực sự. Mỗi mã mới làm tăng công việc duy trì master data, mapping, quyền, workflow, migration, báo cáo và kiểm thử.

Không tạo plant cho từng khu vực trong cùng kho nếu chỉ cần storage location/bin. Không tạo profit center cho từng nhân viên nếu cần theo dõi dự án hoặc cost center. Không tạo pháp nhân để giải quyết một yêu cầu phân quyền mà có thể đáp ứng bằng role và data access.

## 15. Quản trị dữ liệu và quyền sở hữu danh mục tổ chức

### 15.1. Data owner và steward

| Dữ liệu | Owner thường gặp | Người quản lý dữ liệu (steward) |
|---|---|---|
| Legal entity, đăng ký pháp lý | Legal/Finance leadership | Legal operations/finance master data |
| BU/profit center | Business leadership/Group controller | Finance controlling |
| Cost center/department | Trưởng đơn vị/HR/Finance | HR/finance master data |
| Plant/warehouse | Operations/supply chain | Warehouse/plant master data |
| Sales organization/channel | Sales leadership | Sales operations |
| Purchasing organization/group | Procurement leadership | Procurement operations |
| COA/ledger/fiscal calendar | Chief accountant/Group controller | Finance systems |
| User-role assignment | Business owner/security | IAM/ERP security administrator |

Vai trò có thể khác giữa tổ chức. Quan trọng là **người đề nghị, người duyệt, người cập nhật và người kiểm tra** được xác định, đặc biệt với thay đổi pháp nhân, tài khoản, kỳ kế toán và quyền.

### 15.2. Quy trình tạo/sửa/ngừng mã tổ chức

1. Người đề nghị cung cấp loại tổ chức, lý do, phạm vi, parent, owner và ngày hiệu lực.
2. Owner kiểm tra nhu cầu và tránh trùng lặp.
3. Legal/Finance/HR/Operations xác nhận tác động theo loại đối tượng.
4. Data steward kiểm tra mã, thuộc tính, mapping và quan hệ.
5. Người có thẩm quyền phê duyệt.
6. ERP master data team cập nhật theo change window.
7. Tích hợp và báo cáo nhận mapping/version mới.
8. Kiểm tra quyền, workflow, báo cáo và giao dịch thử.
9. Lưu audit trail và thông báo các bên liên quan.

### 15.3. Không xóa lịch sử

Khi pháp nhân đóng hoặc cost center ngừng hoạt động, đặt trạng thái inactive/retired theo quy tắc và ngày hiệu lực. Không xóa record đã có chứng từ. Nếu cần hợp nhất mã, giữ bảng mapping cũ–mới, ngày hiệu lực và cách truy xuất báo cáo lịch sử.

## 16. Migration cấu trúc tổ chức và dữ liệu liên quan

### 16.1. Phân nhóm dữ liệu cần di chuyển

| Nhóm | Ví dụ | Kiểm soát |
|---|---|---|
| Pháp nhân và đăng ký | Legal entity, company code, tax registration, bank | So với hồ sơ đã duyệt; kiểm tra ngày hiệu lực |
| Hierarchy tổ chức | Group, BU, branch, department, cost center | Không có parent sai, vòng lặp hoặc node mồ côi |
| Địa điểm/vận hành | Plant, warehouse, storage location, bin | Mapping WMS, stock owner và tồn theo pháp nhân |
| Mua/bán | Sales org, purchasing org, channel, group | Mapping đơn mở, khách/NCC, hợp đồng |
| Tài chính | COA, ledger, profit/cost center, calendar | Balancing, mapping báo cáo, dimension bắt buộc |
| Người dùng/quyền | User, role, legal entity scope, approver | SoD, quyền tối thiểu, thu hồi người cũ |
| Giao dịch mở | PO, GR, AP, SO, delivery, AR, stock transfer | Phần đã xử lý/còn mở, ID cũ–mới |
| Báo cáo lịch sử | Số dư, kết quả theo BU/segment | Giữ chiều lịch sử hoặc có mapping chuyển đổi |

### 16.2. Những lỗi migration thường gặp

- Gộp hai legal entity thành một do tên hiển thị giống nhau.
- Chuyển cost center sang BU mới rồi làm thay đổi phân tích lịch sử.
- Tải plant/warehouse mà không giữ stock owner và legal entity.
- Tải user-role nhưng quên giới hạn pháp nhân hoặc quyền phê duyệt cũ.
- Mapping sales/purchasing org không khớp pháp nhân trên chứng từ mở.
- Nạp AR/AP chi tiết và số dư GL trùng nhau.
- Đóng mã cũ nhưng quên external ID, khiến tích hợp vẫn gửi mã đã retired.

### 16.3. Kiểm soát migration

Với từng loại đối tượng, ghi:

- Số bản ghi nguồn, số hợp lệ, số chuyển, số từ chối và số chờ xử lý.
- Mapping ID cũ–mới, parent ID, owner, effective date và status.
- Các thuộc tính bắt buộc và rule validation.
- Chứng từ/số dư đang tham chiếu đến mã cũ.
- Bằng chứng đối soát, người xác nhận và quyết định ngoại lệ.

Chỉ chuyển sang cutover khi cấu trúc tổ chức, dữ liệu chủ và giao dịch mở đã được xác nhận; không dùng báo cáo “import thành công” làm bằng chứng duy nhất.

## 17. Kiểm thử SIT/UAT cấu trúc tổ chức

### 17.1. Ma trận kiểm thử mẫu

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| ORG-01 | Tạo đơn bán tại VN01 với BU Phân phối và kho VN-W01 | Pháp nhân, sales org, profit center và kho được xác định đúng. |
| ORG-02 | Một BU hoạt động tại VN01 và SG01 | Báo cáo BU tổng hợp được nhưng giao dịch pháp lý vẫn tách đúng pháp nhân. |
| ORG-03 | Một địa điểm kho dùng chung tồn của VN01 và SG01 | Stock owner/legal entity không bị lẫn; xuất đúng quyền và chứng từ. |
| ORG-04 | Người dùng VN01 truy cập chứng từ SG01 | Bị từ chối nếu không có ủy quyền; log truy cập được lưu. |
| ORG-05 | Người thuộc shared services xử lý cho hai pháp nhân | Chỉ thao tác trong phạm vi được cấp; audit trail thể hiện pháp nhân. |
| ORG-06 | Chuyển cost center sang BU mới từ ngày hiệu lực | Giao dịch trước/sau ngày chuyển được phân tích đúng theo policy. |
| ORG-07 | Ngừng một warehouse đang có tồn và chứng từ mở | Không xóa lịch sử; ngăn giao dịch mới theo policy và xử lý tồn còn lại. |
| ORG-08 | Purchasing org tập đoàn phát hành PO cho SG01 | Pháp nhân mua, địa điểm nhận, AP và approver được xác định đúng. |
| ORG-09 | Chuyển hàng liên công ty VN01 → SG01 | Chứng từ bán/mua, stock owner, AR/AP và intercompany ID đối soát được. |
| ORG-10 | Tải hierarchy tổ chức có parent ID sai/vòng lặp | Dữ liệu bị chặn hoặc đưa vào lỗi có thể xử lý, không tạo cây hỏng. |
| ORG-11 | Đổi parent hoặc tên BU | Báo cáo lịch sử, quyền và mapping không bị đổi sai ngoài phạm vi. |
| ORG-12 | Nạp dữ liệu user-role từ hệ cũ | Quyền mới khớp ma trận, tài khoản nghỉ việc/role dư bị thu hồi. |

### 17.2. Ca kiểm thử phải có đủ dữ liệu

Mỗi ca ghi:

- Test ID, requirement/blueprint liên quan, pháp nhân và phạm vi tổ chức.
- Master data, parent hierarchy, effective date và trạng thái.
- User/role, quyền được phép và thao tác bị cấm.
- Chứng từ đầu vào, kho, BU, cost/profit center, ledger và period.
- Kết quả kỳ vọng, kết quả thực tế, log, journal và báo cáo.
- Defect/retest, người chạy, người xác nhận và phiên bản cấu hình.

### 17.3. Tiêu chí nghiệm thu minh họa

1. 100% pháp nhân thuộc phạm vi có mã, hồ sơ, ledger, COA và owner được xác nhận.
2. Các BU và dimension quản trị có mục đích, owner, parent và mapping rõ; không tạo pháp nhân giả để phục vụ báo cáo.
3. Plant/warehouse gắn đúng pháp nhân/stock owner; tồn và chứng từ được phân biệt theo quyền sở hữu.
4. Các giao dịch trọng yếu gán đúng legal entity, sales/purchasing org và financial dimensions.
5. Role/data access ngăn truy cập trái phép giữa pháp nhân; shared service có ủy quyền và audit.
6. Thay đổi tổ chức theo effective date không làm biến đổi sai chứng từ lịch sử.
7. Migration hierarchy và master data không có bản ghi mồ côi/trùng chưa giải thích.
8. Báo cáo BU/profit center có thể đối soát về GL theo pháp nhân.
9. Giao dịch intercompany có ID chung và đối soát được hai chiều.

Các ngưỡng và phạm vi phải được dự án phê duyệt; số 100% ở đây là mẫu tiêu chí cho danh mục trọng yếu thuộc phạm vi, không phải cam kết chung cho mọi loại dữ liệu.

## 18. Tình huống tổng hợp: một tập đoàn, hai pháp nhân, hai BU và kho dùng chung

### 18.1. Bối cảnh giả định

Northstar Group có hai pháp nhân:

- **VN01:** hoạt động tại Việt Nam, functional currency VND.
- **SG01:** hoạt động tại Singapore, functional currency SGD.

Cả hai cùng kinh doanh hai BU: **Phân phối** và **Dịch vụ kỹ thuật**. Group muốn báo cáo lợi nhuận theo BU, trong khi kế toán và thuế phải tách theo pháp nhân. Một kho vật lý tại Việt Nam được dùng để lưu hàng của VN01 và hàng gửi/thuộc SG01 theo thỏa thuận được duyệt. Shared Services Center tại tập đoàn xử lý một số nghiệp vụ kế toán và IT cho cả hai công ty.

### 18.2. Mô hình tổ chức gợi ý

~~~mermaid
flowchart TB
    GROUP["Northstar Group"] --> VN["VN01 - Legal entity"]
    GROUP --> SG["SG01 - Legal entity"]
    GROUP --> BU1["BU Phân phối - reporting dimension"]
    GROUP --> BU2["BU Dịch vụ - reporting dimension"]
    VN --> VP["Plant/Kho VN-W01"]
    SG --> SP["Stock owner SG01 tại địa điểm dùng chung"]
    VP --> VST["Tồn thuộc VN01"]
    SP --> SST["Tồn thuộc SG01"]
    GROUP --> SSC["Shared Services Center"]
    SSC --> VN
    SSC --> SG
~~~

Sơ đồ thể hiện quan hệ quản trị và phục vụ; BU là dimension xuyên pháp nhân chứ không phải công ty con pháp lý. Kho vật lý dùng chung nhưng tồn phải phân biệt owner.

### 18.3. Bảng phân loại

| Đối tượng | Cách mô hình hóa | Lý do |
|---|---|---|
| Northstar Group | Group/consolidation hierarchy | Báo cáo hợp nhất và chính sách chung |
| VN01, SG01 | Hai legal entity/company code theo thiết kế ERP | Hai chủ thể pháp lý và sổ riêng |
| BU Phân phối, BU Dịch vụ | Profit center/segment hoặc dimension tương ứng | Báo cáo lợi nhuận theo dòng kinh doanh |
| Kho VN-W01 | Plant/warehouse/storage location theo ERP/WMS | Quản lý địa điểm và hoạt động vật lý |
| Tồn của VN01 và SG01 | Stock ownership/legal entity dimension | Phân biệt quyền sở hữu hàng |
| Shared Services Center | Cost center/organizational unit; có thể là pháp nhân riêng nếu thực tế pháp lý xác định | Phân biệt đơn vị phục vụ với chủ thể ghi nhận |
| Sales VN/SG | Sales organization gắn với pháp nhân theo mô hình | Hợp đồng, hóa đơn và công nợ đúng công ty |
| Group Purchasing | Purchasing organization tập trung hoặc contract owner | Đàm phán chung nhưng PO/AP thuộc pháp nhân mua |

### 18.4. Phân bổ chi phí IT giả định

Shared Services phát sinh 100.000.000 VND chi phí IT trong tháng. Driver được duyệt theo số người dùng: VN01 70%, SG01 30%. Nếu đây là chi phí thuộc cùng một pháp nhân, có thể phân bổ nội bộ theo cost center. Nếu Shared Services thuộc một pháp nhân riêng cung cấp dịch vụ cho VN01/SG01, cần xử lý như giao dịch liên công ty theo chính sách và quy định áp dụng.

| Bên nhận | Tỷ lệ | Giá trị |
|---|---:|---:|
| VN01 | 70% | 70.000.000 VND |
| SG01 | 30% | 30.000.000 VND |
| **Tổng** | **100%** | **100.000.000 VND** |

Nếu SG01 ghi sổ SGD, số phân bổ phải được xử lý theo mô hình kế toán/liên công ty và tỷ giá được phê duyệt; không ghi 30.000.000 VND trực tiếp vào sổ SGD mà thiếu quy tắc quy đổi.

### 18.5. Các ca kiểm thử phải chạy

1. Đơn bán BU Phân phối tại VN01: doanh thu/AR ghi VN01, profit center Phân phối, kho và tồn đúng owner.
2. Đơn dịch vụ BU Dịch vụ tại SG01: doanh thu/AR ghi SG01, BU Dịch vụ và kỳ địa phương SG01.
3. Xuất hàng thuộc SG01 từ kho dùng chung: kiểm tra owner và chứng từ liên công ty nếu hàng được chuyển từ VN01.
4. Shared Services xử lý AP cho hai công ty: role được cấp đúng hai pháp nhân, audit trail phân biệt VN01/SG01.
5. Báo cáo group theo BU: tổng BU Phân phối và Dịch vụ có thể drill-down về pháp nhân, tài khoản và chứng từ.

## 19. Bài tập tự thực hành

**Tình huống giả định:** Công ty Orion Group đang triển khai ERP cho:

- **OR-VN:** pháp nhân tại Việt Nam.
- **OR-SG:** pháp nhân tại Singapore.
- Hai BU dùng chung: **Thiết bị** và **Dịch vụ bảo trì**.
- Một kho vật lý ở Việt Nam nhận hàng cho cả hai pháp nhân.
- Bộ phận mua hàng tập đoàn đàm phán hợp đồng khung; từng pháp nhân phát hành PO và thanh toán nhà cung cấp.
- Trung tâm IT tập đoàn phục vụ cả hai pháp nhân.

**Yêu cầu:**

1. Xác định các đối tượng nào là legal entity, BU, profit center, cost center, plant/warehouse, purchasing organization và shared service.
2. Vẽ hai cấu trúc riêng: legal hierarchy và management/reporting dimensions.
3. Đề xuất trường dữ liệu bắt buộc cho legal entity, BU, cost center, plant và warehouse.
4. Mô tả cách quản lý tồn của OR-VN và OR-SG trong cùng kho vật lý.
5. Đề xuất role scope cho kế toán pháp nhân, quản lý kho, quản lý BU và shared services.
6. Xây ba ca SIT/UAT, gồm giao dịch liên pháp nhân, quyền truy cập và thay đổi tổ chức theo ngày hiệu lực.
7. Nêu năm lỗi migration có thể xảy ra và phép kiểm tra phát hiện.
8. Đề xuất tiêu chí nghiệm thu cho báo cáo BU và đối soát GL theo pháp nhân.

### 19.1. Gợi ý tự đối chiếu

- OR-VN và OR-SG là hai pháp nhân; hai BU là chiều kinh doanh xuyên pháp nhân, không phải hai công ty.
- Kho vật lý có thể dùng chung nhưng stock balance phải giữ owner/legal entity và trạng thái hàng; không xuất hàng của OR-SG như hàng OR-VN.
- Purchasing organization tập đoàn có thể đàm phán/hợp đồng khung; PO, hóa đơn và AP vẫn xác định pháp nhân mua theo hợp đồng.
- Shared Services Center là đơn vị vận hành/cost center nếu chỉ là bộ phận nội bộ; chỉ là legal entity nếu có chủ thể pháp lý riêng được xác nhận.
- Kế toán pháp nhân có quyền trong company/ledger được giao; quản lý BU xem báo cáo dimension trong phạm vi; kho chỉ xử lý địa điểm/stock owner được phép; shared service có ủy quyền nhiều pháp nhân và audit.
- Migration cần kiểm tra parent ID, mapping mã cũ–mới, owner của tồn, cost/profit center, user-role và giao dịch mở.
- Báo cáo BU phải drill-down được về legal entity, account và chứng từ; tổng số theo pháp nhân phải đối soát với GL, tránh double counting giữa dimension và legal entity.

## 20. Checklist thiết kế và nghiệm thu cấu trúc tổ chức

### Thiết kế nghiệp vụ/pháp lý

- [ ] Danh sách pháp nhân và quan hệ sở hữu được xác nhận từ nguồn có thẩm quyền.
- [ ] Đã phân biệt pháp nhân, BU, chi nhánh, site, plant, warehouse và dimension báo cáo.
- [ ] Legal entity gắn đúng sổ, COA, currency, calendar, thuế và ngân hàng.
- [ ] BU/profit center phản ánh trách nhiệm kinh doanh, không dùng thay ranh giới pháp lý.
- [ ] Cost center có owner, ngân sách và quy tắc phân bổ.
- [ ] Sales/purchasing organization xác định đúng bên ký hợp đồng, phát hành chứng từ và thanh toán.
- [ ] Kho dùng chung phân biệt stock owner và quy trình chuyển liên công ty.

### Dữ liệu và kiểm soát

- [ ] Mã tổ chức duy nhất, ổn định, có parent, owner, trạng thái và ngày hiệu lực.
- [ ] Có data owner/steward và quy trình tạo/sửa/ngừng mã.
- [ ] Không tái sử dụng ID hoặc xóa record có chứng từ lịch sử.
- [ ] Mapping sang ERP/WMS/POS/HR/BI và hệ thống ngoài có version.
- [ ] Quyền theo pháp nhân, BU, site và chức năng; SoD được phân tích.
- [ ] Shared service và tài khoản tích hợp có quyền tối thiểu, audit và chủ trách nhiệm.

### Migration và kiểm thử

- [ ] Hierarchy không có vòng lặp, parent sai, bản ghi mồ côi hoặc trùng chưa xử lý.
- [ ] Số dư, tồn, giao dịch mở và user-role được mapping theo phạm vi tổ chức.
- [ ] Có ca thử giao dịch thường, liên công ty, kho dùng chung và thay đổi effective date.
- [ ] Có ca thử quyền được phép và quyền bị từ chối.
- [ ] Báo cáo BU/profit center drill-down được về GL theo pháp nhân.
- [ ] Đối soát liên công ty và tồn kho có chủ xác nhận.
- [ ] Defect và chênh lệch chưa giải thích được xử lý theo gate đã duyệt.
- [ ] Cutover, thông báo người dùng, runbook và hỗ trợ sau go-live sẵn sàng.

**Kết quả cần đạt** là mô hình tổ chức ERP phản ánh đúng chủ thể pháp lý, trách nhiệm kinh doanh và hoạt động vận hành; các chiều báo cáo không làm sai sổ pháp nhân; dữ liệu và quyền có thể quản trị theo thời gian; và mọi giao dịch có thể truy ngược về đúng pháp nhân, đơn vị, địa điểm và người chịu trách nhiệm.
