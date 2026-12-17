# Data owner, data steward và trách nhiệm xác nhận từng miền

## 1. Vì sao quản trị dữ liệu cần có người chịu trách nhiệm rõ ràng?

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (*fit–gap*) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP kết nối nhiều miền dữ liệu: khách hàng, nhà cung cấp, vật tư, sản phẩm, tài khoản kế toán, tổ chức, kho, nhân viên, giá, điều khoản thanh toán và giao dịch. Một dữ liệu có thể được tạo ở phòng ban này, sử dụng ở nhiều quy trình và ảnh hưởng đến báo cáo của nhiều đơn vị.

Nếu không xác định ai chịu trách nhiệm về định nghĩa, chất lượng và việc phê duyệt dữ liệu, các vấn đề thường gặp gồm:

- Mỗi phòng ban dùng một cách hiểu khác nhau cho cùng một trường dữ liệu.
- Mã khách hàng, nhà cung cấp hoặc vật tư bị trùng, thiếu hoặc không nhất quán.
- Người dùng tự tạo/sửa dữ liệu quan trọng mà không có kiểm tra độc lập.
- Dữ liệu migration được tải thành công về kỹ thuật nhưng sai về nghiệp vụ.
- Tích hợp ghi đè dữ liệu chuẩn hoặc đồng bộ sai thứ tự.
- Không biết ai có quyền chấp nhận ngoại lệ hoặc xác nhận dữ liệu đủ điều kiện go-live.
- Sự cố dữ liệu bị chuyển qua lại giữa nghiệp vụ, CNTT và đối tác mà không có người chịu trách nhiệm cuối cùng.

**Quản trị dữ liệu (data governance)** là hệ thống trách nhiệm, quyền quyết định, chính sách, quy tắc và cơ chế kiểm soát để bảo đảm dữ liệu được định nghĩa, tạo lập, sử dụng, chia sẻ, bảo vệ và lưu trữ phù hợp. Trong dự án ERP, quản trị dữ liệu phải trả lời được ai sở hữu từng miền, ai vận hành tiêu chuẩn hằng ngày, ai thực hiện kiểm soát kỹ thuật và ai có quyền xác nhận dữ liệu trước các cổng nghiệm thu.

Hai vai trò thường bị nhầm lẫn là:

- **Data owner (chủ sở hữu dữ liệu):** chịu trách nhiệm cuối cùng ở phía nghiệp vụ đối với một miền dữ liệu; quyết định định nghĩa, tiêu chuẩn, mức chất lượng chấp nhận được, quyền sử dụng và cách xử lý rủi ro trong phạm vi được giao.
- **Data steward (người quản trị/điều phối dữ liệu):** thực hiện công việc quản trị hằng ngày theo chính sách của data owner; duy trì định nghĩa, quy tắc, metadata, theo dõi chất lượng, điều phối sửa lỗi và chuẩn bị bằng chứng.

Data owner và data steward cần phối hợp với chủ quy trình, người tạo dữ liệu, chuyên gia nghiệp vụ, IT/data custodian, security/privacy và đội migration. Không thể giao toàn bộ trách nhiệm chất lượng cho CNTT hoặc đối tác triển khai vì ý nghĩa và tính đúng đắn nghiệp vụ thuộc doanh nghiệp.

**Nguyên tắc:** Mỗi miền dữ liệu phải có một đầu mối chịu trách nhiệm cuối cùng, người quản trị vận hành được chỉ định, quy tắc xác nhận có thể kiểm chứng và bằng chứng truy vết được.

## 2. Phân biệt data owner, data steward và các vai trò liên quan

Tên vai trò có thể khác nhau giữa các doanh nghiệp. Điều quan trọng là xác định quyền quyết định và đầu ra, không chỉ gán chức danh.

| Vai trò | Trách nhiệm chính | Không nên mặc định chịu trách nhiệm |
|---|---|---|
| **Data owner** | Chịu trách nhiệm nghiệp vụ cuối cùng về định nghĩa, chính sách, chất lượng, mức rủi ro, quyền sử dụng và phê duyệt ngoại lệ của miền dữ liệu. | Không nhất thiết trực tiếp nhập/sửa từng bản ghi hoặc quản trị máy chủ. |
| **Data steward** | Duy trì từ điển dữ liệu, quy tắc, metadata, kiểm tra chất lượng, xử lý/điều phối issue và chuẩn bị báo cáo xác nhận. | Không tự thay đổi chính sách hoặc chấp nhận rủi ro vượt thẩm quyền. |
| **Data creator/producer** | Tạo hoặc cập nhật dữ liệu theo quy trình, cung cấp thông tin nguồn và chịu trách nhiệm về tính trung thực của đầu vào. | Không mặc nhiên được tự phê duyệt dữ liệu do mình tạo. |
| **Data validator/approver** | Kiểm tra dữ liệu theo tiêu chí và phê duyệt các trường hợp thuộc thẩm quyền. | Không thay thế data owner trong việc đặt chính sách toàn miền nếu không được ủy quyền. |
| **Process owner** | Chịu trách nhiệm quy trình đầu cuối sử dụng dữ liệu và các điểm kiểm soát nghiệp vụ. | Không nhất thiết là owner của mọi miền dữ liệu đi qua quy trình. |
| **Data custodian/IT custodian** | Vận hành nền tảng, lưu trữ, backup, truy cập kỹ thuật, tích hợp, log, bảo mật và khả năng phục hồi dữ liệu. | Không quyết định ý nghĩa nghiệp vụ hoặc chấp nhận sai lệch nghiệp vụ. |
| **MDM/data platform team** | Quản lý công cụ master data, workflow tạo/sửa, matching, survivorship, đồng bộ và phân phối dữ liệu. | Không tự quyết định bản ghi nào là đúng nếu thiếu quy tắc và xác nhận của nghiệp vụ. |
| **Security/privacy officer** | Tư vấn và kiểm soát phân loại, mục đích sử dụng, quyền truy cập, bảo vệ và xử lý dữ liệu cá nhân/nhạy cảm. | Không thay thế owner nghiệp vụ đối với mọi quyết định dữ liệu. |
| **Data governance council** | Điều phối chính sách xuyên miền, giải quyết xung đột, ưu tiên và quyết định vấn đề vượt thẩm quyền một owner. | Không nên trở thành nơi duyệt mọi thay đổi dữ liệu thông thường. |
| **Đối tác triển khai ERP** | Phân tích cấu trúc, mapping, công cụ migration, quy tắc chuyển đổi, kiểm tra kỹ thuật và bàn giao. | Không sở hữu dữ liệu doanh nghiệp hoặc tự ký xác nhận tính đúng đắn nghiệp vụ. |

### 2.1. Data owner chịu trách nhiệm điều gì?

Data owner thường có trách nhiệm:

- Xác định phạm vi miền dữ liệu và mục đích sử dụng.
- Phê duyệt định nghĩa, thuật ngữ, thuộc tính bắt buộc và quy tắc nghiệp vụ.
- Chỉ định data steward và người xác nhận chuyên môn cho từng nhóm thuộc tính.
- Thiết lập mục tiêu chất lượng, ngưỡng chấp nhận và phân loại dữ liệu trọng yếu.
- Quyết định nguồn dữ liệu chuẩn (*system/source of record*) và nguyên tắc xử lý xung đột.
- Phê duyệt quyền sử dụng/chia sẻ dữ liệu theo chính sách và tham vấn bộ phận có thẩm quyền.
- Quyết định cách xử lý ngoại lệ hoặc chấp nhận rủi ro trong phạm vi được ủy quyền.
- Xác nhận dữ liệu miền đủ điều kiện cho migration, go-live hoặc vận hành theo cổng kiểm soát.
- Bảo đảm có ngân sách, nhân lực và kế hoạch cải thiện chất lượng.

Data owner không nhất thiết là người có chức danh cao nhất trong phòng ban. Người được giao cần có hiểu biết nghiệp vụ, thẩm quyền phân bổ trách nhiệm và khả năng đưa ra quyết định có ảnh hưởng đến các đơn vị sử dụng dữ liệu.

