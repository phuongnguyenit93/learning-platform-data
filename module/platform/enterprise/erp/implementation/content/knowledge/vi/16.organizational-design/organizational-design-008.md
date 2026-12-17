# Liên kết cấu trúc tổ chức với phân quyền và phạm vi báo cáo

## 1. Vì sao cấu trúc tổ chức là nền tảng của phân quyền và báo cáo ERP?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Khi ERP phục vụ nhiều pháp nhân, đơn vị kinh doanh, nhà máy, kho và phòng ban, hệ thống phải hiểu rõ **ai làm việc cho đơn vị nào, được thao tác trên phạm vi dữ liệu nào và được xem báo cáo ở cấp nào**.

**Cấu trúc tổ chức trong ERP** là mô hình các đơn vị và quan hệ giữa chúng được biểu diễn bằng những đối tượng tổ chức có ý nghĩa nghiệp vụ. Mô hình này có thể bao gồm pháp nhân, công ty, đơn vị kinh doanh, tổ chức bán hàng, tổ chức mua hàng, nhà máy, kho, bộ phận, trung tâm chi phí, trung tâm lợi nhuận và các cấp quản trị khác. Tên gọi, quan hệ và cách dùng khác nhau tùy nền tảng ERP; cần thiết kế theo mô hình quản trị và khả năng của giải pháp đã chọn.

Từ mô hình tổ chức, doanh nghiệp xác định:

- **Phạm vi thực hiện:** giao dịch được tạo, phê duyệt, ghi nhận hoặc xử lý cho pháp nhân, nhà máy, kho hay đơn vị nào.
- **Phạm vi truy cập:** người dùng được xem, tạo, sửa, duyệt hoặc xuất dữ liệu của đơn vị nào.
- **Phạm vi báo cáo:** người dùng xem dữ liệu cá nhân, phòng ban, đơn vị, vùng, toàn doanh nghiệp hay báo cáo hợp nhất.
- **Trách nhiệm và kiểm soát:** ai sở hữu dữ liệu, ai chịu trách nhiệm nghiệp vụ, ai phê duyệt và ai được giám sát.

Nếu cấu trúc tổ chức thiết kế sai hoặc không được quản trị, hệ quả có thể lan rộng: người dùng thấy dữ liệu ngoài trách nhiệm, báo cáo quản trị cộng trùng hoặc bỏ sót, giao dịch hạch toán sai pháp nhân, phê duyệt không đúng cấp và việc mở thêm đơn vị trở nên tốn kém. Vì vậy, cấu trúc tổ chức cần được thiết kế cùng mô hình vai trò, quy tắc phân quyền và yêu cầu báo cáo ngay từ giai đoạn To-Be, thay vì chỉ tạo mã đơn vị để hoàn tất cấu hình.

**Nguyên tắc cốt lõi:** Cấu trúc tổ chức xác định phạm vi nghiệp vụ và dữ liệu; vai trò xác định người dùng có thể làm gì; quy tắc truy cập xác định họ được làm điều đó trên phạm vi nào; mô hình báo cáo xác định dữ liệu được tổng hợp và trình bày ra sao.

## 2. Phân biệt các lớp trong mô hình tổ chức ERP

Không nên coi mọi mã tổ chức trong ERP là một cấp phòng ban. Một đối tượng có thể phục vụ mục đích pháp lý, bán hàng, mua hàng, kho vận hoặc quản trị chi phí. Thiết kế cần làm rõ ý nghĩa và quan hệ của từng đối tượng.

| Lớp tổ chức | Ý nghĩa thường gặp | Ví dụ sử dụng |
|---|---|---|
| **Tập đoàn/Group** | Cấp quản trị bao trùm nhiều pháp nhân hoặc đơn vị. | Báo cáo hợp nhất, chính sách và mục tiêu chung. |
| **Pháp nhân/Legal entity** | Chủ thể pháp lý chịu trách nhiệm giao dịch, tài sản, nghĩa vụ và báo cáo theo quy định. | Công ty A, Công ty B. |
| **Company code/đơn vị kế toán** | Đơn vị ghi sổ và lập báo cáo tài chính theo mô hình ERP. | Một mã công ty tương ứng pháp nhân hoặc phạm vi kế toán được cấu hình. |
| **Business unit/đơn vị kinh doanh** | Đơn vị quản trị sản phẩm, thị trường hoặc kết quả kinh doanh. | Hàng tiêu dùng, thiết bị công nghiệp. |
| **Sales organization/tổ chức bán hàng** | Đơn vị chịu trách nhiệm bán hàng theo mô hình thương mại. | Kênh nội địa, kênh xuất khẩu hoặc vùng bán hàng. |
| **Purchasing organization/tổ chức mua hàng** | Đơn vị chịu trách nhiệm mua sắm và điều kiện thương mại. | Mua hàng tập trung hoặc mua hàng tại nhà máy. |
| **Plant/nhà máy hoặc cơ sở** | Địa điểm sản xuất, tiếp nhận, xuất hàng hoặc vận hành. | Nhà máy miền Nam, trung tâm phân phối. |
| **Storage location/kho** | Phạm vi quản lý tồn kho trong một cơ sở theo thiết kế ERP. | Kho nguyên liệu, kho thành phẩm. |
| **Department/phòng ban** | Đơn vị tổ chức nhân sự và trách nhiệm công việc. | Kế toán phải trả, bán hàng, nhân sự. |
| **Cost center/trung tâm chi phí** | Đối tượng tập hợp và kiểm soát chi phí theo trách nhiệm. | Bộ phận bảo trì, hành chính, sản xuất. |
| **Profit center/trung tâm lợi nhuận** | Đối tượng theo dõi kết quả hoạt động hoặc trách nhiệm lợi nhuận. | Ngành hàng, vùng kinh doanh. |
| **Segment/đơn vị phân đoạn báo cáo** | Chiều phân loại phục vụ báo cáo quản trị hoặc báo cáo tài chính theo yêu cầu. | Nhóm sản phẩm, thị trường hoặc phân khúc. |