### 2.2. Data steward thực hiện điều gì?

Data steward thường:

- Duy trì data dictionary, business glossary, danh mục mã và metadata.
- Chuyển chính sách của owner thành quy tắc kiểm tra có thể thực hiện.
- Theo dõi completeness, validity, uniqueness, consistency và các chỉ số khác.
- Kiểm tra yêu cầu tạo/sửa, phát hiện trùng lặp và điều phối xác minh.
- Phối hợp người tạo dữ liệu sửa lỗi tại nguồn.
- Theo dõi issue, nguyên nhân gốc, hạn xử lý và bằng chứng đóng.
- Chuẩn bị báo cáo chất lượng và hồ sơ xác nhận cho owner.
- Hướng dẫn người dùng và phổ biến tiêu chuẩn dữ liệu.

Steward có thể được ủy quyền phê duyệt một số thay đổi thường lệ theo rule. Tuy nhiên, việc ủy quyền phải có giới hạn rõ; thay đổi định nghĩa, nguồn chuẩn, ngưỡng chất lượng hoặc ngoại lệ rủi ro trọng yếu cần trình owner hoặc cấp quản trị phù hợp.

### 2.3. Phân biệt owner dữ liệu với owner quy trình và hệ thống

Một quy trình có thể sử dụng nhiều miền dữ liệu. Ví dụ Procure-to-Pay dùng dữ liệu nhà cung cấp, vật tư, tài khoản kế toán, tổ chức mua hàng và ngân sách. Process owner P2P chịu trách nhiệm hiệu quả và kiểm soát của quy trình; các data owner chịu trách nhiệm định nghĩa và chất lượng miền dữ liệu của họ; system owner chịu trách nhiệm hệ thống hoạt động và được hỗ trợ. Ba vai trò phải phối hợp nhưng không thay thế nhau.

## 3. Xác định miền dữ liệu và ranh giới sở hữu

**Data domain (miền dữ liệu)** là nhóm dữ liệu có ý nghĩa nghiệp vụ chung, có thể xác định owner, steward, tiêu chuẩn và quy tắc quản trị. Chia miền hợp lý giúp tránh một owner phải quản lý mọi loại dữ liệu hoặc một thuộc tính quan trọng không có người chịu trách nhiệm.

### 3.1. Các miền dữ liệu ERP thường gặp

| Miền dữ liệu | Đối tượng điển hình | Owner nghiệp vụ thường phù hợp |
|---|---|---|
| **Customer/khách hàng** | Hồ sơ khách hàng, địa chỉ, phân nhóm, điều khoản thương mại, trạng thái tín dụng. | Sales/Commercial hoặc Customer Operations; Finance sở hữu quyết định tín dụng theo phạm vi chính sách. |
| **Supplier/nhà cung cấp** | Hồ sơ pháp lý, địa chỉ, điều khoản mua, thông tin thanh toán, trạng thái phê duyệt. | Procurement/Vendor Management; Treasury/Finance xác nhận thuộc tính thanh toán. |
| **Product/Material** | Mã hàng, mô tả, đơn vị tính, nhóm hàng, trạng thái, thuộc tính kỹ thuật. | Product Management, Engineering hoặc Supply Chain tùy mô hình. |
| **Finance/Accounting** | Chart of Accounts, tài khoản, thuế, cost center, profit center, kỳ và quy tắc hạch toán. | Finance/Chief Accountant/Controller. |
| **Organization** | Legal entity, company code, plant, storage location, sales/purchasing organization. | Finance, HR hoặc Operations theo từng loại đối tượng; cần chỉ định owner cụ thể. |
| **Employee/Workforce** | Hồ sơ nhân viên, vị trí, bộ phận, quản lý, trạng thái làm việc. | HR. |
| **Inventory/Warehouse** | Vị trí lưu kho, trạng thái tồn, đơn vị quản lý, thuộc tính lô/serial. | Warehouse/Operations; Finance xác nhận quy tắc định giá và hạch toán. |
| **Pricing/Commercial** | Bảng giá, chiết khấu, điều kiện bán/mua, điều khoản thương mại. | Sales/Commercial hoặc Procurement theo chiều nghiệp vụ. |
| **Reference data** | Quốc gia, tiền tệ, đơn vị đo, mã thuế, điều kiện giao hàng, mã trạng thái. | Owner theo lĩnh vực; Finance/Tax/Compliance xác nhận danh mục chuyên môn. |
| **Transactional data** | Đơn hàng, hóa đơn, phiếu kho, thanh toán, bút toán. | Process owner chịu trách nhiệm quy trình; owner miền liên quan chịu trách nhiệm quy tắc và đối chiếu thuộc tính dùng chung. |

Đây là gợi ý phân công, không phải sơ đồ bắt buộc. Doanh nghiệp phải dựa trên cơ cấu và thẩm quyền thực tế. Ví dụ, hồ sơ nhà cung cấp có thể thuộc Procurement, nhưng thông tin tài khoản ngân hàng cần xác minh độc lập bởi Finance/Treasury; không nên để một nhóm tự tạo và tự xác nhận mọi thuộc tính.

### 3.2. Phân biệt master, reference và transactional data

- **Master data:** mô tả các thực thể cốt lõi được nhiều giao dịch sử dụng, như khách hàng, nhà cung cấp, vật tư, tài khoản và đơn vị tổ chức.
- **Reference data:** các danh mục/giá trị chuẩn dùng để phân loại hoặc kiểm tra, như tiền tệ, quốc gia, đơn vị đo, mã thuế và trạng thái.
- **Transactional data:** dữ liệu phát sinh từ hoạt động, như đơn mua, đơn bán, phiếu nhập/xuất, hóa đơn và thanh toán.
- **Analytical/derived data:** dữ liệu được tổng hợp, tính toán hoặc mô hình hóa để báo cáo, phân tích và dự báo.

Ranh giới này quan trọng vì cách xác nhận khác nhau. Owner của master data định nghĩa cách tạo và duy trì hồ sơ; process owner chịu trách nhiệm tính đúng đắn của giao dịch trong quy trình; owner của báo cáo/analytics xác nhận định nghĩa chỉ tiêu, phép tính và nguồn dữ liệu dẫn xuất.

### 3.3. Khi một miền có nhiều bên liên quan

Một miền có thể có nhiều người xác nhận chuyên môn nhưng vẫn cần một owner chịu trách nhiệm cuối cùng. Ví dụ supplier master có:

- Procurement xác nhận quan hệ thương mại và phân loại nhà cung cấp.
- Finance/Treasury xác minh tài khoản thanh toán và điều khoản tài chính.
- Legal/Compliance xác minh hồ sơ pháp lý hoặc sàng lọc theo chính sách.
- Tax xác nhận thông tin thuế.
- IT/MDM kiểm tra định dạng, khóa trùng và phân phối dữ liệu.

Owner miền cần xác định trường nào do ai xác nhận, trường nào cần hai người kiểm tra độc lập và trường nào phải escalates. Không ghi chung “Procurement chịu trách nhiệm supplier” rồi để mặc các trường tài chính và tuân thủ.

## 4. Xây dựng mô hình sở hữu và trách nhiệm theo miền

### 4.1. Domain charter

Mỗi miền dữ liệu nên có một bản mô tả/charter ngắn, tối thiểu gồm:

| Thành phần | Nội dung |
|---|---|
| Domain name và phạm vi | Tên miền, đối tượng bao gồm và loại trừ. |
| Business purpose | Quy trình và quyết định nghiệp vụ sử dụng dữ liệu. |
| Data owner | Một cá nhân/vai trò chịu trách nhiệm cuối cùng và người thay thế. |
| Data steward | Người điều phối chất lượng và quản trị hằng ngày. |
| Data producers/consumers | Đơn vị tạo, cập nhật, sử dụng và nhận dữ liệu. |
| Source of record | Hệ thống/đơn vị có thẩm quyền tạo và duy trì từng nhóm thuộc tính. |
| Critical data elements | Trường trọng yếu, mức nhạy cảm và mức ảnh hưởng. |
| Business definitions/rules | Định nghĩa, giá trị hợp lệ, quan hệ và quy tắc kiểm tra. |
| Quality targets | Chỉ số, ngưỡng, cách đo và tần suất. |
| Approval authority | Ai duyệt tạo mới, sửa, hợp nhất, khóa và ngoại lệ. |
| Access and protection | Phân loại, mục đích, quyền, chia sẻ và lưu trữ. |
| Issue/escalation path | Đầu mối, SLA, mức nghiêm trọng và cấp xử lý. |
| Lifecycle | Tạo, thay đổi, hiệu lực, ngừng sử dụng, lưu trữ và xóa theo chính sách. |