Các khái niệm trên **không đồng nhất và không phải hệ thống ERP nào cũng triển khai chúng theo cùng cấu trúc**. Ví dụ, company code và legal entity có thể tương ứng một-một trong một mô hình, nhưng một số kiến trúc có thể cần nhiều đơn vị ghi sổ cho một pháp nhân hoặc mô hình kế toán đặc thù. Phải xác nhận cách biểu diễn với solution architect và chuyên gia tài chính trước khi tạo mã.

### 2.1. Mô hình phân cấp và quan hệ nhiều chiều

Một cây tổ chức đơn giản có thể biểu diễn tập đoàn → pháp nhân → đơn vị kinh doanh → phòng ban. Tuy nhiên, giao dịch ERP thường chịu ảnh hưởng của nhiều chiều cùng lúc:

- Một nhà máy có thể phục vụ nhiều đơn vị kinh doanh.
- Một tổ chức bán hàng có thể bán sản phẩm từ nhiều nhà máy.
- Một trung tâm chi phí có thể được phân bổ cho nhiều hoạt động hoặc địa điểm theo quy tắc.
- Một người dùng có thể làm việc cho một phòng ban nhưng được ủy quyền xử lý giao dịch của nhiều kho.
- Một báo cáo có thể tổng hợp theo pháp nhân, vùng, sản phẩm và kỳ tài chính.

Do đó, mô hình tổ chức cần thể hiện **cả phân cấp lẫn quan hệ nghiệp vụ**, tránh ép mọi quan hệ thành một cây duy nhất.

### 2.2. Không dùng một mã tổ chức để thay thế mọi chiều quản trị

Ví dụ, không nên dùng mã phòng ban làm mã pháp nhân hoặc mã kho chỉ vì tiện nhập liệu. Một mã cần có định nghĩa, chủ sở hữu, phạm vi hiệu lực và quy tắc sử dụng. Nếu cùng một đối tượng được dùng cho kế toán, bán hàng và nhân sự mà không phân biệt ý nghĩa, thay đổi cơ cấu phòng ban có thể vô tình làm thay đổi báo cáo hoặc quyền giao dịch.

## 3. Thiết kế mô hình tổ chức từ yêu cầu nghiệp vụ

Mô hình tổ chức không nên bắt đầu bằng việc sao chép sơ đồ nhân sự hiện tại. Cần xuất phát từ **cách doanh nghiệp ghi nhận giao dịch, chịu trách nhiệm pháp lý, quản trị hoạt động và lập báo cáo**.

### 3.1. Thu thập yêu cầu theo bốn góc nhìn

| Góc nhìn | Câu hỏi cần trả lời | Đầu mối xác nhận |
|---|---|---|
| Pháp lý/kế toán | Pháp nhân nào ký hợp đồng, sở hữu tài sản, ghi nhận doanh thu/chi phí và lập báo cáo? Có yêu cầu sổ sách hoặc đồng tiền riêng không? | Tài chính, kế toán trưởng, pháp chế/thuế khi áp dụng. |
| Vận hành | Ai bán, mua, sản xuất, lưu kho, xuất hàng và chịu trách nhiệm từng quy trình? | Chủ quy trình, vận hành, mua hàng, bán hàng, kho. |
| Nhân sự/quản trị | Người dùng thuộc đơn vị nào, báo cáo cho ai, được ủy quyền trong phạm vi nào? | Nhân sự, quản lý đơn vị, chủ quy trình. |
| Báo cáo/quản trị hiệu quả | Ban lãnh đạo cần xem kết quả theo pháp nhân, vùng, ngành hàng, trung tâm chi phí hay chiều nào? | CFO, controller, business owner, FP&A. |

Thu thập thêm danh sách đơn vị hiện tại và dự kiến, quan hệ sở hữu, mã đang dùng, địa điểm, phạm vi giao dịch, hệ thống nguồn, ngày hiệu lực và kế hoạch mở/đóng đơn vị.

### 3.2. Xác định đối tượng tổ chức theo câu hỏi quyết định

Với mỗi đối tượng, hãy hỏi:

1. Đối tượng đại diện cho pháp lý, nghiệp vụ, địa điểm hay quản trị tài chính?
2. Nó có phát sinh giao dịch hoặc chịu trách nhiệm ghi nhận nào?
3. Có cần tách báo cáo, sổ cái, thuế, tiền tệ, tồn kho hoặc phê duyệt không?
4. Quan hệ với các đối tượng khác là một-một, một-nhiều hay nhiều-nhiều?
5. Ai sở hữu mã, ai tạo/sửa, ai phê duyệt và ai chịu trách nhiệm khi thay đổi?
6. Đối tượng có thời điểm bắt đầu/kết thúc hiệu lực không?
7. Khi mở pháp nhân, nhà máy hoặc kho mới, mô hình có thể mở rộng mà không phá vỡ báo cáo và quyền hiện có không?

Không tạo một đơn vị tổ chức mới chỉ vì một nhóm muốn có báo cáo riêng nếu chiều báo cáo hoặc thuộc tính phân tích đã đáp ứng được nhu cầu. Ngược lại, không gộp hai pháp nhân độc lập chỉ để giảm số mã nếu điều đó làm sai phạm vi kế toán, thuế hoặc trách nhiệm pháp lý.

### 3.3. Phân biệt tổ chức pháp lý và tổ chức quản trị

**Cấu trúc pháp lý** thường ổn định hơn, liên quan đến pháp nhân, ghi sổ và nghĩa vụ báo cáo. **Cấu trúc quản trị** có thể thay đổi theo vùng, sản phẩm, bộ phận hoặc người quản lý. Không nên buộc mọi thay đổi quản lý nội bộ phải tạo pháp nhân hoặc company code mới.

Ví dụ, doanh nghiệp đổi cách chia vùng bán hàng từ Bắc/Nam thành ba vùng thương mại không nhất thiết cần thay đổi company code. Có thể quản lý bằng sales organization, sales office, profit center hoặc chiều phân tích phù hợp với nền tảng. Cần chọn đúng đối tượng theo tác động nghiệp vụ và báo cáo.

## 4. Liên kết cấu trúc tổ chức với mô hình phân quyền

### 4.1. Ba thành phần của quyền truy cập