### 4.2. Ma trận trách nhiệm theo hoạt động

| Hoạt động | Data owner | Data steward | Producer/đơn vị nghiệp vụ | IT/data custodian |
|---|---|---|---|---|
| Định nghĩa miền và thuật ngữ | A | R/C | C | I |
| Thiết lập quy tắc chất lượng | A | R | C | C |
| Tạo bản ghi theo quy trình | I | C | A/R | C |
| Kiểm tra định dạng và quy tắc tự động | A | R/C | C | R |
| Xác minh thuộc tính chuyên môn | A hoặc ủy quyền | R/điều phối | R theo trường | I |
| Phê duyệt thay đổi trọng yếu | A | C/R theo ủy quyền | C | I |
| Theo dõi chất lượng và issue | A | R | R sửa tại nguồn | C/R kỹ thuật |
| Phê duyệt ngoại lệ trong ngưỡng | A hoặc người được ủy quyền | R/C | C | C |
| Backup, truy cập kỹ thuật và phục hồi | I | C | I | A/R |
| Xác nhận miền trước migration/go-live | A | R chuẩn bị bằng chứng | R xác nhận dữ liệu nguồn | R kiểm tra kỹ thuật |

R = thực hiện, A = chịu trách nhiệm cuối cùng, C = tham vấn, I = được thông báo. Ma trận cần điều chỉnh theo cơ cấu thực tế. Một số hoạt động có thể có nhiều người R, nhưng mỗi quyết định quan trọng cần một A rõ ràng. IT có thể chịu trách nhiệm về tính toàn vẹn kỹ thuật của bản tải, trong khi data owner vẫn chịu trách nhiệm xác nhận nội dung nghiệp vụ.

### 4.3. Quy tắc chỉ định owner

Người được giao data owner nên:

- Có thẩm quyền nghiệp vụ đối với miền dữ liệu hoặc được lãnh đạo ủy quyền.
- Hiểu các quy trình sử dụng dữ liệu và tác động khi dữ liệu sai.
- Có khả năng giải quyết xung đột giữa các đơn vị.
- Có thể phê duyệt định nghĩa, ngưỡng và ưu tiên xử lý.
- Bố trí được steward và nguồn lực để thực hiện công việc.
- Chịu trách nhiệm về quyết định và bằng chứng, không chỉ ký xác nhận hình thức.

Không chọn IT manager làm data owner chỉ vì dữ liệu nằm trong hệ thống CNTT. IT thường là custodian; quyền quyết định ý nghĩa nghiệp vụ phải thuộc đơn vị nghiệp vụ thích hợp.

## 5. Trách nhiệm xác nhận theo từng miền dữ liệu

Mỗi miền cần phân tách **xác nhận ý nghĩa nghiệp vụ**, **xác nhận thuộc tính chuyên môn**, **xác nhận kỹ thuật** và **phê duyệt cuối cùng**. Bảng dưới đây là khung tham khảo cho ERP; doanh nghiệp phải điều chỉnh theo sản phẩm, quy trình và phân quyền thực tế.

### 5.1. Customer master

| Nội dung | Người xác nhận điển hình | Điều cần kiểm tra |
|---|---|---|
| Định danh và phân loại khách hàng | Customer Data Steward/Sales Operations | Mã duy nhất, tên, loại khách hàng, trạng thái và nhóm phân loại. |
| Thông tin pháp lý/thuế | Finance/Tax hoặc bộ phận được giao | Mã số thuế, tên pháp lý, địa chỉ hóa đơn và tài liệu theo yêu cầu áp dụng. |
| Địa chỉ giao hàng/địa chỉ hóa đơn | Sales Operations/Customer Service | Địa chỉ có hiệu lực, ship-to/bill-to và quan hệ với khách hàng. |
| Điều khoản thương mại | Sales/Commercial owner | Điều khoản giao hàng, thanh toán, bảng giá và hợp đồng. |
| Hạn mức và trạng thái tín dụng | Credit Control/Finance | Hạn mức, công nợ, ngày rà soát và phê duyệt ngoại lệ. |
| Quyền truy cập và chia sẻ | Data owner phối hợp Security/Privacy | Mục đích sử dụng, trường nhạy cảm, quyền xem/xuất và chia sẻ. |

Customer owner chịu trách nhiệm về chuẩn hồ sơ khách hàng; Finance/Credit Control phải xác nhận các trường tín dụng thuộc thẩm quyền của họ. Không để Sales tự tăng hạn mức tín dụng chỉ vì họ sở hữu quan hệ thương mại.

### 5.2. Supplier/vendor master

| Nội dung | Người xác nhận điển hình | Điều cần kiểm tra |
|---|---|---|
| Định danh và phân loại | Procurement/Vendor Management | Mã duy nhất, loại nhà cung cấp, trạng thái và nhóm hàng/dịch vụ. |
| Hồ sơ pháp lý và tuân thủ | Legal/Compliance/Procurement theo chính sách | Hồ sơ pháp nhân, sàng lọc, giấy phép hoặc tài liệu bắt buộc. |
| Thông tin thuế | Tax/Finance | Mã số thuế, loại thuế và thông tin hóa đơn. |
| Điều khoản mua hàng | Procurement | Incoterms/điều kiện giao hàng nếu áp dụng, điều khoản thanh toán, hợp đồng. |
| Tài khoản ngân hàng | Treasury/AP hoặc nhóm xác minh độc lập | Xác minh nguồn đáng tin cậy, kiểm tra thay đổi bất thường và phân tách người tạo/người duyệt. |
| Trạng thái được phép giao dịch | Procurement owner và các bộ phận kiểm soát liên quan | Đủ điều kiện sử dụng trong phạm vi công ty/đơn vị nào. |

Thay đổi tài khoản ngân hàng nhà cung cấp là dữ liệu rủi ro cao. Cần quy trình xác minh độc lập theo chính sách, ghi log, kiểm soát thay đổi và kiểm tra giao dịch sau cập nhật. Người nhập thay đổi không nên tự phê duyệt thay đổi đó.

### 5.3. Product/material master

| Nội dung | Người xác nhận điển hình | Điều cần kiểm tra |
|---|---|---|
| Mã và mô tả sản phẩm/vật tư | Product Data Steward/Product Management | Quy tắc đặt mã, tên, nhóm hàng, trạng thái và tránh trùng. |
| Thuộc tính kỹ thuật | Engineering/Quality | Kích thước, thành phần, tiêu chuẩn, phiên bản và đặc tính chất lượng. |
| Đơn vị đo và quy đổi | Supply Chain/Engineering; Finance khi ảnh hưởng định giá | Đơn vị cơ sở, đơn vị mua/bán, hệ số chuyển đổi và làm tròn. |
| Phân loại mua/bán/sản xuất | Procurement/Sales/Production | Loại vật tư, khả năng mua/bán/sản xuất và phạm vi sử dụng. |
| Định giá và tài khoản | Finance/Cost Accounting | Phương pháp định giá, nhóm tài khoản và quy tắc hạch toán. |
| Kho, lô và serial | Warehouse/Operations/Quality | Điều kiện quản lý kho, batch/lot, serial và truy xuất. |

Không để một nhóm tự xác nhận toàn bộ thuộc tính vật tư nếu dữ liệu đó ảnh hưởng đến định giá, chất lượng, an toàn hoặc truy xuất.

### 5.4. Finance và accounting master