Một thiết kế phân quyền ERP cần phân biệt:

- **Vai trò (role):** nhóm nhiệm vụ người dùng được phép thực hiện, ví dụ lập đơn mua, duyệt hóa đơn, xem báo cáo tồn kho.
- **Phạm vi tổ chức (organizational scope):** đơn vị hoặc đối tượng mà quyền đó áp dụng, ví dụ company code 1000, plant HN01, storage location KHO-A.
- **Hành động và mức truy cập (authorization/action):** xem, tạo, sửa, xóa, duyệt, phát hành, ghi sổ hoặc xuất dữ liệu.

Có thể mô tả một quyền theo dạng:

**Người dùng → Vai trò → Hành động được phép → Phạm vi tổ chức → Điều kiện dữ liệu**

Ví dụ, nhân viên kho có vai trò **Warehouse Clerk**, được tạo phiếu nhập/xuất trong plant P01 và storage location S01, nhưng không được sửa cấu hình định giá hoặc xem tồn kho của mọi pháp nhân. Quản lý kho có thể xem báo cáo tồn kho của các kho thuộc plant được giao; quyền duyệt điều chỉnh tồn kho phải là quyền riêng và chịu kiểm soát phù hợp.

### 4.2. Ma trận vai trò – phạm vi tổ chức

| Vai trò | Hành động | Phạm vi tổ chức ví dụ | Giới hạn |
|---|---|---|---|
| Sales Clerk | Tạo/sửa đơn bán trước khi phát hành | Sales organization được gán, nhóm khách hàng theo chính sách | Không tự duyệt chiết khấu ngoại lệ. |
| Sales Manager | Duyệt đơn/chiết khấu theo ngưỡng | Sales organization hoặc vùng phụ trách | Không được duyệt giao dịch ngoài phạm vi nếu không có ủy quyền. |
| AP Accountant | Ghi nhận hóa đơn phải trả | Company code được gán | Không tự tạo và duyệt cùng một nhà cung cấp nếu vi phạm SoD. |
| Warehouse Clerk | Nhập/xuất/điều chuyển kho | Plant và storage location được gán | Không tự phê duyệt điều chỉnh tồn kho vượt ngưỡng. |
| Plant Manager | Xem báo cáo và phê duyệt nghiệp vụ tại cơ sở | Plant được phụ trách | Không mặc nhiên có quyền toàn bộ pháp nhân. |
| Financial Controller | Xem/đối chiếu sổ và báo cáo | Company code hoặc nhóm pháp nhân được giao | Quyền ghi sổ và quyền xem báo cáo phải được phân biệt. |
| Group CFO | Xem báo cáo hợp nhất | Phạm vi tập đoàn được phê duyệt | Không mặc nhiên có quyền sửa giao dịch tại từng pháp nhân. |

Phạm vi tổ chức phải được cấu hình ở đúng đối tượng mà ERP sử dụng. Không phải mọi vai trò đều dùng company code; vai trò kho có thể cần plant/storage location, vai trò bán hàng cần sales organization/distribution channel, còn báo cáo quản trị có thể cần profit center hoặc segment.

### 4.3. Áp dụng nguyên tắc quyền tối thiểu

Người dùng chỉ nên có quyền cần thiết để thực hiện nhiệm vụ được giao trong phạm vi trách nhiệm. Cần phân biệt:

- Quyền xem dữ liệu với quyền tạo/sửa giao dịch.
- Quyền khởi tạo với quyền phê duyệt.
- Quyền vận hành với quyền cấu hình/quản trị hệ thống.
- Quyền truy cập dữ liệu chi tiết với quyền xem báo cáo tổng hợp.
- Quyền hiện tại với quyền ủy quyền tạm thời.

Không cấp quyền toàn tập đoàn chỉ vì người dùng cần xem một báo cáo hợp nhất. Có thể cấp quyền đọc báo cáo tổng hợp theo vai trò, trong khi quyền giao dịch chi tiết vẫn bị giới hạn theo pháp nhân hoặc đơn vị.

### 4.4. Kế thừa và ngoại lệ quyền

Một số mô hình cho phép vai trò kế thừa theo cấp tổ chức: người quản lý vùng xem được dữ liệu các đơn vị con. Nếu dùng kế thừa, phải xác định rõ:

- Quan hệ cha-con nào được dùng để mở rộng quyền.
- Kế thừa áp dụng cho quyền xem, quyền giao dịch hay cả hai.
- Đơn vị nào bị loại trừ hoặc có giới hạn đặc biệt.
- Khi chuyển người dùng sang đơn vị khác, quyền cũ có được thu hồi tự động không.
- Ai được duyệt ngoại lệ và thời hạn của ngoại lệ.

Không mặc định quản lý cấp trên được phép sửa giao dịch của mọi đơn vị cấp dưới. Quyền tổng hợp và quyền tác động lên giao dịch là hai nhu cầu khác nhau.

## 5. Liên kết cấu trúc tổ chức với phạm vi báo cáo

### 5.1. Báo cáo vận hành, quản trị và tài chính có phạm vi khác nhau

| Loại báo cáo | Phạm vi thường dùng | Ví dụ |
|---|---|---|
| Báo cáo giao dịch | Người dùng, kho, tổ chức bán hàng/mua hàng hoặc đơn vị chịu trách nhiệm | Đơn bán đang chờ xử lý của sales organization. |
| Báo cáo vận hành | Nhà máy, kho, bộ phận hoặc khu vực | Tồn kho theo plant/storage location. |
| Báo cáo quản trị | Business unit, vùng, profit center, cost center hoặc sản phẩm | Doanh thu và biên lợi nhuận theo ngành hàng. |
| Báo cáo tài chính pháp nhân | Company code/legal entity, sổ cái và kỳ kế toán | Bảng cân đối kế toán, kết quả kinh doanh của pháp nhân. |
| Báo cáo hợp nhất tập đoàn | Nhóm pháp nhân và quy tắc hợp nhất | Báo cáo tài chính hợp nhất, loại trừ giao dịch nội bộ. |