| Nội dung | Người xác nhận điển hình | Điều cần kiểm tra |
|---|---|---|
| Chart of Accounts | Chief Accountant/Group Controller | Mã, tên, loại tài khoản, tính chất và mapping báo cáo. |
| Cost center/profit center | Finance Controller và đơn vị quản lý | Owner, cấp tổ chức, hiệu lực, quy tắc phân bổ và báo cáo. |
| Tax code/tax determination | Tax specialist/Finance | Phạm vi pháp nhân, loại giao dịch và hiệu lực. |
| Payment terms/bank data | Treasury/AP/Finance | Điều khoản, phương thức, tài khoản và kiểm soát thanh toán. |
| Currency/exchange rate type | Treasury/Finance | Loại tiền, nguồn tỷ giá, ngày hiệu lực và quy tắc quy đổi. |
| Posting rule/account determination | Finance/Accounting owner | Điều kiện hạch toán, mapping và kiểm thử bút toán. |

Các trường kế toán không nên được xác nhận chỉ bởi đối tác cấu hình. Finance phải kiểm tra kết quả hạch toán, mapping và đối soát theo chính sách áp dụng.

### 5.5. Organization và location master

| Nội dung | Người xác nhận điển hình | Điều cần kiểm tra |
|---|---|---|
| Legal entity/company code | Finance, Legal/Tax khi áp dụng | Pháp nhân, phạm vi ghi sổ, kỳ và đồng tiền. |
| Plant/storage location | Operations/Warehouse | Địa điểm, chức năng, quan hệ plant-kho và trạng thái. |
| Sales/purchasing organization | Sales/Procurement owner | Phạm vi thương mại và quan hệ pháp nhân/đơn vị. |
| Department/position | HR/Organization owner | Cơ cấu, quản lý, ngày hiệu lực và quan hệ nhân sự. |
| Cost/profit center | Finance và đơn vị chịu trách nhiệm | Trách nhiệm chi phí/lợi nhuận, mapping và hiệu lực. |

Một đối tượng tổ chức có thể ảnh hưởng nhiều miền khác. Khi đổi company code hoặc plant, cần đánh giá quyền, báo cáo, tích hợp, giao dịch mở và migration.

### 5.6. Employee/workforce data

HR thường là data owner của hồ sơ nhân sự và quan hệ công việc; quản lý trực tiếp xác nhận một số thông tin nhiệm vụ/đơn vị; Security/IAM nhận sự kiện để cấp/thu hồi quyền theo quy trình. Cần xác định trường nhạy cảm, mục đích sử dụng, quyền xem, thời hạn lưu và cách xử lý dữ liệu nghỉ việc/chuyển vị trí. Không dùng toàn bộ hồ sơ nhân sự làm dữ liệu đào tạo hoặc kiểm thử nếu không có căn cứ và biện pháp bảo vệ phù hợp.

### 5.7. Transactional và analytical data

Với giao dịch, process owner chịu trách nhiệm quy trình và điểm kiểm soát; người lập/ghi nhận chịu trách nhiệm đầu vào; người duyệt xác nhận giao dịch theo thẩm quyền; Finance/Operations xác nhận các số liệu thuộc phạm vi chuyên môn. Với dữ liệu báo cáo dẫn xuất, reporting owner phải xác nhận định nghĩa KPI, công thức, nguồn, thời điểm chốt, quy tắc loại trừ và đối soát với nguồn nghiệp vụ.

## 6. Xác định nguồn dữ liệu chuẩn và quy tắc quản lý thay đổi

### 6.1. Source of record theo từng thuộc tính

Không phải lúc nào một hệ thống cũng là nguồn chuẩn cho mọi thuộc tính của một bản ghi. Ví dụ hồ sơ nhà cung cấp có thể được khởi tạo trong MDM/ERP, nhưng thông tin tài khoản ngân hàng được xác minh từ một kênh độc lập; dữ liệu thuế có thể lấy từ nguồn đã được Finance xác nhận. Vì vậy cần chỉ định nguồn chuẩn theo **miền hoặc thuộc tính trọng yếu**, không chỉ theo tên ứng dụng.

Một ma trận source-of-record nên có:

- Miền, đối tượng và thuộc tính.
- Hệ thống/đơn vị tạo và duy trì.
- Hệ thống nhận/sử dụng.
- Quy tắc ưu tiên khi có xung đột.
- Tần suất đồng bộ, thời điểm hiệu lực và cơ chế đối soát.
- Người sở hữu, steward và đầu mối kỹ thuật.
- Quy tắc xử lý lỗi, dữ liệu đến muộn và bản ghi trùng.

Nếu hai hệ thống cùng cho phép sửa một thuộc tính mà không có quy tắc phân xử, sẽ phát sinh nhiều phiên bản dữ liệu. Cần xác định một nơi có quyền ghi chuẩn hoặc thiết kế workflow đồng bộ có chủ sở hữu.

### 6.2. Luồng tạo mới và thay đổi dữ liệu

Một luồng chuẩn có thể gồm:

1. Người yêu cầu gửi đề nghị kèm bằng chứng và phạm vi sử dụng.
2. Hệ thống kiểm tra trường bắt buộc, định dạng, mã trùng và quy tắc cơ bản.
3. Data steward rà soát, đối chiếu nguồn và chuyển đến người xác nhận thuộc tính.
4. Data owner hoặc người được ủy quyền phê duyệt theo mức rủi ro.
5. MDM/ERP tạo hoặc cập nhật bản ghi, ghi nhận người thao tác và thời điểm.
6. Dữ liệu được phân phối đến hệ thống liên quan; kiểm tra đồng bộ và lỗi.
7. Steward theo dõi chất lượng và đóng yêu cầu sau khi có bằng chứng.

Thay đổi trường nhạy cảm như tài khoản ngân hàng, mã số thuế, pháp nhân, điều khoản thanh toán hoặc trạng thái tín dụng cần bước xác minh riêng. Không áp dụng cùng một cấp duyệt cho mọi trường.

### 6.3. Version, effective date và lịch sử

Dữ liệu tổ chức, điều khoản, trạng thái và mapping thường có thời gian hiệu lực. Cần lưu:

- Giá trị trước/sau và ngày hiệu lực.
- Người yêu cầu, người xác nhận, người phê duyệt và thời điểm.
- Lý do, bằng chứng và ticket/decision ID.
- Hệ thống nhận dữ liệu và trạng thái đồng bộ.
- Giao dịch đang mở bị ảnh hưởng và quy tắc chuyển tiếp.

Không xóa hoặc ghi đè lịch sử theo cách làm thay đổi nghĩa dữ liệu của giao dịch đã hoàn tất. Với bản ghi không còn sử dụng, ưu tiên trạng thái inactive/blocked hoặc end-date theo khả năng ERP và chính sách lưu trữ.

## 7. Định nghĩa và đo lường chất lượng dữ liệu

Data owner quyết định mức chất lượng cần đạt theo rủi ro nghiệp vụ; steward duy trì rule và theo dõi; producer sửa lỗi tại nguồn; IT cung cấp công cụ và báo cáo kỹ thuật.

### 7.1. Các chiều chất lượng phổ biến

| Chiều chất lượng | Ý nghĩa | Ví dụ kiểm tra |
|---|---|---|
| **Accuracy – chính xác** | Giá trị phản ánh đúng thực tế hoặc nguồn được xác minh. | Tài khoản ngân hàng khớp hồ sơ xác minh; mã số thuế đúng. |
| **Completeness – đầy đủ** | Các trường bắt buộc theo loại bản ghi có giá trị. | Nhà cung cấp thuộc nhóm thanh toán phải có thông tin thanh toán hợp lệ. |
| **Validity – hợp lệ** | Giá trị tuân thủ kiểu, định dạng, miền giá trị và rule. | Ngày hiệu lực hợp lệ; đơn vị đo thuộc danh mục được phép. |
| **Uniqueness – duy nhất** | Không có bản ghi trùng theo quy tắc nhận diện. | Một nhà cung cấp không bị tạo hai mã cho cùng thực thể nếu chính sách yêu cầu một hồ sơ chung. |
| **Consistency – nhất quán** | Thuộc tính không mâu thuẫn giữa hệ thống hoặc đối tượng liên quan. | Company code, plant và purchasing organization có quan hệ hợp lệ. |
| **Timeliness – kịp thời** | Dữ liệu có sẵn đúng thời điểm quy trình cần. | Thay đổi trạng thái nhà cung cấp được phân phối trước giao dịch mua tiếp theo. |
| **Integrity – toàn vẹn** | Quan hệ và ràng buộc giữa các đối tượng được duy trì. | Giao dịch tham chiếu đến customer/material đang hoạt động và hợp lệ. |