Một người dùng có thể được phép xem báo cáo tổng hợp toàn vùng nhưng chỉ được thao tác giao dịch ở đơn vị của mình. Cần tách **phạm vi dữ liệu báo cáo** khỏi **phạm vi quyền giao dịch** trong thiết kế role và kiểm thử.

### 5.2. Thiết kế chiều báo cáo nhất quán

Mỗi chỉ tiêu cần xác định các chiều phân tích được dùng, chẳng hạn:

- Pháp nhân/company code.
- Business unit, vùng hoặc kênh bán.
- Plant, storage location hoặc địa điểm.
- Cost center, profit center hoặc segment.
- Sản phẩm, nhóm sản phẩm, khách hàng và nhà cung cấp.
- Kỳ tài chính, đồng tiền và loại tiền báo cáo.

Không phải chiều nào cũng là đối tượng tổ chức. Sản phẩm, khách hàng và kênh có thể là master data hoặc chiều phân tích riêng. Cần xác định nguồn dữ liệu và quan hệ ánh xạ để tránh dùng sai đối tượng.

### 5.3. Phân biệt báo cáo pháp nhân và báo cáo quản trị

Báo cáo pháp nhân phải dựa trên sổ sách và quy tắc kế toán áp dụng cho pháp nhân. Báo cáo quản trị có thể phân loại lại doanh thu/chi phí theo vùng, sản phẩm hoặc profit center. Hai báo cáo có thể dùng cùng giao dịch nguồn nhưng khác cách phân loại và mục đích.

Ví dụ, một đơn bán thuộc company code 1000, được thực hiện từ plant P01 và gắn profit center PC-RETAIL. Báo cáo tài chính pháp nhân tổng hợp theo company code; báo cáo quản trị có thể phân tích theo profit center và vùng. Nếu profit center bị gán sai, tổng sổ cái pháp nhân vẫn có thể khớp nhưng báo cáo quản trị bị lệch.

### 5.4. Quy tắc tổng hợp và loại trừ

Khi tổng hợp nhiều pháp nhân, cần xác định:

- Đồng tiền giao dịch, đồng tiền chức năng và đồng tiền báo cáo.
- Tỷ giá, thời điểm quy đổi và quy tắc làm tròn.
- Quan hệ sở hữu và phạm vi hợp nhất.
- Giao dịch nội bộ, công nợ nội bộ và quy tắc loại trừ.
- Kỳ tài chính, lịch đóng sổ và điều chỉnh hợp nhất.
- Mapping tài khoản và chiều báo cáo giữa các pháp nhân.

Không cộng trực tiếp số liệu từ các company code khác tiền tệ hoặc khác quy tắc ghi nhận mà không có bước quy đổi/mapping được phê duyệt. Báo cáo hợp nhất cần có nguồn dữ liệu, quy tắc và dấu vết điều chỉnh để truy vết.

## 6. Quản trị master data tổ chức và lịch sử hiệu lực

### 6.1. Mã tổ chức cần có chủ sở hữu

Mỗi loại đối tượng tổ chức cần xác định:

| Thuộc tính quản trị | Nội dung |
|---|---|
| Mã và tên | Mã duy nhất, tên hiển thị, quy tắc đặt mã và ngôn ngữ. |
| Định nghĩa | Ý nghĩa nghiệp vụ, mục đích và các quy trình sử dụng. |
| Quan hệ | Đơn vị cha/con, pháp nhân liên quan, plant, kho, cost center hoặc profit center. |
| Hiệu lực | Ngày bắt đầu/kết thúc, trạng thái hoạt động và lịch sử thay đổi. |
| Chủ sở hữu | Người/bộ phận đề xuất, quản lý dữ liệu và người phê duyệt. |
| Ánh xạ | Mã hệ thống cũ, mã báo cáo, mã tích hợp hoặc mã pháp lý liên quan. |
| Quyền thay đổi | Ai được tạo, sửa, khóa, hợp nhất hoặc ngừng sử dụng. |

Không nên tái sử dụng mã của đơn vị đã đóng cho một đơn vị mới nếu lịch sử giao dịch và báo cáo có thể bị hiểu sai. Dùng trạng thái không còn hiệu lực hoặc ngày kết thúc thay vì xóa dữ liệu tổ chức đã có giao dịch, theo chính sách lưu trữ của doanh nghiệp.

### 6.2. Quản lý thay đổi tổ chức

Khi mở/đóng pháp nhân, đổi tên phòng ban, tách nhà máy hoặc chuyển kho, cần đánh giá tác động:

- Giao dịch đang mở và trách nhiệm xử lý.
- Quyền người dùng và kế thừa quyền.
- Master data, mapping, tích hợp và batch.
- Cost center/profit center, phân bổ chi phí và báo cáo.
- Kỳ tài chính, dữ liệu lịch sử và báo cáo so sánh.
- Hợp đồng, hóa đơn, thuế, lưu trữ và kiểm toán.
- Đào tạo, thông báo và cutover.

Mỗi thay đổi phải có ngày hiệu lực và phương án xử lý giao dịch chuyển tiếp. Không chỉ đổi tên hoặc đổi quan hệ trong sơ đồ tổ chức mà bỏ qua giao dịch đã ghi nhận theo cấu trúc cũ.

### 6.3. Tách thay đổi cơ cấu khỏi thay đổi quyền

Đổi tên phòng ban có thể không làm thay đổi quyền. Nhưng chuyển một bộ phận sang pháp nhân khác có thể làm thay đổi quyền truy cập, trách nhiệm kế toán và phạm vi báo cáo. Quy trình quản trị cần xác định thay đổi nào kích hoạt rà soát role, thay đổi nào chỉ cập nhật danh mục và thay đổi nào cần kiểm thử lại toàn bộ luồng.

## 7. Kiểm soát phân tách nhiệm vụ và truy cập chéo đơn vị

### 7.1. SoD theo nhiệm vụ và phạm vi tổ chức

Phân tách nhiệm vụ (*Segregation of Duties*, SoD) ngăn một người kiểm soát toàn bộ chuỗi hành động có thể tạo ra gian lận hoặc sai sót. Kiểm tra phải xét cả **quyền chức năng** lẫn **phạm vi tổ chức**.