Một bản ghi có thể đầy đủ nhưng không chính xác; có thể hợp lệ về định dạng nhưng sai ý nghĩa. Vì vậy không dùng một điểm chất lượng tổng hợp để che một lỗi trọng yếu.

### 7.2. Định nghĩa KPI chất lượng

Ví dụ:

\[
\text{Tỷ lệ đầy đủ} =
\frac{\text{Số bản ghi đạt các trường bắt buộc}}
{\text{Tổng số bản ghi thuộc phạm vi kiểm tra}}\times100\%
\]

\[
\text{Tỷ lệ trùng} =
\frac{\text{Số bản ghi bị xác định trùng}}
{\text{Tổng số bản ghi được kiểm tra}}\times100\%
\]

Mẫu số và phạm vi phải được xác định rõ: bản ghi đang hoạt động hay tất cả bản ghi, kỳ nào, pháp nhân nào, loại nào và nguồn nào. Đối với dữ liệu trọng yếu, có thể dùng số lượng lỗi nghiêm trọng hoặc số chênh lệch chưa giải trình thay vì chỉ dùng tỷ lệ.

### 7.3. Ngưỡng chất lượng theo mức độ trọng yếu

Không nên đặt một ngưỡng chung cho mọi trường. Có thể phân loại:

- **Critical:** sai có thể gây sai hạch toán, thanh toán nhầm, vi phạm quyền, vi phạm tuân thủ hoặc làm gián đoạn quy trình trọng yếu. Thường yêu cầu không còn lỗi chưa giải trình trước khi sử dụng.
- **High:** ảnh hưởng đáng kể đến vận hành, báo cáo hoặc khách hàng; cần ngưỡng và hạn khắc phục rõ.
- **Medium/Low:** ảnh hưởng hạn chế, có thể xử lý theo backlog nếu có biện pháp tạm và không vi phạm hard gate.

Ví dụ, thiếu mô tả phụ của một vật tư có thể không chặn migration; sai đơn vị tính hoặc hệ số quy đổi có thể làm sai tồn kho và giá trị nên phải xử lý trước khi giao dịch. Data owner phải phê duyệt cách phân loại và ngưỡng.

## 8. Trách nhiệm data owner và steward trong migration ERP

Migration là một trong những thời điểm quan trọng nhất để xác nhận dữ liệu. Đội kỹ thuật có thể chứng minh file được nạp và số bản ghi được tạo, nhưng chỉ nghiệp vụ mới có thể xác nhận dữ liệu sau chuyển đổi có đúng ý nghĩa và sử dụng được.

### 8.1. Phân vai trong các bước migration

| Bước | Data owner | Data steward | Data producer/source owner | Migration/IT team |
|---|---|---|---|---|
| Xác định phạm vi | A: xác nhận đối tượng và tiêu chí | R: lập danh mục và chuẩn bị | C | C |
| Profiling dữ liệu nguồn | A/C: xác nhận rủi ro | R: phân tích chất lượng | R: giải thích nguồn và sửa lỗi | R: trích xuất/công cụ |
| Mapping và chuyển đổi | A: phê duyệt ý nghĩa/rule | R/C: điều phối mapping | C/R: xác nhận thuộc tính | R: thiết kế và thực hiện transform |
| Làm sạch/deduplicate | A: quyết định quy tắc và ngoại lệ | R: điều phối, theo dõi | R: xác minh bản ghi | C/R: công cụ và xử lý kỹ thuật |
| Mock load | A/C: xem xét kết quả nghiệp vụ | R: tổng hợp lỗi | C | R: tải và log |
| Reconciliation | A: xác nhận tiêu chí và kết quả miền | R: chuẩn bị báo cáo | R: xác nhận số liệu nguồn | R: đối chiếu kỹ thuật |
| Cutover load | A: ký xác nhận nghiệp vụ | R: điều phối sign-off | C/R | R: thực hiện tải chính thức |
| Hậu kiểm/go-live | A: chấp nhận dữ liệu trong phạm vi | R: theo dõi issue | R: xác nhận giao dịch thực tế | R: monitoring/đối soát |

### 8.2. Những nội dung owner cần xác nhận

- Phạm vi bản ghi và thời điểm chốt dữ liệu.
- Định nghĩa, mapping và quy tắc chuyển đổi có làm thay đổi ý nghĩa không.
- Quy tắc loại trùng, hợp nhất và giữ mã lịch sử.
- Các trường bắt buộc, giá trị mặc định và ngoại lệ.
- Kết quả tải thử và lỗi còn mở.
- Đối soát số lượng, tổng giá trị và quan hệ giữa các đối tượng.
- Mức sai lệch được phép và người có thẩm quyền chấp nhận.
- Tình trạng dữ liệu trọng yếu trước cutover và kế hoạch xử lý sau tải.

Owner không cần tự chạy script hoặc kiểm tra log kỹ thuật từng dòng. Họ cần nhận được báo cáo đủ rõ để quyết định: phạm vi nào đạt, phạm vi nào không đạt, sai lệch nào trọng yếu và ai chịu trách nhiệm xử lý.

### 8.3. Đối soát không chỉ là đếm số bản ghi

Tùy miền dữ liệu, cần kiểm tra nhiều lớp:

- **Count reconciliation:** số bản ghi nguồn, số bản ghi loại trừ có lý do, số bản ghi tải thành công/thất bại.
- **Field-level validation:** trường bắt buộc, định dạng, mapping và giá trị chuyển đổi.
- **Relationship validation:** liên kết customer–address, supplier–company code, material–plant, account–company code.
- **Value reconciliation:** tổng số dư, công nợ, tồn kho, số lượng, giá trị và tiền tệ.
- **Business sampling:** lấy mẫu có trọng số/rủi ro để người nghiệp vụ xác nhận bản ghi thực tế.
- **Exception reconciliation:** danh sách bản ghi lỗi, nguyên nhân, quyết định và bằng chứng xử lý.

Đếm đủ số bản ghi không chứng minh dữ liệu đúng. Ví dụ một triệu dòng tồn kho có thể tải thành công nhưng sai đơn vị tính hoặc plant, khiến tổng số lượng và giá trị bị sai.

## 9. Quy trình xác nhận dữ liệu theo vòng đời

Quy trình cần phân biệt xác nhận định nghĩa, xác nhận bản ghi, xác nhận tập dữ liệu migration và xác nhận dữ liệu trong vận hành.

~~~~mermaid
flowchart TD
    A[Xác định miền và phạm vi dữ liệu] --> B[Chỉ định owner và steward]
    B --> C[Phê duyệt định nghĩa, nguồn chuẩn và rule]
    C --> D[Producer tạo/cập nhật dữ liệu]
    D --> E[Kiểm tra tự động và steward review]
    E --> F{Đạt rule và bằng chứng?}
    F -- Chưa --> G[Đăng ký issue và trả về nguồn sửa]
    G --> D
    F -- Đạt --> H[Owner/approver xác nhận theo thẩm quyền]
    H --> I[Phân phối hoặc sử dụng trong ERP]
    I --> J[Theo dõi chất lượng và đối soát]
    J --> K{Có issue hoặc thay đổi chính sách?}
    K -- Có --> G
    K -- Không --> L[Rà soát định kỳ và lưu bằng chứng]
~~~~

### 9.1. Xác nhận trước khi tạo hoặc thay đổi

Data steward kiểm tra yêu cầu có đủ căn cứ, nguồn, trường bắt buộc và không trùng. Các thuộc tính chuyên môn được gửi đến người xác nhận tương ứng. Owner hoặc người được ủy quyền phê duyệt các thay đổi vượt rule thông thường, đặc biệt là thay đổi nhạy cảm hoặc có tác động nhiều đơn vị.