Ví dụ, một người có thể:

- Tạo nhà cung cấp ở company code 1000.
- Sửa tài khoản ngân hàng nhà cung cấp.
- Ghi nhận hóa đơn phải trả.
- Đề nghị và phê duyệt thanh toán.

Nếu các quyền này kết hợp không phù hợp, rủi ro vẫn tồn tại dù chúng được gán ở các màn hình hoặc đơn vị khác nhau. Mặt khác, quyền tạo nhà cung cấp ở company code 1000 và quyền duyệt thanh toán ở company code 2000 có thể tạo xung đột nếu người dùng có quyền truy cập cả hai phạm vi và dữ liệu được dùng chung.

Ma trận SoD cần định nghĩa cặp quyền xung đột, phạm vi tổ chức, mức độ rủi ro, kiểm soát bù trừ, người phê duyệt và chu kỳ rà soát.

### 7.2. Quyền xem xuyên pháp nhân

Các vai trò tập đoàn như CFO, kiểm toán nội bộ hoặc quản trị rủi ro có thể cần xem dữ liệu nhiều pháp nhân. Cần xác định:

- Dữ liệu nào được xem: báo cáo tổng hợp, giao dịch chi tiết, thông tin nhân sự hay dữ liệu nhạy cảm.
- Hành động được phép: chỉ đọc, xuất báo cáo, drill-down hay sửa dữ liệu.
- Phạm vi pháp nhân/vùng và mục đích truy cập.
- Điều kiện che dữ liệu, ẩn trường nhạy cảm hoặc giới hạn tải xuống.
- Nhật ký truy cập và thời hạn lưu log.

Không cấp quyền truy cập toàn bộ dữ liệu chi tiết chỉ vì người dùng thuộc ban điều hành. Nên thiết kế báo cáo tổng hợp phù hợp với nhu cầu và chỉ mở drill-down khi có căn cứ.

### 7.3. Quyền khẩn cấp và tài khoản đặc quyền

Tài khoản quản trị hoặc quyền khẩn cấp có thể vượt qua giới hạn tổ chức thông thường. Cần kiểm soát bằng cấp quyền có thời hạn, phê duyệt trước hoặc hậu kiểm theo chính sách, ghi log đầy đủ và rà soát các hành động đã thực hiện. Tài khoản dịch vụ và tài khoản tích hợp cũng cần owner, phạm vi quyền và secret management.

## 8. Mô hình ví dụ: từ tổ chức đến quyền và báo cáo

### 8.1. Bối cảnh giả định

Một tập đoàn phân phối có hai pháp nhân:

- **Công ty A (company code 1000):** vận hành nhà máy P01 và hai kho S01, S02; có đơn vị kinh doanh Retail và Wholesale.
- **Công ty B (company code 2000):** vận hành nhà máy P02 và kho S03; chủ yếu phục vụ kênh Wholesale.
- Cả hai pháp nhân dùng chung một số mã khách hàng và danh mục sản phẩm theo quy tắc master data tập đoàn.
- Báo cáo tài chính được lập riêng theo pháp nhân và tổng hợp lên cấp tập đoàn; báo cáo quản trị phân tích theo business unit, plant và profit center.

Đây là mô hình minh họa. Cách ánh xạ company code, plant, sales organization, purchasing organization, cost center và profit center phải được xác nhận theo ERP cụ thể và yêu cầu kế toán.

### 8.2. Sơ đồ quan hệ tổ chức đơn giản

~~~~mermaid
flowchart TD
    G[Tập đoàn] --> A[Công ty A / Company Code 1000]
    G --> B[Công ty B / Company Code 2000]
    A --> P1[Plant P01]
    P1 --> S1[Storage S01]
    P1 --> S2[Storage S02]
    B --> P2[Plant P02]
    P2 --> S3[Storage S03]
    A --> R[Business Unit Retail]
    A --> W1[Business Unit Wholesale]
    B --> W2[Business Unit Wholesale]
~~~~

Sơ đồ chỉ biểu diễn một phần quan hệ. Trong ERP thực tế, sales organization, purchasing organization, cost center, profit center và segment có thể liên kết theo mô hình riêng; không nên suy ra tất cả đều là con trực tiếp của company code.

### 8.3. Ánh xạ người dùng và phạm vi

| Người dùng/vai trò | Phạm vi quyền giao dịch | Phạm vi báo cáo |
|---|---|---|
| Nhân viên kho A | Plant P01, storage S01 và S02 theo nhiệm vụ. | Tồn kho và giao dịch của các kho được giao. |
| Nhân viên bán hàng A-Retail | Sales organization/kênh và company code được gán. | Đơn bán và doanh số Retail trong phạm vi. |
| Kế toán công ty A | Company code 1000. | Sổ cái, công nợ và báo cáo tài chính công ty A. |
| Kế toán công ty B | Company code 2000. | Sổ cái, công nợ và báo cáo tài chính công ty B. |
| Controller tập đoàn | Quyền đọc được phê duyệt trên company code 1000 và 2000. | Báo cáo tổng hợp và drill-down trong giới hạn quyền đọc. |
| Quản lý vùng | Các business unit/plant được giao, theo role riêng. | KPI quản trị theo vùng, sản phẩm hoặc profit center. |

Controller tập đoàn không cần quyền tạo hoặc sửa bút toán tại cả hai công ty chỉ để lập báo cáo hợp nhất. Ngược lại, nhân viên kho A không nên thấy chi tiết tồn kho hoặc giá vốn của công ty B nếu không có nhiệm vụ và thẩm quyền.

### 8.4. Ví dụ một giao dịch và hai loại báo cáo

Giả sử đơn bán thuộc company code 1000, được xuất từ plant P01/storage S01 và gắn profit center PC-RETAIL:

- Báo cáo tài chính công ty A ghi nhận giao dịch theo quy tắc kế toán và kỳ tài chính của company code 1000.
- Báo cáo quản trị phân tích giao dịch theo PC-RETAIL, đơn vị kinh doanh Retail hoặc vùng bán hàng.
- Báo cáo tồn kho theo dõi lượng hàng giảm tại plant P01/storage S01.
- Báo cáo hợp nhất tập đoàn tổng hợp kết quả của A và B theo quy tắc quy đổi và loại trừ nội bộ đã phê duyệt.

Nếu giao dịch bị gán nhầm company code, có thể sai phạm vi pháp nhân và sổ sách. Nếu company code đúng nhưng profit center sai, báo cáo pháp nhân có thể vẫn đúng tổng số nhưng phân tích quản trị sai. Nếu quyền người dùng chỉ được giới hạn theo plant mà báo cáo drill-down không kiểm tra company code, có thể lộ dữ liệu ngoài phạm vi. Vì vậy phải kiểm tra đồng thời cả hạch toán, quyền và báo cáo.

## 9. Kiểm thử liên kết tổ chức – quyền – báo cáo

Không chỉ kiểm thử từng vai trò hoặc từng báo cáo độc lập. Cần kiểm thử **cùng một người dùng, cùng giao dịch và cùng phạm vi tổ chức** qua các lớp chức năng.

### 9.1. Ma trận kiểm thử cơ bản

| Nhóm kiểm thử | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Phạm vi giao dịch | Người dùng tạo giao dịch ở company code/plant được gán. | Thành công đúng quyền và đúng đơn vị. |
| Từ chối truy cập | Người dùng thử tạo/xem giao dịch ngoài phạm vi. | Bị từ chối; sự kiện được ghi log theo chính sách. |
| Kế thừa tổ chức | Quản lý được gán cấp cha xem dữ liệu đơn vị con theo rule. | Chỉ các phạm vi được duyệt mới hiển thị. |
| Báo cáo tổng hợp | Controller xem báo cáo nhiều company code. | Tổng hợp đúng, có thể drill-down trong giới hạn quyền đọc. |
| Tách quyền | Người dùng có quyền tạo nhưng không có quyền duyệt giao dịch của chính mình. | Hệ thống ngăn tự phê duyệt. |
| Thay đổi tổ chức | Người dùng chuyển từ đơn vị A sang B. | Quyền cũ được thu hồi/điều chỉnh, quyền mới được cấp đúng thời điểm. |
| Hiệu lực thời gian | Đơn vị hoặc cost center hết hiệu lực. | Không tạo giao dịch mới ngoài hiệu lực; lịch sử vẫn truy vấn theo chính sách. |
| Báo cáo lịch sử | Xem số liệu trước và sau khi tái cơ cấu. | Kỳ lịch sử không bị đổi nghĩa hoặc gán lại sai ngoài quy tắc đã duyệt. |
| Tích hợp | Giao dịch từ hệ thống ngoài mang mã tổ chức hợp lệ/không hợp lệ. | Mapping đúng; mã không hợp lệ bị từ chối hoặc đưa vào xử lý ngoại lệ. |
| SoD xuyên phạm vi | Người dùng có quyền xung đột ở hai company code. | Xung đột được phát hiện và xử lý theo chính sách. |

### 9.2. Kiểm thử dương và âm

- **Positive test:** người dùng được cấp đúng vai trò và phạm vi có thể thực hiện tác vụ hợp lệ.
- **Negative test:** người dùng không có quyền hoặc ngoài phạm vi không thể truy cập, sửa, duyệt hay xuất dữ liệu.
- **Boundary test:** kiểm tra ranh giới giữa đơn vị cha/con, kho, pháp nhân, ngày hiệu lực và ngưỡng quyền.
- **Regression test:** thay đổi cấu trúc hoặc role không làm hỏng quyền và báo cáo đã hoạt động ở đơn vị khác.

Đặc biệt, cần kiểm tra trường hợp **người dùng có quyền xem báo cáo hợp nhất nhưng không có quyền xem chi tiết nhân sự hoặc giao dịch nhạy cảm**. Quyền tổng hợp không tự động cho phép mọi drill-down.

### 9.3. Bằng chứng nghiệm thu

Bằng chứng nên gồm mô hình tổ chức được duyệt, mapping đối tượng, ma trận vai trò/phạm vi, kết quả SoD, danh sách user mẫu, test case dương/âm, ảnh hoặc log kết quả, báo cáo đối chiếu và chữ ký của chủ quy trình, chủ dữ liệu, IT/security và tài chính theo trách nhiệm.

## 10. Quy trình quản trị thay đổi cấu trúc, quyền và báo cáo

Một thay đổi tổ chức có thể kéo theo nhiều thay đổi hệ thống. Ví dụ tách một pháp nhân thành hai có thể ảnh hưởng company code, tài khoản, hợp đồng, thuế, quyền, tích hợp, dữ liệu và báo cáo. Vì vậy cần một quy trình quản trị thống nhất:

1. **Đề xuất thay đổi:** ghi lý do, đơn vị, ngày hiệu lực, phạm vi và người chịu trách nhiệm.
2. **Phân tích tác động:** pháp lý/kế toán, quy trình, master data, role, SoD, báo cáo, tích hợp, migration, lịch và chi phí.
3. **Thiết kế và phê duyệt:** xác nhận đối tượng tổ chức, quan hệ, mapping, quyền và quy tắc báo cáo; trình cấp có thẩm quyền.
4. **Cập nhật dữ liệu và cấu hình:** tạo/sửa/khóa đối tượng, gán vai trò, cập nhật mapping và báo cáo theo kế hoạch.
5. **Kiểm thử:** thử giao dịch, quyền dương/âm, báo cáo, tích hợp và lịch sử hiệu lực.
6. **Chuyển đổi:** thực hiện theo cutover hoặc thời điểm hiệu lực; xử lý giao dịch đang mở và quyền người dùng.
7. **Đối soát và giám sát:** xác nhận giao dịch, sổ sách, báo cáo và quyền sau thay đổi.
8. **Đóng thay đổi:** lưu phê duyệt, bằng chứng, tài liệu cập nhật và người sở hữu vận hành.

Nếu thay đổi làm ảnh hưởng baseline triển khai hoặc hợp đồng đối tác, cần xử lý qua change request. Không tự ý tạo mã tổ chức hoặc mở rộng quyền trong PROD chỉ dựa trên email không đúng thẩm quyền.