### 9.2. Xác nhận dữ liệu trong UAT

Key user cần thử dữ liệu trong bối cảnh quy trình thực tế. Ví dụ khách hàng phải được kiểm tra trong tạo đơn bán, kiểm tra tín dụng, xuất hóa đơn và báo cáo công nợ; vật tư phải được thử trong mua hàng, nhập kho, xuất dùng, định giá và báo cáo. Steward tổng hợp lỗi theo miền; owner quyết định mức đạt và chấp nhận ngoại lệ.

### 9.3. Xác nhận trước cutover và go-live

Trước cutover, mỗi owner cần xác nhận:

- Phạm vi dữ liệu và snapshot đúng thời điểm.
- Quy tắc transform và mapping đúng phiên bản được duyệt.
- Kết quả mock load, lỗi và hành động đã đóng.
- Đối soát dữ liệu trọng yếu đạt tiêu chí.
- Không còn lỗi critical chưa xử lý hoặc chưa được chấp thuận hợp lệ.
- Có người trực và phương án sửa/đối soát sau go-live.

Chữ ký owner phải gắn với phạm vi và bằng chứng cụ thể; không dùng một biên bản “data migration completed” chung cho mọi miền.

### 9.4. Xác nhận trong vận hành

Sau go-live, steward theo dõi dashboard, issue và thay đổi dữ liệu; owner rà soát xu hướng, ngoại lệ, chất lượng và nhu cầu chính sách. Các sự kiện như mở pháp nhân, đổi nhà cung cấp, thay đổi tài khoản, thêm sản phẩm hoặc sửa cấu trúc tổ chức phải đi qua quy trình quản trị dữ liệu tương ứng.

## 10. Xử lý data quality issue và cơ chế escalation

### 10.1. Vòng đời một issue

1. **Detect:** phát hiện từ rule tự động, người dùng, đối soát, kiểm toán hoặc tích hợp.
2. **Register:** tạo mã issue, miền, bản ghi/trường, nguồn, thời điểm và mức ảnh hưởng.
3. **Triage:** steward xác định mức độ, phạm vi, nguyên nhân sơ bộ và owner xử lý.
4. **Contain:** chặn sử dụng, cách ly, cảnh báo hoặc dùng kiểm soát tạm nếu có rủi ro.
5. **Correct:** producer/source owner sửa tại nguồn; tránh sửa ở bản sao downstream mà không sửa source of record.
6. **Validate:** steward/validator kiểm tra lại rule, đối chiếu và bằng chứng.
7. **Approve exception/closure:** owner hoặc người được ủy quyền xác nhận nếu có ngoại lệ hoặc ảnh hưởng trọng yếu.
8. **Prevent recurrence:** phân tích nguyên nhân gốc, sửa quy trình, rule, tích hợp hoặc đào tạo.

### 10.2. Phân loại mức độ

| Mức | Ví dụ | Hành động |
|---|---|---|
| **Critical** | Sai tài khoản ngân hàng, sai pháp nhân ghi sổ, sai đơn vị tính gây sai tồn kho, vi phạm truy cập dữ liệu. | Cách ly/chặn giao dịch liên quan, thông báo owner và cấp quản trị, xử lý trước khi tiếp tục phạm vi bị ảnh hưởng. |
| **High** | Nhiều hồ sơ khách hàng trùng, mapping thuế sai ở một nhóm giao dịch, dữ liệu thiếu ảnh hưởng báo cáo trọng yếu. | Ưu tiên khắc phục, đánh giá phạm vi, theo dõi hằng ngày đến khi đóng. |
| **Medium** | Thiếu thuộc tính không chặn giao dịch nhưng làm giảm chất lượng báo cáo hoặc tìm kiếm. | Có owner và hạn xử lý theo SLA. |
| **Low** | Lỗi mô tả hoặc định dạng phụ không ảnh hưởng kiểm soát. | Đưa vào backlog và xử lý theo kế hoạch. |

Mức độ phải dựa trên tác động, không chỉ số lượng bản ghi. Một lỗi duy nhất ở tài khoản ngân hàng có thể nghiêm trọng hơn hàng nghìn lỗi mô tả không trọng yếu.

### 10.3. Khi nào cần escalation?

- Hai phòng ban không thống nhất định nghĩa hoặc nguồn chuẩn.
- Owner không có quyền quyết định hoặc vấn đề ảnh hưởng nhiều miền/pháp nhân.
- Lỗi critical chưa được xử lý trong thời hạn kiểm soát.
- Ngoại lệ vượt ngưỡng, ảnh hưởng pháp lý, tài chính, bảo mật hoặc quyền riêng tư.
- Nhà cung cấp/đối tác và doanh nghiệp tranh luận về trách nhiệm sửa dữ liệu.
- Lỗi lặp lại cho thấy vấn đề nằm ở quy trình, kiến trúc hoặc kiểm soát hệ thống.

Escalation phải nêu vấn đề, tác động, lựa chọn, khuyến nghị, quyết định cần có, người quyết định và hạn cuối. Không chỉ chuyển tiếp email hoặc ticket mà không chỉ rõ hành động cần phê duyệt.

## 11. Quản trị dữ liệu giữa các hệ thống và nhiều pháp nhân

### 11.1. Nguồn chuẩn, bản sao và trách nhiệm đồng bộ

ERP có thể là nguồn chuẩn của một số master data nhưng không nhất thiết sở hữu mọi miền. HRIS có thể là nguồn chuẩn của nhân viên; CRM có thể khởi tạo lead/customer; hệ thống quản lý sản phẩm có thể sở hữu thông số kỹ thuật; ERP tiêu thụ các thuộc tính cần cho giao dịch. Phải xác định ai có quyền tạo, sửa và phân phối từng thuộc tính.

Khi dữ liệu được sao chép qua API, middleware hoặc batch, trách nhiệm cần tách:

- Business owner xác nhận ý nghĩa và giá trị.
- Source owner bảo đảm bản ghi tại nguồn đúng và có hiệu lực.
- Integration owner bảo đảm mapping, truyền tải, retry và log.
- Target steward kiểm tra dữ liệu nhận được và xử lý sai lệch.
- Data owner quyết định xử lý xung đột hoặc ngoại lệ.

### 11.2. Quản trị mã dùng chung giữa pháp nhân

Với khách hàng, nhà cung cấp hoặc vật tư dùng chung, cần quyết định:

- Mã được dùng chung toàn tập đoàn hay tách theo pháp nhân?
- Thuộc tính nào là global và thuộc tính nào là local?
- Ai có quyền tạo bản ghi global; ai mở rộng dữ liệu theo company code/plant?
- Khi hai đơn vị gửi cùng một đối tượng, cách phát hiện và hợp nhất trùng?
- Nếu một đơn vị khóa nhà cung cấp, trạng thái có ảnh hưởng đơn vị khác không?

Không đồng nhất việc dùng chung một mã với việc mọi pháp nhân được phép sử dụng mọi thuộc tính hoặc giao dịch của nhau. Cần phân quyền theo tổ chức và chính sách chia sẻ.

### 11.3. Quy tắc đối soát giữa nguồn và đích

Đối với từng giao diện, cần định nghĩa số lượng, giá trị, khóa định danh, thời điểm đồng bộ, quy tắc cập nhật, thứ tự sự kiện và xử lý bản ghi lỗi. Một thông điệp được gửi thành công không đồng nghĩa dữ liệu đã được nghiệp vụ chấp nhận ở hệ thống đích.

Nếu hai hệ thống cùng sửa một thuộc tính, phải có quy tắc survivorship hoặc phân quyền ghi rõ. Tránh để hệ thống đến sau ghi đè dữ liệu chỉ vì timestamp mới hơn nếu chưa kiểm tra thẩm quyền và nguồn.

## 12. Bảo mật, quyền riêng tư và lưu trữ dữ liệu

Quản trị dữ liệu phải phối hợp với bảo mật và quyền riêng tư, đặc biệt với dữ liệu nhân viên, khách hàng, tài khoản thanh toán và thông tin nhạy cảm.

- Phân loại dữ liệu theo mức nhạy cảm và tác động nếu lộ/sai/mất.
- Xác định mục đích sử dụng, cơ sở xử lý và phạm vi chia sẻ theo chính sách/quy định áp dụng.
- Cấp quyền tối thiểu theo vai trò, miền và phạm vi tổ chức.
- Tách người tạo, người xác minh và người phê duyệt đối với trường rủi ro cao.
- Ghi log truy cập và thay đổi; rà soát quyền định kỳ.
- Kiểm soát dữ liệu dùng cho DEV/SIT/UAT, masking hoặc giả lập khi cần.
- Xác định thời hạn lưu, archive, xóa và legal hold theo chính sách.
- Quản lý tài khoản dịch vụ, API credential và quyền của đối tác.

Data owner xác định nhu cầu nghiệp vụ và phân loại dữ liệu trong phạm vi được giao; bộ phận Security/Privacy/Legal tư vấn và xác nhận yêu cầu chuyên môn. Không để owner tự miễn trừ yêu cầu pháp lý hoặc chính sách bảo mật.

## 13. Ví dụ thực tế: xác nhận miền nhà cung cấp trước khi migration

### 13.1. Bối cảnh giả định

Một doanh nghiệp chuẩn bị chuyển 8.000 hồ sơ nhà cung cấp từ hệ thống cũ sang ERP mới. Trong số đó có nhà cung cấp đang hoạt động, đã ngừng giao dịch, nhà cung cấp dùng chung nhiều pháp nhân và một số hồ sơ có thay đổi tài khoản ngân hàng gần đây.

Nhóm dự án phân công:

- **Data owner:** Giám đốc Procurement/Vendor Management chịu trách nhiệm cuối cùng về miền nhà cung cấp.
- **Data steward:** chuyên viên quản trị vendor master điều phối chuẩn dữ liệu, trùng lặp và issue.
- **Finance/Treasury:** xác minh tài khoản thanh toán và điều khoản tài chính.
- **Tax/Compliance:** xác minh trường thuế và hồ sơ tuân thủ thuộc phạm vi.
- **Source owner:** bộ phận đang quản lý dữ liệu tại hệ thống cũ, chịu trách nhiệm giải thích và sửa nguồn.
- **Migration/IT team:** trích xuất, mapping, transform, tải thử và báo cáo lỗi kỹ thuật.

### 13.2. Tiêu chí xác nhận miền

| Nhóm kiểm tra | Tiêu chí minh họa | Người xác nhận |
|---|---|---|
| Định danh | Không còn mã trùng chưa có quyết định; mỗi hồ sơ có mã nguồn và trạng thái. | Steward, owner. |
| Pháp lý/thuế | Hồ sơ thuộc phạm vi bắt buộc có thông tin hợp lệ hoặc được đánh dấu ngoại lệ theo chính sách. | Tax/Compliance. |
| Thanh toán | Hồ sơ được phép thanh toán có tài khoản đã xác minh; thay đổi gần đây có bằng chứng độc lập. | Treasury/AP. |
| Phạm vi pháp nhân | Quan hệ supplier–company code được mapping đúng và có owner. | Procurement/Finance. |
| Chất lượng tải | Bản ghi tải thành công, lỗi được phân loại và có kết quả xử lý. | Steward, migration lead. |
| Đối soát | Số lượng theo trạng thái/nhóm, quan hệ và trường trọng yếu khớp với báo cáo nguồn/đích. | Steward, owner, source owner. |

Các tiêu chí là ví dụ. Ngưỡng và phạm vi bắt buộc phải do doanh nghiệp xác định; không mặc định tất cả 8.000 hồ sơ đều phải hoạt động hoặc phải có cùng thuộc tính.

### 13.3. Xử lý một trường hợp thay đổi tài khoản ngân hàng

Một hồ sơ nhà cung cấp có tài khoản ngân hàng mới được nhập vào hệ thống cũ nhưng không có bằng chứng xác minh. Steward phát hiện trong profiling:

1. Đánh dấu hồ sơ là **pending verification**, không cho phép sử dụng để thanh toán trong đợt migration.
2. Yêu cầu source owner cung cấp nguồn và lịch sử thay đổi.
3. Treasury/AP xác minh độc lập theo kênh được doanh nghiệp phê duyệt.
4. Nếu xác minh thành công, lưu bằng chứng, người xác nhận và ngày hiệu lực; cập nhật hồ sơ theo workflow.
5. Nếu không xác minh được, giữ trạng thái bị chặn hoặc loại khỏi phạm vi dữ liệu được phép giao dịch; ghi owner và hạn xử lý.
6. Sau mock load, kiểm tra trạng thái và tài khoản ở ERP đích, bảo đảm bản ghi chưa xác minh không được mở để thanh toán.

Data owner Procurement quyết định cách xử lý hồ sơ nhà cung cấp trong miền và chấp nhận phạm vi migration; Treasury giữ trách nhiệm xác nhận thuộc tính thanh toán. Một chữ ký tổng thể của Procurement không thay thế xác nhận chuyên môn của Treasury.

### 13.4. Hồ sơ ký xác nhận miền

Hồ sơ sign-off nên gồm:

- Domain charter và danh sách owner/steward/validator.
- Phạm vi snapshot, nguồn, ngày chốt và số bản ghi.
- Data dictionary, mapping và quy tắc chuyển đổi.
- Báo cáo profiling, duplicate, completeness và validity.
- Danh sách ngoại lệ, lỗi critical/high và trạng thái xử lý.
- Kết quả mock load và reconciliation nguồn–đích.
- Bằng chứng xác minh thuộc tính chuyên môn.
- Danh sách bản ghi bị chặn/loại trừ và lý do.
- Chữ ký owner cùng các validator theo trường và phạm vi.

## 14. Chỉ số đánh giá hiệu quả quản trị dữ liệu

| KPI | Cách đo | Người theo dõi điển hình |
|---|---|---|
| Tỷ lệ miền có owner/steward được chỉ định | Miền có owner và steward được phê duyệt / tổng miền trong phạm vi. | Data governance lead. |
| Tỷ lệ critical data element có định nghĩa | Trường trọng yếu có định nghĩa, nguồn, rule và owner / tổng trường trọng yếu. | Steward. |
| Tỷ lệ bản ghi đạt rule | Bản ghi đạt rule theo chiều chất lượng / tổng bản ghi thuộc phạm vi đo. | Steward/data quality team. |
| Tỷ lệ issue quá hạn | Issue quá SLA / tổng issue đang mở. | Steward và owner. |
| Thời gian xử lý issue | Thời gian từ đăng ký đến xác nhận đóng, phân loại theo severity. | Data governance lead. |
| Tỷ lệ lỗi tái diễn | Issue lặp cùng nguyên nhân / tổng issue đã đóng. | Owner/process owner. |
| Tỷ lệ thay đổi có phê duyệt đúng | Thay đổi trọng yếu có bằng chứng và approver đúng / tổng thay đổi được kiểm tra. | Internal control/steward. |
| Tỷ lệ đối soát migration đạt | Miền/đối tượng đạt tiêu chí reconciliation / tổng miền/đối tượng trong phạm vi. | Migration lead và owner. |
| Tỷ lệ dữ liệu đồng bộ đúng hạn | Bản ghi đến đích trong SLA / tổng bản ghi cần đồng bộ. | Integration/data operations. |

KPI phải có định nghĩa, phạm vi, nguồn, kỳ đo, ngưỡng và người chịu trách nhiệm. Không dùng tỷ lệ bản ghi đạt rule để che một lỗi critical; báo cáo cần tách số lỗi theo mức độ và tác động.