### 10.1. Quy trình cấp và thu hồi quyền gắn với vòng đời nhân sự

Khi người dùng gia nhập, chuyển vị trí, kiêm nhiệm hoặc nghỉ việc, luồng cấp quyền nên dựa trên:

- Đơn vị/pháp nhân và vị trí công việc có hiệu lực.
- Vai trò chuẩn tương ứng nhiệm vụ.
- Phạm vi tổ chức được quản lý xác nhận.
- Kiểm tra SoD và quyền nhạy cảm.
- Phê duyệt của quản lý, chủ dữ liệu hoặc chủ quy trình theo chính sách.
- Thời hạn quyền tạm thời, rà soát định kỳ và thu hồi đúng lúc.

Không cấp quyền theo chức danh chung mà bỏ qua nhiệm vụ thực tế. Hai người cùng chức danh ở hai pháp nhân có thể cần phạm vi khác nhau; một người kiêm nhiệm cần quyền bổ sung có thời hạn và phê duyệt.

## 11. Vai trò quản trị và trách nhiệm dữ liệu

| Vai trò | Trách nhiệm |
|---|---|
| **Enterprise architect/solution architect** | Thiết kế mô hình tổ chức tổng thể, kiểm tra quan hệ và giới hạn ERP. |
| **Global process owner** | Xác nhận cấu trúc hỗ trợ quy trình đầu cuối và mô hình vận hành chung. |
| **Local entity owner** | Xác nhận pháp nhân, địa điểm, đơn vị và nhu cầu địa phương. |
| **Finance/controller** | Xác nhận company code, cost/profit center, chart of accounts, kỳ tài chính và phạm vi báo cáo. |
| **HR/organization owner** | Cung cấp cơ cấu nhân sự, vị trí, quan hệ quản lý và thay đổi hiệu lực. |
| **Data owner/MDM** | Quản lý mã tổ chức, định nghĩa, mapping, chất lượng và lịch sử. |
| **Security/IAM owner** | Quản lý role, phạm vi, SoD, cấp/thu hồi quyền và rà soát truy cập. |
| **Reporting/BI owner** | Định nghĩa chiều báo cáo, quy tắc tổng hợp, drill-down và đối soát số liệu. |
| **PMO/change manager** | Điều phối quyết định, lịch, phụ thuộc, CR, đào tạo và truyền thông. |
| **Đối tác ERP** | Tư vấn khả năng nền tảng, cấu hình, mapping, kiểm thử và bàn giao theo phạm vi đã duyệt. |

Một đối tượng tổ chức có thể được nhiều nhóm sử dụng nhưng cần **một chủ sở hữu dữ liệu rõ ràng**. Ví dụ Finance sở hữu company code và cost center; HR sở hữu department/position; Operations sở hữu plant/storage location; IAM sở hữu role và security mapping. Mô hình RACI phải chỉ rõ ai đề xuất, ai kiểm tra và ai phê duyệt.

## 12. KPI và các sai lầm thường gặp

### 12.1. Chỉ số theo dõi chất lượng mô hình

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ đối tượng tổ chức có owner và định nghĩa | Số đối tượng đang hoạt động có owner/định nghĩa / tổng đối tượng đang hoạt động. | Đo khả năng quản trị master data tổ chức. |
| Tỷ lệ user được rà soát quyền đúng kỳ | Số user được xác nhận lại quyền / tổng user thuộc phạm vi rà soát. | Giảm quyền tồn tại sau khi đổi vị trí. |
| Số xung đột SoD chưa xử lý | Đếm xung đột mức nghiêm trọng chưa có biện pháp được duyệt. | Theo dõi rủi ro truy cập. |
| Tỷ lệ giao dịch gán đúng đơn vị | Giao dịch có company code/plant/cost center đúng / tổng giao dịch được kiểm tra. | Đo chất lượng dữ liệu tổ chức trong giao dịch. |
| Số lỗi phạm vi báo cáo | Báo cáo hiển thị thiếu/thừa dữ liệu hoặc sai tổng hợp theo đơn vị. | Phát hiện lỗi authorization và mapping. |
| Thời gian cập nhật thay đổi tổ chức | Từ khi được duyệt đến khi cấu hình, quyền và báo cáo được cập nhật. | Đánh giá khả năng đáp ứng thay đổi. |
| Tỷ lệ đối tượng hết hiệu lực còn được dùng | Số giao dịch mới dùng mã đã hết hiệu lực / tổng giao dịch kiểm tra. | Phát hiện lỗi kiểm soát hiệu lực. |

Mỗi KPI cần có nguồn dữ liệu, định nghĩa, cửa sổ đo, ngưỡng cảnh báo và người sở hữu. Không nên chỉ dùng số lượng mã tổ chức để đánh giá chất lượng; nhiều mã không đồng nghĩa với mô hình chính xác.

### 12.2. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng sơ đồ nhân sự làm mô hình ERP duy nhất. | Thiếu pháp nhân, plant, sales/purchasing organization và chiều kế toán. | Thiết kế theo giao dịch, pháp lý, vận hành và báo cáo. |
| Gộp pháp nhân chỉ để giảm mã. | Sai ghi nhận pháp lý, thuế, sổ sách và trách nhiệm. | Tài chính/pháp chế xác nhận mô hình pháp nhân trước cấu hình. |
| Gán role toàn tập đoàn cho tiện. | Lộ dữ liệu và mở rộng quyền vượt trách nhiệm. | Kết hợp role với phạm vi tổ chức và kiểm tra âm. |
| Cho rằng quyền báo cáo cũng là quyền giao dịch. | Người dùng có thể sửa dữ liệu ngoài phạm vi chỉ vì cần xem tổng hợp. | Tách quyền đọc, drill-down và thao tác giao dịch. |
| Không quản lý ngày hiệu lực. | Quyền và báo cáo lịch sử sai khi tái cơ cấu. | Quản lý version/effective date và kiểm thử chuyển tiếp. |
| Chỉ kiểm thử quyền ở một pháp nhân. | Bỏ sót truy cập chéo đơn vị và xung đột SoD. | Test nhiều phạm vi, cả positive/negative và boundary. |
| Tự do tạo mã tổ chức. | Trùng lặp, mapping sai và báo cáo không nhất quán. | Có owner, quy tắc đặt mã, phê duyệt và quy trình MDM. |
| Thay đổi tổ chức nhưng không rà soát báo cáo. | KPI và phân bổ chi phí bị lệch. | Phân tích tác động đến cost/profit center và mapping. |

## 13. Bài tập áp dụng và tự đối chiếu

### 13.1. Tình huống

Một tập đoàn có hai pháp nhân A và B, mỗi pháp nhân có một nhà máy và nhiều kho. Tập đoàn muốn:

- Nhân viên kho chỉ xem và xử lý tồn kho của kho được giao.
- Kế toán từng pháp nhân ghi sổ và xem báo cáo tài chính của pháp nhân mình.
- Controller tập đoàn xem báo cáo hợp nhất cả A và B nhưng không sửa giao dịch.
- Giám đốc vùng xem doanh thu và biên lợi nhuận theo vùng, kể cả khi vùng bao gồm nhiều pháp nhân.
- Khi nhân viên chuyển từ kho A sang kho B, quyền cũ phải được thu hồi theo ngày hiệu lực.

Hiện tại, mã kho và mã phòng ban đang được đặt tự do; một số người dùng có quyền xem toàn bộ company code vì cần chạy báo cáo tổng hợp.

Hãy trả lời:

1. Những đối tượng tổ chức nào cần được xác định và ai nên sở hữu từng loại?
2. Thiết kế vai trò và phạm vi ra sao để đáp ứng năm yêu cầu trên?
3. Làm thế nào để Controller xem báo cáo hợp nhất mà không có quyền sửa giao dịch?
4. Cần kiểm thử gì khi nhân viên chuyển từ kho A sang kho B?
5. Mã kho/phòng ban tự do và quyền toàn company code có thể gây ra rủi ro nào? Cần khắc phục theo thứ tự nào?
6. Làm sao chứng minh báo cáo vùng tổng hợp đúng khi vùng trải qua hai pháp nhân?

### 13.2. Gợi ý tự đối chiếu

1. Xác định legal entity/company code, plant, storage location, department, sales organization hoặc chiều vùng/profit center phù hợp. Finance sở hữu đối tượng kế toán; Operations sở hữu nhà máy/kho; HR sở hữu phòng ban/vị trí; MDM quản trị mã và mapping; BI/Finance xác nhận chiều báo cáo.
2. Dùng role theo nhiệm vụ kết hợp phạm vi tổ chức: Warehouse Clerk theo plant/storage location; Local Accountant theo company code; Group Controller có quyền đọc báo cáo trên hai company code; Regional Manager có quyền đọc báo cáo theo vùng/profit center được giao. Quyền giao dịch vẫn tách riêng.
3. Tạo quyền báo cáo/đọc tổng hợp phù hợp và giới hạn drill-down theo chính sách; không gán quyền tạo/sửa/ghi sổ. Kiểm tra export và dữ liệu nhạy cảm nếu áp dụng.
4. Kiểm thử ngày hiệu lực, thu hồi quyền kho A, cấp quyền kho B, giao dịch đang mở, báo cáo lịch sử và negative test truy cập kho A sau chuyển đổi.
5. Mã tự do gây trùng, sai mapping và thiếu owner; quyền toàn company code có thể làm lộ dữ liệu hoặc vượt phạm vi. Trước hết chuẩn hóa danh mục và xác nhận owner, sau đó rà soát role, SoD, báo cáo và kiểm thử.
6. Định nghĩa vùng/profit center, mapping từng pháp nhân và giao dịch, quy tắc tiền tệ/kỳ báo cáo; đối chiếu tổng báo cáo vùng với dữ liệu nguồn của từng company code và kiểm tra giao dịch thuộc/ngoài vùng.

## 14. Checklist trước khi chốt mô hình tổ chức, phân quyền và báo cáo

- [ ] Đã phân biệt pháp nhân, đơn vị kế toán, đơn vị kinh doanh, địa điểm, phòng ban và chiều quản trị.
- [ ] Mỗi đối tượng có định nghĩa, owner, quan hệ, mã và thời gian hiệu lực.
- [ ] Mô hình tổ chức đáp ứng quy trình đầu cuối, ghi nhận kế toán và yêu cầu vận hành.
- [ ] Đã xác định role theo nhiệm vụ và phạm vi tổ chức tương ứng.
- [ ] Quyền xem, tạo, sửa, duyệt, ghi sổ, xuất báo cáo và quản trị được tách rõ.
- [ ] Kế thừa quyền cha/con và ngoại lệ có điều kiện, người duyệt và thời hạn.
- [ ] Ma trận SoD được kiểm tra cả trong và xuyên pháp nhân.
- [ ] Phạm vi báo cáo vận hành, quản trị, tài chính pháp nhân và hợp nhất được định nghĩa.
- [ ] Quy tắc tiền tệ, kỳ, mapping tài khoản và loại trừ nội bộ đã được xác nhận.
- [ ] Thay đổi tổ chức có quy trình cập nhật master data, role, báo cáo và tích hợp.
- [ ] Có kiểm thử positive, negative, boundary, effective date và regression.
- [ ] Bằng chứng được xác nhận bởi chủ quy trình, tài chính, dữ liệu, IAM/security và reporting owner.

**Điểm cần ghi nhớ:** Cấu trúc tổ chức, phân quyền và phạm vi báo cáo là ba phần liên kết nhưng có mục đích khác nhau. Mô hình tổ chức xác định đơn vị và quan hệ nghiệp vụ; vai trò xác định người dùng được làm gì; phạm vi tổ chức giới hạn nơi họ được thao tác hoặc xem dữ liệu; mô hình báo cáo quy định cách tổng hợp và phân tích. Thiết kế đúng, có chủ sở hữu và được kiểm thử xuyên suốt giúp ERP bảo vệ dữ liệu, ghi nhận đúng pháp nhân, hỗ trợ quản trị và mở rộng khi doanh nghiệp thay đổi.