## 15. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Giao data ownership cho IT vì dữ liệu nằm trong ERP. | Thiếu người quyết định ý nghĩa và chất lượng nghiệp vụ. | Chỉ định business owner; IT là custodian/technical owner. |
| Gọi một người là owner và steward cùng lúc mà không tách quyền. | Người tạo, sửa và phê duyệt có thể không được kiểm soát độc lập. | Tách nhiệm vụ theo rủi ro; quy định ủy quyền và kiểm soát bù trừ. |
| Một miền có nhiều owner ngang nhau nhưng không ai quyết định cuối. | Issue bị treo và xung đột không được giải quyết. | Chỉ định một A cho miền hoặc subdomain; các chuyên gia khác là validator/consulted. |
| Chỉ giao owner ở cấp tổng thể, không chỉ định validator theo trường. | Dữ liệu thuế, tài khoản ngân hàng hoặc thuộc tính kỹ thuật không được chuyên môn xác nhận. | Lập ma trận field-to-validator. |
| Steward chỉ làm báo cáo mà không có quyền điều phối. | Lỗi được phát hiện nhưng không ai sửa tại nguồn. | Giao quyền mở issue, yêu cầu sửa, theo dõi SLA và escalates. |
| Đối tác tự ký xác nhận migration. | Doanh nghiệp không chịu trách nhiệm rõ về tính đúng nghiệp vụ. | Đối tác xác nhận kỹ thuật; owner và validator nghiệp vụ ký miền. |
| Chỉ đếm bản ghi tải thành công. | Sai mapping, sai giá trị hoặc sai quan hệ vẫn lọt qua. | Đối soát count, field, relationship, value và business sampling. |
| Không xác định source of record. | Hệ thống ghi đè lẫn nhau và phát sinh nhiều phiên bản. | Chỉ định nguồn chuẩn theo miền/thuộc tính và quy tắc đồng bộ. |
| Chấp nhận ngoại lệ không có thời hạn. | Workaround trở thành dữ liệu sai lâu dài. | Có owner, kiểm soát tạm, hạn và tiêu chí đóng. |
| Không cập nhật owner/steward khi tái cơ cấu. | Quyết định dữ liệu không có người chịu trách nhiệm. | Rà soát domain charter theo chu kỳ và khi thay đổi tổ chức. |

## 16. Checklist và bài tập áp dụng

### 16.1. Checklist thiết lập quản trị dữ liệu cho ERP

- [ ] Đã xác định các miền dữ liệu và ranh giới master/reference/transactional/analytical.
- [ ] Mỗi miền có một data owner chịu trách nhiệm cuối cùng và người thay thế.
- [ ] Mỗi miền có data steward và nguồn lực quản trị hằng ngày.
- [ ] Đã chỉ định producer, validator, source owner, custodian và consumer.
- [ ] Có domain charter, data dictionary, business glossary và critical data elements.
- [ ] Đã xác định source of record theo miền/thuộc tính và quy tắc xung đột.
- [ ] Có field-to-validator matrix cho các trường chuyên môn/rủi ro cao.
- [ ] Có rule chất lượng, ngưỡng, mức độ và cách đo.
- [ ] Quy trình tạo/sửa/hợp nhất/khóa có phê duyệt và audit trail.
- [ ] Có luồng issue, SLA, escalation và phân tích nguyên nhân gốc.
- [ ] Có kế hoạch profiling, cleansing, mapping, mock load và reconciliation.
- [ ] Owner và validator ký xác nhận miền trước cutover theo bằng chứng.
- [ ] Quyền truy cập, dữ liệu nhạy cảm, masking, lưu trữ và xóa được kiểm soát.
- [ ] Có dashboard, KPI và lịch rà soát owner/steward sau go-live.

### 16.2. Bài tập

Một doanh nghiệp triển khai ERP cho ba pháp nhân và chuẩn bị migration ba miền: khách hàng, nhà cung cấp và vật tư. Trong profiling, nhóm phát hiện:

- Một khách hàng có hai mã khác nhau nhưng cùng mã số thuế; Sales cho rằng đây là hai kênh bán riêng, Finance muốn hợp nhất để kiểm soát công nợ.
- Một nhà cung cấp thay đổi tài khoản ngân hàng nhưng chưa có bằng chứng xác minh độc lập.
- Một vật tư có đơn vị mua là thùng, đơn vị tồn kho là chiếc; hệ số quy đổi giữa hai đơn vị đang khác nhau ở hai nhà máy.
- Đối tác migration đã tải thử thành công toàn bộ file và đề nghị ký xác nhận dữ liệu.

Hãy trả lời:

1. Ai nên là data owner và steward cho từng miền? Những vai trò nào cần xác nhận chuyên môn riêng?
2. Với khách hàng có hai mã, ai quyết định giữ riêng hay hợp nhất? Cần kiểm tra dữ liệu và quy trình nào trước khi quyết định?
3. Hồ sơ nhà cung cấp có tài khoản mới cần được xử lý ra sao trước khi cho phép thanh toán?
4. Ai xác nhận đơn vị tính và hệ số quy đổi vật tư? Hậu quả nào cần đánh giá nếu hệ số sai?
5. Vì sao tải thử thành công không đủ để data owner ký sign-off? Cần thêm bằng chứng nào?
6. Nêu các điều kiện hard gate trước cutover cho ba miền dữ liệu.

### 16.3. Gợi ý tự đối chiếu

1. Customer owner thường thuộc Sales/Customer Operations; supplier owner thuộc Procurement/Vendor Management; material owner thuộc Product/Engineering/Supply Chain theo mô hình. Finance xác nhận công nợ, Treasury/AP xác minh tài khoản thanh toán, Tax/Compliance xác nhận trường thuộc chuyên môn, Engineering/Operations xác nhận thuộc tính vật tư và đơn vị tính. Steward được chỉ định cho từng miền để điều phối chất lượng.
2. Customer owner quyết định theo chính sách master data sau khi tham vấn Sales và Finance. Cần so sánh pháp nhân, mã số thuế, địa chỉ, quan hệ công ty liên quan, kênh bán, điều khoản và lịch sử giao dịch. Có thể giữ một hồ sơ global với các phần mở rộng theo sales area/company code nếu ERP hỗ trợ và đáp ứng nhu cầu; không hợp nhất chỉ dựa trên tên giống nhau.
3. Đánh dấu pending verification và chặn sử dụng cho thanh toán; source owner cung cấp lịch sử; Treasury/AP xác minh độc lập; lưu bằng chứng và phê duyệt; sau đó mới cập nhật/cho phép theo workflow. Nếu không xác minh được, giữ blocked và ghi owner/hạn xử lý.
4. Product/Material owner hoặc Engineering xác nhận quy cách; Supply Chain/Warehouse xác nhận cách vận hành; Finance/Cost Accounting đánh giá ảnh hưởng định giá. Hệ số sai có thể làm sai tồn kho, nhu cầu mua, xuất dùng, giá vốn và báo cáo.
5. Tải thành công chỉ chứng minh thao tác kỹ thuật. Cần profiling, mapping approval, kiểm tra trường, quan hệ, bản ghi trùng, đối soát số lượng/giá trị, business sampling, danh sách ngoại lệ và xác nhận của owner/validator theo trường.
6. Không còn lỗi critical chưa giải trình về định danh, pháp nhân, tài khoản thanh toán, mã số thuế, đơn vị tính/hệ số quy đổi và mapping ảnh hưởng giao dịch; mọi ngoại lệ phải được chấp thuận đúng thẩm quyền, có biện pháp kiểm soát và hạn. Owner từng miền ký đúng phạm vi bằng chứng.

**Điểm cần ghi nhớ:** Data owner chịu trách nhiệm cuối cùng về ý nghĩa, tiêu chuẩn và mức chất lượng của miền; data steward biến các tiêu chuẩn đó thành công việc quản trị hằng ngày, theo dõi lỗi và điều phối sửa tại nguồn. Mỗi miền cần có người xác nhận chuyên môn cho các thuộc tính rủi ro cao, nguồn dữ liệu chuẩn, quy tắc chất lượng và bằng chứng sign-off. Trong triển khai ERP, sự phân công này giúp migration, tích hợp, kiểm thử và vận hành có người chịu trách nhiệm rõ ràng, đồng thời giữ dữ liệu đáng tin cậy xuyên phòng ban và pháp nhân.
