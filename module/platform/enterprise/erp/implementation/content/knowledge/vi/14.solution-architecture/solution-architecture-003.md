# Phân định hệ thống nguồn chuẩn cho từng miền dữ liệu

## 1. Mục tiêu và bối cảnh kiến trúc ERP

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp thường vận hành nhiều hệ thống cùng lúc: ERP, CRM, WMS, POS, HRM, hệ thống ngân hàng, hóa đơn điện tử, nền tảng thương mại điện tử, ứng dụng chuyên ngành và kho dữ liệu báo cáo. Một thông tin có thể xuất hiện ở nhiều nơi. Ví dụ, mã khách hàng được tạo trong CRM, được đồng bộ sang ERP để lập hóa đơn, xuất hiện ở cổng chăm sóc khách hàng và tiếp tục được tổng hợp trong hệ thống phân tích.

Nếu không quy định **hệ thống nào là nguồn chuẩn cho từng miền dữ liệu**, các ứng dụng có thể tự sửa cùng một thông tin theo những quy tắc khác nhau. Tên khách hàng trong CRM không giống tên trên hóa đơn; mã hàng ở WMS không khớp mã hàng ERP; địa chỉ giao hàng thay đổi ở một hệ thống nhưng không truyền sang hệ thống khác; hoặc một giao dịch bán được ghi nhận hai lần vì hai bên đều cho rằng mình có quyền tạo dữ liệu gốc.

Phân định nguồn chuẩn là quyết định kiến trúc và quản trị dữ liệu: **ai sở hữu dữ liệu, hệ thống nào có thẩm quyền tạo/sửa, hệ thống nào chỉ tiêu thụ bản sao, và khi có sai lệch thì ai quyết định giá trị đúng**. Không có một hệ thống duy nhất luôn là nguồn chuẩn cho mọi dữ liệu. ERP có thể là nguồn chuẩn của sổ cái và tồn kho kế toán, CRM là nguồn chuẩn của cơ hội bán hàng, HRM là nguồn chuẩn của hồ sơ nhân sự, trong khi WMS là hệ thống thực thi và ghi nhận thao tác kho chi tiết.

Sau bài học, người học có thể:

- Phân biệt *authoritative source*, *system of record*, *system of entry* và bản sao dữ liệu tiêu thụ.
- Chia dữ liệu theo miền nghiệp vụ và xác định chủ sở hữu dữ liệu, người quản trị và hệ thống nguồn chuẩn.
- Thiết kế quy tắc tạo, sửa, phê duyệt, đồng bộ, lưu lịch sử và giải quyết xung đột.
- Phân định dữ liệu chủ với giao dịch phát sinh, dữ liệu tham chiếu và dữ liệu phân tích.
- Lập ma trận nguồn chuẩn, sơ đồ luồng dữ liệu và hợp đồng tích hợp cho kiến trúc ERP.
- Chuyển quyết định kiến trúc thành kế hoạch migration, phân quyền, kiểm thử và đối soát liên hệ thống.

## 2. Các khái niệm cần phân biệt

Các thuật ngữ thường được dùng lẫn nhau nhưng có ý nghĩa khác nhau. Một hệ thống có thể cho phép nhập dữ liệu mà không có quyền quyết định giá trị chính thức.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Authoritative source** | Nguồn có thẩm quyền xác định giá trị đúng của một thuộc tính hoặc miền dữ liệu theo chính sách đã duyệt | HRM là nguồn chuẩn của ngày bắt đầu làm việc; ERP là nguồn chuẩn của số dư kế toán |
| **System of record (SoR)** | Hệ thống lưu giữ bản ghi chính thức của đối tượng hoặc giao dịch, có lịch sử và trách nhiệm kiểm soát | ERP lưu sổ cái và chứng từ công nợ đã ghi sổ |
| **System of entry** | Hệ thống/giao diện nơi người dùng khởi tạo hoặc cập nhật dữ liệu trong quy trình | Cổng nhà cung cấp tiếp nhận đề nghị cập nhật thông tin NCC |
| **System of engagement** | Hệ thống hỗ trợ tương tác với người dùng, khách hàng hoặc đối tác | CRM, portal, ứng dụng chăm sóc khách hàng |
| **Consumer / downstream system** | Hệ thống nhận bản sao hoặc sự kiện từ nguồn chuẩn để thực hiện nghiệp vụ khác | WMS nhận đơn bán đã được xác nhận từ ERP |
| **Reference data service** | Dịch vụ quản trị danh mục mã, phân loại hoặc quy tắc dùng chung | Danh mục tiền tệ, quốc gia, đơn vị tính, mã ngành |
| **Analytical store** | Kho dữ liệu phục vụ báo cáo/phân tích, thường nhận dữ liệu từ nhiều SoR | Data warehouse hoặc lakehouse |

Ví dụ, người dùng có thể thay đổi địa chỉ giao hàng trên portal. Portal là **system of entry** cho yêu cầu thay đổi; CRM hoặc ERP có thể là nguồn chuẩn của hồ sơ khách hàng tùy thuộc chính sách; ERP vẫn có thể là nguồn chuẩn của địa chỉ được dùng trên hóa đơn. Khi yêu cầu được duyệt, hệ thống chủ sở hữu phát sự kiện cập nhật tới các hệ thống tiêu thụ.

Cần xác định **cấp hạt dữ liệu** (*data granularity*). CRM có thể là nguồn chuẩn của hồ sơ quan hệ khách hàng và thông tin liên hệ; ERP có thể quản lý tài khoản khách hàng theo pháp nhân, điều khoản thanh toán, hạn mức tín dụng và thông tin xuất hóa đơn. Hai hệ thống không nhất thiết giữ cùng một bản ghi hoặc cùng phạm vi thuộc tính.

## 3. Nguyên tắc: xác định nguồn chuẩn theo miền và thuộc tính

Không nên bắt đầu bằng câu hỏi “ERP hay CRM là master?”. Hãy bắt đầu từ **miền dữ liệu**, đối tượng, thuộc tính và quyết định nghiệp vụ cần được kiểm soát.

Một miền dữ liệu (*data domain*) là nhóm thông tin có ý nghĩa nghiệp vụ và có chủ sở hữu tương đối rõ. Ví dụ:

- **Party/Customer:** khách hàng, liên hệ, địa chỉ, quan hệ và điều kiện giao dịch.
- **Supplier:** nhà cung cấp, thông tin pháp lý, điều khoản mua, trạng thái và tài khoản thanh toán.
- **Product/Item:** hàng hóa, dịch vụ, đơn vị tính, quy cách và phân loại.
- **Organization:** pháp nhân, đơn vị, phòng ban, trung tâm chi phí và cơ cấu báo cáo.
- **Location:** kho, nhà máy, địa điểm, vị trí lưu trữ và vùng giao hàng.
- **Inventory:** tồn theo mã hàng, kho, vị trí, lô/serial và trạng thái.
- **Commercial terms:** bảng giá, chiết khấu, điều khoản mua/bán và hiệu lực.
- **Finance:** chart of accounts, kỳ kế toán, số dư, bút toán và công nợ.
- **People:** nhân viên, chức danh, đơn vị và trạng thái làm việc.
- **Asset:** hồ sơ tài sản, nguyên giá, hao mòn, vị trí và vòng đời.

Một miền có thể cần nhiều nguồn chuẩn theo **thuộc tính hoặc phạm vi**. Ví dụ, HRM sở hữu mã nhân viên và trạng thái làm việc; ERP sở hữu tài khoản kế toán, trung tâm chi phí dùng để hạch toán; IAM/Directory quản lý tài khoản đăng nhập và nhóm quyền. Cần xác định trường nào được đồng bộ một chiều, trường nào do hệ thống đích bổ sung và trường nào cần quy trình phối hợp.

### 3.1. Không có “single source of truth” cho toàn bộ doanh nghiệp

Cụm từ “một nguồn sự thật duy nhất” thường hữu ích như mục tiêu quản trị, nhưng không nên hiểu là mọi dữ liệu phải nằm trong một ứng dụng. Mục tiêu thực tế là:

1. Mỗi miền/thuộc tính có **một thẩm quyền quyết định** được chỉ rõ.
2. Các bản sao có nguồn gốc, phiên bản và thời điểm cập nhật có thể truy vết.
3. Hệ thống tiêu thụ không tự ý ghi ngược vào trường do hệ thống khác sở hữu.
4. Xung đột được chuyển tới đúng chủ dữ liệu.
5. Báo cáo biết chọn phiên bản và thời điểm dữ liệu phù hợp.

Nếu ERP quản lý tồn kế toán và WMS quản lý vị trí/di chuyển vật lý, cả hai đều có dữ liệu tồn nhưng có **góc nhìn và vai trò khác nhau**. WMS có thể là nguồn chuẩn của sự kiện tác nghiệp kho; ERP là nguồn chuẩn của giá trị tồn và bút toán kế toán. Hai số liệu phải được đối soát theo quy tắc, không cố ép một hệ thống làm chủ mọi khía cạnh.

## 4. Phân loại dữ liệu trước khi phân định nguồn chuẩn

| Loại dữ liệu | Đặc điểm | Ví dụ | Cách quản trị |
| --- | --- | --- | --- |
| **Dữ liệu chủ (master)** | Mô tả đối tượng tồn tại tương đối lâu, được nhiều giao dịch tham chiếu | Khách hàng, NCC, hàng hóa, pháp nhân, kho | Chủ dữ liệu, quy trình tạo/sửa, kiểm tra trùng và phiên bản |
| **Dữ liệu tham chiếu (reference)** | Danh mục mã và giá trị được chuẩn hóa để phân loại | Tiền tệ, quốc gia, đơn vị tính, mã thuế, trạng thái | Danh mục chuẩn, kiểm soát thay đổi và ngày hiệu lực |
| **Dữ liệu giao dịch (transaction)** | Ghi lại sự kiện hoặc cam kết phát sinh tại thời điểm cụ thể | PO, SO, phiếu nhập, hóa đơn, thanh toán | Hệ thống phát sinh và ghi sổ chịu trách nhiệm chứng từ |
| **Dữ liệu số dư (balance)** | Tổng hợp trạng thái tại một thời điểm | Tồn kho, AR/AP, số dư GL | Tính từ giao dịch hoặc số dư mở đã đối soát |
| **Dữ liệu phân tích (analytical)** | Tích hợp nhiều nguồn, biến đổi để báo cáo | Doanh thu đa pháp nhân, KPI tồn kho | Data lineage, quy tắc hợp nhất và độ trễ dữ liệu |
| **Dữ liệu cấu hình (configuration)** | Điều khiển hành vi hệ thống | Workflow, hạn mức, tài khoản định khoản, thuế | Chủ quy trình, quản trị cấu hình, kiểm soát phiên bản |

Không nên coi số dư là dữ liệu chủ chỉ vì được nạp lúc đầu. Ví dụ, tồn kho đầu kỳ là số dư mở được đối soát; các phiếu nhập/xuất sau đó tạo nên trạng thái tồn mới. Khi chuyển ERP, cần quyết định chuyển **giao dịch lịch sử, số dư mở hay cả hai** theo cách tránh ghi nhận hai lần.

## 5. Ma trận miền dữ liệu và hệ thống nguồn chuẩn tham chiếu

Bảng dưới là **mô hình tham khảo**, không phải cấu hình bắt buộc cho mọi doanh nghiệp. Cần xác nhận các ứng dụng thực tế, phạm vi phiên bản, pháp nhân và trách nhiệm nghiệp vụ trước khi phê duyệt.

| Miền dữ liệu | Hệ thống có thể là nguồn chuẩn | Hệ thống tiêu thụ thường gặp | Chủ sở hữu nghiệp vụ gợi ý |
| --- | --- | --- | --- |
| Pháp nhân, đơn vị, trung tâm chi phí | ERP hoặc dịch vụ quản trị tổ chức tập đoàn | HRM, CRM, WMS, BI, IAM | Finance/Corporate Governance |
| Khách hàng tiềm năng và hoạt động bán | CRM | ERP, marketing, BI | Sales |
| Tài khoản khách hàng và điều khoản tín dụng | ERP hoặc MDM tích hợp với Finance | CRM, portal, AR, BI | Finance/AR cùng Sales |
| Nhà cung cấp và thông tin thanh toán | MDM/ERP theo quy trình procurement & AP | Mua hàng, AP, ngân hàng, portal | Procurement/AP |
| Hàng hóa và thuộc tính thương mại | PIM/MDM hoặc ERP tùy mô hình | CRM, e-commerce, WMS, POS, mua hàng | Product/Data Owner |
| Đơn vị tính và quy đổi | Dịch vụ danh mục chuẩn/MDM hoặc ERP được chỉ định | Mua, kho, bán, sản xuất, BI | Product/Operations |
| Tồn vật lý và thao tác kho | WMS nếu là hệ thống thực thi kho | ERP, OMS, BI | Warehouse Operations |
| Giá trị tồn và sổ kế toán | ERP | BI, hợp nhất, báo cáo tài chính | Finance |
| Đơn hàng bán và cam kết giao | ERP/OMS theo kiến trúc | WMS, vận tải, AR, CRM | Sales Operations |
| Đơn mua và cam kết nhà cung cấp | ERP/Procurement | WMS, AP, portal | Procurement |
| Nhân viên và trạng thái làm việc | HRM | ERP, IAM, workflow, BI | HR |
| Tài khoản đăng nhập và quyền kỹ thuật | IAM/Directory | ERP, CRM, WMS, portal | IT/Security |
| Tài sản cố định và khấu hao | ERP/Fixed Asset subledger | GL, BI, bảo trì | Finance/Asset Management |
| Bút toán và số dư sổ cái | ERP/GL | BI, consolidation, reporting | Finance/Controller |
| Hóa đơn điện tử và trạng thái truyền phát hành | ERP hoặc nền tảng hóa đơn được chỉ định | AP/AR, cơ quan/đối tác theo tích hợp | Tax/Finance |

Một hệ thống có thể giữ vai trò nguồn chuẩn cho miền này nhưng chỉ là nơi tiêu thụ của miền khác. Ví dụ, ERP tiêu thụ mã nhân viên từ HRM nhưng là nguồn chuẩn của trung tâm chi phí hạch toán. Hãy ghi rõ **nguồn chuẩn theo từng trường**, không chỉ một tên ứng dụng ở cấp tổng thể.

## 6. Phân định nguồn chuẩn theo thuộc tính

Đối với miền phức tạp, nên tạo bảng quyền sở hữu ở cấp thuộc tính.

Ví dụ miền khách hàng:

| Thuộc tính | Nguồn chuẩn đề xuất | Hệ thống được phép khởi tạo/thay đổi | Hệ thống nhận bản sao | Quy tắc |
| --- | --- | --- | --- | --- |
| Mã khách hàng tập đoàn | MDM hoặc ERP được chỉ định | Data Steward theo quy trình | CRM, ERP các pháp nhân, BI | Duy nhất trong phạm vi tập đoàn |
| Tên pháp lý | MDM/ERP master theo thẩm quyền pháp lý | Data Steward sau xác minh | ERP, hóa đơn, BI | Lưu chứng cứ và ngày hiệu lực |
| Tên giao dịch/hiển thị | CRM hoặc MDM | Sales/Data Steward | Portal, CRM, báo cáo | Có thể khác tên pháp lý |
| Địa chỉ xuất hóa đơn | ERP pháp nhân hoặc MDM theo chính sách | Finance/Data Steward | Hóa đơn, AR, BI | Kiểm tra theo pháp nhân và thời điểm |
| Địa chỉ giao hàng | ERP/OMS hoặc CRM tùy quy trình | Sales/Customer Service theo quyền | WMS, vận tải | Không tự thay đổi địa chỉ hóa đơn |
| Hạn mức tín dụng | ERP/credit management | Finance | CRM/OMS để kiểm tra trước bán | Có phê duyệt và ngày hiệu lực |
| Người liên hệ | CRM | Sales/Customer Service | ERP/portal khi cần | Phân quyền dữ liệu cá nhân |
| Tài khoản đăng nhập khách hàng | IAM/portal | Security/Customer Admin | Portal | Không lưu mật khẩu ở CRM/ERP |

Tương tự với miền hàng hóa, mã chuẩn và mô tả có thể do PIM/MDM quản trị, còn giá vốn và tài khoản định khoản có thể do ERP theo pháp nhân quản lý. Cần tách **thuộc tính mô tả sản phẩm** với **thuộc tính kiểm soát tài chính**.

### 6.1. Mẫu câu hỏi để xác định chủ sở hữu thuộc tính

Với mỗi trường dữ liệu, hỏi:

1. Ai có thẩm quyền quyết định giá trị đúng?
2. Ai là người đầu tiên có nhu cầu nhập hoặc thay đổi?
3. Ai phải xác minh và phê duyệt?
4. Hệ thống nào lưu bản ghi chính thức?
5. Hệ thống nào cần bản sao để thực hiện nghiệp vụ?
6. Khi hai giá trị khác nhau, quy tắc nào thắng và ai giải quyết?
7. Có cần lịch sử giá trị cũ, ngày hiệu lực hoặc lý do thay đổi không?
8. Ai chịu trách nhiệm chất lượng và thời gian cập nhật?

Nếu câu trả lời khác nhau theo pháp nhân, vùng hoặc loại giao dịch, hãy tách phạm vi trong ma trận thay vì chọn một quy tắc toàn cục không đúng.

## 7. Kiến trúc quản trị: tập trung, liên bang hoặc kết hợp

### 7.1. MDM tập trung

Một nền tảng **Master Data Management (MDM)** hoặc dịch vụ dữ liệu chủ được chỉ định tiếp nhận đề nghị, kiểm tra trùng, chuẩn hóa và phân phối bản ghi đã duyệt tới các ERP/CRM/WMS.

**Phù hợp khi:**
- Nhiều pháp nhân dùng chung khách hàng, nhà cung cấp hoặc hàng hóa.
- Cần quản lý mã chuẩn và quan hệ tập đoàn.
- Thay đổi một thuộc tính phải được xác minh trước khi lan truyền rộng.

**Điểm cần lưu ý:**
- MDM trở thành thành phần quan trọng, cần SLA và phương án dự phòng.
- Phải phân định thuộc tính chung và thuộc tính riêng từng pháp nhân.
- Quy trình phê duyệt có thể làm chậm việc tạo dữ liệu nếu thiết kế quá nặng.
- Không nên đẩy mọi giao dịch vận hành qua MDM; MDM quản lý dữ liệu chủ, không thay ERP xử lý đơn hàng hay bút toán.

### 7.2. Mô hình liên bang (federated)

Mỗi miền hoặc hệ thống chuyên trách giữ nguồn chuẩn của mình; các hệ thống trao đổi dữ liệu theo hợp đồng và quy tắc quản trị chung. Ví dụ HRM sở hữu nhân sự, CRM sở hữu khách hàng tiềm năng, ERP sở hữu công nợ và WMS sở hữu thao tác kho.

**Phù hợp khi:**
- Các miền có chủ sở hữu nghiệp vụ khác nhau.
- Hệ thống chuyên ngành đã đáp ứng tốt và khó thay thế.
- Tổ chức chấp nhận nhiều SoR nhưng có quản trị liên miền chặt.

**Điểm cần lưu ý:**
- Cần data catalog, lineage, mapping và người chịu trách nhiệm rõ.
- Phải giải quyết xung đột khi dữ liệu đi qua nhiều hệ thống.
- Chất lượng dữ liệu không tự cải thiện chỉ nhờ có giao diện tích hợp.
- Cần kiểm soát thay đổi schema và phiên bản hợp đồng.

### 7.3. Mô hình kết hợp

Một số miền được quản trị tập trung (mã hàng, đối tác tập đoàn), trong khi các thuộc tính hoặc giao dịch chuyên biệt vẫn thuộc hệ thống nghiệp vụ (giá bán theo pháp nhân, tồn vật lý theo WMS, sổ cái theo ERP). Đây là mô hình thường gặp ở doanh nghiệp nhiều pháp nhân.

### 7.4. Sơ đồ tham chiếu

```mermaid
flowchart TB
    MDM["MDM / Dịch vụ dữ liệu chủ\nMã chuẩn, kiểm tra trùng, phê duyệt"]
    subgraph Domains["Các hệ thống nguồn chuẩn theo miền"]
        HR["HRM\nNhân viên và trạng thái làm việc"]
        CRM["CRM\nLead, hoạt động và quan hệ bán"]
        ERP["ERP\nTài chính, mua, bán, công nợ"]
        WMS["WMS\nTác nghiệp kho và vị trí"]
        IAM["IAM\nDanh tính và quyền đăng nhập"]
    end
    HUB["Integration / API / Event Platform\nMapping, routing, retry, audit"]
    BI["Data Warehouse / BI\nBáo cáo và phân tích"]
    MDM <--> HUB
    HR <--> HUB
    CRM <--> HUB
    ERP <--> HUB
    WMS <--> HUB
    IAM <--> HUB
    HUB --> BI
```

Sơ đồ chỉ thể hiện vai trò logic. Không nhất thiết mọi hệ thống đều kết nối trực tiếp với MDM; một số miền có thể quản trị trong ERP hoặc qua dịch vụ danh mục. Cần tránh biến integration hub thành nơi âm thầm giữ một bản dữ liệu chủ khác mà không có owner.

## 8. Quy tắc tạo, sửa, phê duyệt và phân phối dữ liệu

### 8.1. Vòng đời của một bản ghi dữ liệu chủ

Một quy trình chuẩn có thể gồm:

1. **Request:** người dùng gửi yêu cầu tạo mới/thay đổi với trường bắt buộc và lý do.
2. **Validation:** kiểm tra định dạng, trường bắt buộc, mã trùng, quan hệ và quy tắc nghiệp vụ.
3. **Review:** Data Steward hoặc bộ phận nghiệp vụ xác minh nguồn và chứng từ.
4. **Approval:** người có thẩm quyền phê duyệt thuộc tính nhạy cảm hoặc tác động tài chính.
5. **Create/Update:** hệ thống nguồn chuẩn tạo mã và ghi phiên bản chính thức.
6. **Publish:** phát sự kiện/bản cập nhật tới các hệ thống tiêu thụ.
7. **Acknowledge:** ghi nhận hệ thống đích đã nhận và áp dụng thành công hoặc trả lỗi.
8. **Monitor/Correct:** theo dõi bản sao, xử lý lỗi, đối soát và lưu lịch sử.

Không phải trường nào cũng cần nhiều cấp duyệt. Tên hiển thị có thể có quy trình đơn giản hơn tài khoản ngân hàng nhà cung cấp hoặc mã số thuế. Thiết kế theo **mức rủi ro của thuộc tính**.

### 8.2. Quyền ghi và quyền đọc

| Vai trò | Quyền điển hình | Giới hạn |
| --- | --- | --- |
| Data Owner | Quyết định chính sách và chất lượng miền | Không nhất thiết thao tác trực tiếp trên hệ thống |
| Data Steward | Xác minh, chuẩn hóa, xử lý trùng và quản trị thay đổi | Theo phạm vi miền/pháp nhân được giao |
| Requester | Đề nghị tạo/sửa dữ liệu | Không tự phê duyệt yêu cầu của mình nếu cần độc lập |
| Approver | Phê duyệt thay đổi theo thẩm quyền | Không vượt hạn mức/phạm vi |
| System Admin | Cấu hình kỹ thuật và vận hành | Không mặc nhiên được quyết định giá trị nghiệp vụ |
| Consumer System | Đọc/nhận bản sao, dùng cho giao dịch | Không tự ghi đè trường do nguồn chuẩn sở hữu |
| Auditor/Control | Đọc lịch sử, bằng chứng và nhật ký | Quyền xem theo chính sách bảo mật |

Phân quyền nên theo cả **hành động** (view/create/update/approve/publish) và **phạm vi** (pháp nhân, vùng, kho, nhóm hàng). Người quản trị kỹ thuật có quyền truy cập database không vì thế có thẩm quyền thay đổi thông tin pháp lý hoặc tài khoản thanh toán của đối tác.

## 9. Đồng bộ dữ liệu và quy tắc xử lý xung đột

### 9.1. Mô hình đồng bộ

| Mô hình | Cách hoạt động | Phù hợp khi | Rủi ro |
| --- | --- | --- | --- |
| **One-way publish** | Nguồn chuẩn phát bản cập nhật tới các consumer | Thuộc tính có một chủ sở hữu rõ | Consumer có thể giữ bản cũ nếu lỗi đồng bộ |
| **Request/approval** | Consumer gửi yêu cầu, nguồn chuẩn xác minh và cập nhật | Người dùng thường thao tác ở portal/CRM nhưng dữ liệu thuộc ERP/MDM | Có thể chậm nếu không theo dõi yêu cầu |
| **Synchronous API** | Hệ thống gọi API để kiểm tra/cập nhật tức thời | Cần xác nhận ngay, ví dụ kiểm tra trạng thái tín dụng | Phụ thuộc tính sẵn sàng và độ trễ của nguồn |
| **Event-driven** | Nguồn phát sự kiện, consumer nhận bất đồng bộ | Nhiều consumer và cần tách rời hệ thống | Cần idempotency, retry, thứ tự sự kiện và monitoring |
| **Batch/file** | Trao đổi theo lịch, có kiểm soát | Khối lượng lớn hoặc hệ thống cũ hạn chế API | Dữ liệu có độ trễ, cần quản lý file và đối soát |

Chọn mô hình theo **tính chất nghiệp vụ**, không theo xu hướng công nghệ. Ví dụ thay đổi tên hiển thị có thể đồng bộ theo lô; trạng thái khóa thanh toán nhà cung cấp có thể cần lan truyền nhanh và có xác nhận.

### 9.2. Khi hai hệ thống cùng thay đổi một trường

Cần có quy tắc trước khi xảy ra xung đột:

- **Single-writer:** chỉ hệ thống nguồn chuẩn được ghi trường đó; hệ thống khác gửi yêu cầu thay đổi.
- **Owner-by-attribute:** mỗi nhóm thuộc tính có owner riêng; một bản ghi có thể có nhiều nguồn chuẩn theo trường.
- **Approval-based merge:** thay đổi từ consumer được đưa vào hàng đợi xác minh, không tự ghi đè.
- **Version/sequence control:** cập nhật có version, timestamp, sequence hoặc ETag để phát hiện bản cũ.
- **Conflict queue:** trường hợp hai thay đổi hợp lệ nhưng mâu thuẫn được chuyển cho Data Steward/Owner.

Không nên dùng quy tắc “bản cập nhật đến sau thắng” cho mọi dữ liệu. Timestamp của hai hệ thống có thể lệch múi giờ hoặc đồng hồ; một thay đổi mới hơn về thời gian chưa chắc có thẩm quyền hơn. Với dữ liệu ngân hàng, pháp lý, thuế, hạn mức hoặc quyền truy cập, phải có xác minh và phê duyệt thích hợp.

### 9.3. Xóa dữ liệu và ngừng hiệu lực

Trong hệ thống ERP, xóa vật lý có thể làm mất dấu vết giao dịch. Thông thường cần phân biệt:

- **Deactivate/Block:** không cho dùng cho giao dịch mới nhưng giữ lịch sử.
- **End-date:** kết thúc hiệu lực từ ngày xác định.
- **Merge:** gộp bản ghi trùng sau khi xác minh, giữ alias và lịch sử tham chiếu.
- **Delete:** chỉ khi được phép theo chính sách lưu trữ, quyền riêng tư và không làm mất chứng từ cần giữ.

Ví dụ, nhà cung cấp ngừng hoạt động có thể bị khóa mua mới và thanh toán tùy trường hợp, nhưng các hóa đơn, khoản phải trả và lịch sử kiểm toán vẫn phải truy xuất được.

## 10. Quản lý mã chuẩn và ánh xạ giữa hệ thống

### 10.1. Canonical ID và ID nội bộ

Một đối tượng có thể mang mã khác nhau trong mỗi ứng dụng. Nên có mã chuẩn (*canonical ID*) hoặc bảng mapping được quản trị để liên kết:

| Canonical ID | Miền | Hệ thống | ID nội bộ | Trạng thái mapping |
| --- | --- | --- | --- | --- |
| CUST-00081 | Customer | CRM | CRM-812 | Active |
| CUST-00081 | Customer | ERP TM01 | AR-0081 | Active |
| CUST-00081 | Customer | Portal | P-901 | Active |
| ITEM-00008 | Product | PIM | SKU-008 | Active |
| ITEM-00008 | Product | ERP | MAT-008 | Active |
| ITEM-00008 | Product | WMS | ITM-008 | Active |

Bảng là ví dụ giả định. Cần thêm pháp nhân/phạm vi, ngày hiệu lực, phiên bản, nguồn tạo, người xác nhận và lý do mapping. Không dùng mã nội bộ tự tăng làm khóa liên hệ giữa các môi trường.

### 10.2. Quy tắc matching và chống trùng

Có thể dùng các trường như mã số thuế, số đăng ký, tên pháp lý, địa chỉ, tài khoản thanh toán đã xác minh hoặc mã tập đoàn để phát hiện bản ghi nghi trùng. Tuy nhiên, không nên tự động gộp chỉ dựa trên tên gần giống hoặc địa chỉ giống nhau.

Một quy trình matching tốt có:

1. Quy tắc exact match cho mã định danh có thẩm quyền.
2. Quy tắc fuzzy match để đưa ứng viên trùng vào danh sách xem xét.
3. Data Steward xác minh trường hợp không chắc chắn.
4. Quyết định merge/keep separate được ghi lý do và người duyệt.
5. Các hệ thống consumer nhận thông tin mapping/alias mới.
6. Giao dịch lịch sử vẫn truy được mã cũ và bản ghi gốc.

### 10.3. Đơn vị tính và quy đổi là dữ liệu có tác động giao dịch

Ví dụ một hàng được mua theo thùng, lưu kho theo chiếc và bán theo hộp. Nếu quy đổi không nhất quán, tồn kho và giá trị sẽ sai. Đơn vị chuẩn và hệ số quy đổi cần có owner, ngày hiệu lực, độ chính xác và kiểm thử. Một hệ thống tiêu thụ không tự đổi hệ số khi nguồn chuẩn chưa phê duyệt.

## 11. Ví dụ xuyên suốt: đơn hàng mua, nhận kho và công nợ

*Tình huống giả định:* công ty TM01 mua 100 chiếc hàng HH-08 từ nhà cung cấp NCC-08, giá 100.000 VND/chiếc. Đơn hàng được lập trên ERP; kho dùng WMS để ghi nhận nhận hàng; kế toán AP dùng ERP để đối chiếu hóa đơn.

### 11.1. Phân định nguồn chuẩn theo miền

| Dữ liệu | Nguồn chuẩn | Hệ thống khác | Lý do |
| --- | --- | --- | --- |
| Pháp nhân TM01 | ERP/Organization Master được chỉ định | WMS, BI, CRM | Cần cùng mã pháp nhân trên chứng từ và sổ |
| HH-08 và đơn vị chiếc | MDM hoặc ERP Product Master được chỉ định | WMS, mua hàng, BI | Cùng mã và quy đổi |
| NCC-08 và thông tin pháp lý | Supplier Master trong ERP/MDM | Portal, WMS (nếu cần), BI | Kiểm soát đối tác và công nợ |
| PO-08 | ERP Procurement | WMS nhận thông tin đơn cần nhận | ERP sở hữu cam kết mua |
| Phiếu nhận GR-08 | WMS sở hữu sự kiện kiểm đếm vật lý; ERP nhận và ghi nhận nghiệp vụ/kế toán theo thiết kế | ERP, AP | WMS ghi thực nhận, ERP cập nhật tồn/sổ theo cơ chế |
| Hóa đơn IV-08 | ERP/AP sau tiếp nhận và xác minh | BI, hệ thống hóa đơn | ERP chịu trách nhiệm công nợ và ghi sổ |
| Số lượng tồn vị trí | WMS | ERP, BI | WMS theo dõi tác nghiệp chi tiết |
| Giá trị tồn và bút toán | ERP/Inventory Accounting + GL | BI | ERP chịu trách nhiệm giá trị kế toán |

Nếu ERP trực tiếp quản lý kho thay cho WMS, nguồn chuẩn của số lượng vật lý có thể chính là ERP. Bảng cần phản ánh kiến trúc đã chọn, không áp đặt WMS phải là master ở mọi doanh nghiệp.

### 11.2. Luồng dữ liệu và bàn giao

```mermaid
sequenceDiagram
    participant P as ERP Procurement
    participant W as WMS
    participant A as ERP AP/GL
    participant B as BI
    P->>P: Tạo và duyệt PO-08
    P->>W: Publish PO-08, HH-08, 100 chiếc
    W->>W: Kiểm đếm và nhận 60 + 40 chiếc
    W-->>P: GR-08 events, số lượng và vị trí
    P->>A: Cập nhật trạng thái nhận và dữ liệu đối chiếu
    A->>A: Đối chiếu PO–GR–IV
    A->>A: Ghi AP và bút toán hợp lệ
    P-->>B: PO và trạng thái
    W-->>B: Tồn vật lý
    A-->>B: Giá trị tồn và công nợ đã ghi sổ
```

### 11.3. Các nguyên tắc đối soát

- PO-08 có 100 chiếc; WMS nhận lần đầu 60 và lần sau 40; **tổng nhận = 100**.
- ERP không được ghi nhận một GR hai lần khi WMS gửi lại cùng sự kiện do timeout.
- AP chỉ ghi nhận hóa đơn theo quy tắc đối chiếu đã duyệt; hóa đơn 100 chiếc không được tự chấp nhận nếu mới nhận 60 và dung sai bằng 0.
- WMS có thể báo tồn vật lý 100; ERP cần ghi nhận đúng số lượng và giá trị theo chính sách định giá.
- BI phải hiển thị **nguồn và thời điểm cập nhật**; không so tồn vật lý thời điểm hiện tại với giá trị kế toán của kỳ đã khóa mà không chú thích.

Đây là ví dụ để giải thích trách nhiệm theo miền. Số liệu, thời điểm và phương pháp hạch toán cần được xác nhận khi triển khai thực tế.

## 12. Tích hợp: hợp đồng dữ liệu, lineage và vận hành

### 12.1. Data contract

Mỗi giao diện nên có một **hợp đồng dữ liệu** gồm:

- Tên miền, đối tượng và mục đích trao đổi.
- Hệ thống nguồn chuẩn, hệ thống phát và consumer.
- Schema, trường bắt buộc, kiểu dữ liệu, độ dài, đơn vị, tiền tệ và mã chuẩn.
- Quy tắc xác thực, điều kiện từ chối và mã lỗi.
- Chủ sở hữu schema và quy trình phê duyệt thay đổi.
- Version, ngày hiệu lực và chính sách tương thích ngược.
- SLA/độ trễ, tần suất, cơ chế retry, idempotency và acknowledgment.
- Quy tắc bảo mật, phân loại dữ liệu và thời hạn lưu.

### 12.2. Event và snapshot

Một số miền phù hợp với sự kiện thay đổi (*event*): nhà cung cấp bị khóa, PO được duyệt, phiếu nhận hoàn tất, nhân viên nghỉ việc. Một số consumer cần **snapshot** để khởi tạo hoặc đối soát toàn bộ danh mục. Cần phân biệt:

- Event là thay đổi xảy ra tại một thời điểm.
- Snapshot là trạng thái của dữ liệu tại một thời điểm cắt.
- Delta là phần thay đổi kể từ một mốc hoặc version.
- Replay là gửi lại sự kiện đã lưu; phải kiểm soát chống tác động lặp.

Nếu consumer mất kết nối trong một khoảng thời gian, cần có cách phát hiện sự kiện bị thiếu và đồng bộ lại bằng snapshot/delta có đối soát, không chỉ chờ sự kiện mới.

### 12.3. Data lineage

Data lineage trả lời dữ liệu đến từ đâu, qua biến đổi nào, ai chịu trách nhiệm và được dùng ở đâu. Ví dụ doanh thu trong BI có thể đi từ hóa đơn ERP, trừ credit note, chuyển đổi tiền tệ theo tỷ giá và gộp theo pháp nhân. Khi báo cáo khác sổ cái, nhóm cần biết:

- Nguồn giao dịch và trường gốc.
- Quy tắc lọc/biến đổi.
- Thời điểm dữ liệu được trích xuất.
- Phiên bản mapping và tỷ giá.
- Hệ thống đích và báo cáo sử dụng.
- Owner xác nhận định nghĩa chỉ số.

Không gọi BI là nguồn chuẩn của doanh thu kế toán chỉ vì người dùng thường xem số liệu ở dashboard. BI là nguồn phân tích; ERP/GL hoặc hệ thống kế toán được chỉ định mới chịu trách nhiệm bản ghi kế toán chính thức.

## 13. Di chuyển dữ liệu và cutover khi có nhiều nguồn chuẩn

Khi triển khai ERP mới, có thể thay đổi nguồn chuẩn cho một số miền. Việc chuyển đổi cần xác định **thời điểm bàn giao quyền sở hữu dữ liệu**, không chỉ thời điểm copy bản ghi.

### 13.1. Các câu hỏi migration

1. Hệ thống cũ nào đang sở hữu từng miền và từng thuộc tính?
2. Hệ thống mới sẽ trở thành nguồn chuẩn cho miền nào, từ ngày nào?
3. Bản ghi nào chuyển toàn bộ, bản ghi nào chỉ chuyển số dư mở, bản ghi nào lưu trữ để tra cứu?
4. Mã cũ có được giữ làm alias hoặc external reference?
5. Dữ liệu trùng giữa CRM/ERP/MDM sẽ matching, merge hay giữ riêng?
6. Các giao dịch đang mở tham chiếu mã nào trước và sau cutover?
7. Consumer chuyển endpoint và quyền ghi vào thời điểm nào?
8. Ai ký xác nhận chất lượng và số dư sau migration?

### 13.2. Quy trình chuyển quyền sở hữu

```mermaid
flowchart TD
    A[Kiểm kê nguồn dữ liệu và owner hiện tại] --> B[Chốt target owner và ngày hiệu lực]
    B --> C[Profile, làm sạch và matching]
    C --> D[Mapping mã và thuộc tính nguồn-đích]
    D --> E[Load thử và kiểm tra chất lượng]
    E --> F[Đối soát nghiệp vụ và kỹ thuật]
    F --> G{Owner phê duyệt?}
    G -->|Chưa| H[Sửa lỗi, chạy lại và ghi quyết định]
    H --> E
    G -->|Có| I[Freeze thay đổi theo runbook]
    I --> J[Load cuối và chuyển quyền ghi]
    J --> K[Chuyển tuyến consumer]
    K --> L[Đối soát sau cutover và giám sát]
```

Chuyển quyền ghi không nên diễn ra trước khi hệ thống mới tạo, lưu và phát được dữ liệu đúng. Trong khoảng chuyển đổi, cần xác định một hệ thống duy nhất được phép ghi cho từng thuộc tính để tránh **dual write** không kiểm soát.

### 13.3. Bảo toàn lịch sử và hiệu lực theo thời gian

Với dữ liệu có thay đổi theo thời gian, giữ tối thiểu:

- Giá trị hiện tại và ngày bắt đầu hiệu lực.
- Giá trị trước đó, ngày kết thúc hiệu lực (nếu cần).
- Nguồn thay đổi, người yêu cầu/phê duyệt và lý do.
- Mã bản ghi cũ, mã chuẩn và ID nội bộ mới.
- Thời điểm hệ thống nhận và áp dụng thay đổi.

Ví dụ, khách hàng chuyển địa chỉ xuất hóa đơn từ ngày 01/07. Hóa đơn tháng 6 phải giữ địa chỉ hợp lệ tại thời điểm phát sinh; không cập nhật hồi tố toàn bộ chứng từ cũ theo địa chỉ hiện tại. Có thể cần mô hình **valid time** (hiệu lực nghiệp vụ) và **transaction time** (thời điểm hệ thống ghi nhận).

## 14. Phân quyền, bảo mật và dữ liệu nhạy cảm

Phân định nguồn chuẩn không chỉ là quyết định kỹ thuật. Nó còn xác định ai có thể xem, sửa, phê duyệt hoặc phân phối dữ liệu.

| Loại dữ liệu | Kiểm soát cần xem xét |
| --- | --- |
| Thông tin pháp lý khách hàng/NCC | Xác minh, lịch sử thay đổi, giới hạn sửa, lưu chứng từ |
| Tài khoản ngân hàng | Quyền tối thiểu, xác minh độc lập, che một phần khi hiển thị, audit log |
| Giá mua/giá chuyển nhượng | Phân quyền theo pháp nhân/chức năng, hạn chế xuất dữ liệu |
| Dữ liệu nhân sự | Phạm vi HR, mục đích sử dụng, phân quyền và thời hạn lưu |
| Tồn kho và đơn hàng | Quyền theo kho/pháp nhân, phân tách tạo–duyệt–điều chỉnh |
| Số dư và bút toán | Quyền ghi sổ, khóa kỳ, phê duyệt và đối soát độc lập |
| Token/API credential | Quản lý secrets riêng, không lưu trong bảng dữ liệu nghiệp vụ hoặc log thường |

Không nhân bản dữ liệu nhạy cảm sang mọi consumer nếu consumer không cần. Dữ liệu tối thiểu cần dùng có thể được truyền thay vì toàn bộ hồ sơ. Ví dụ WMS cần mã nhà cung cấp và điều kiện nhận hàng nhưng không nhất thiết cần toàn bộ tài khoản ngân hàng NCC.

Khi nhân viên nghỉ việc, HRM có thể phát sự kiện thay đổi trạng thái; IAM khóa tài khoản đăng nhập; ERP có thể cần chuyển người duyệt hoặc người quản lý chứng từ. Cần định nghĩa **trình tự, SLA và hành động bù** nếu một hệ thống không nhận được sự kiện, tránh quyền truy cập tồn tại sau khi người dùng không còn được phép.

## 15. Chỉ số quản trị chất lượng nguồn chuẩn

Một ma trận nguồn chuẩn chỉ có giá trị khi được vận hành và đo lường.

| Chỉ số | Cách tính/định nghĩa | Ý nghĩa |
| --- | --- | --- |
| Tỷ lệ bản ghi đầy đủ | Bản ghi có đủ trường bắt buộc / tổng bản ghi trong phạm vi | Chất lượng dữ liệu chủ |
| Tỷ lệ bản ghi nghi trùng | Bản ghi bị gắn cờ trùng / tổng bản ghi | Rủi ro nhiều nguồn cùng tạo |
| Tỷ lệ cập nhật đồng bộ thành công | Sự kiện consumer xác nhận áp dụng / tổng sự kiện cần phân phối | Độ tin cậy tích hợp |
| Độ trễ đồng bộ | Thời điểm consumer áp dụng − thời điểm nguồn phát | Tính kịp thời |
| Số xung đột chưa xử lý | Yêu cầu thay đổi mâu thuẫn còn mở | Khối lượng quản trị |
| Tuổi xung đột | Thời gian từ khi phát hiện đến khi đóng | Khả năng xử lý |
| Tỷ lệ mapping hợp lệ | Mã chuẩn có mapping được xác minh / tổng mã cần mapping | Mức sẵn sàng migration |
| Sai lệch đối soát | Số bản ghi/số dư không khớp giữa SoR và consumer | Rủi ro vận hành và báo cáo |
| Tỷ lệ thay đổi có phê duyệt | Thay đổi thuộc diện duyệt có bằng chứng / tổng thay đổi cần duyệt | Mức tuân thủ quy trình |

Đặt mục tiêu theo mức rủi ro và năng lực thực tế. Không nên đặt SLA đồng bộ tức thời cho mọi miền nếu nghiệp vụ chỉ cần cập nhật theo lô; ngược lại, trạng thái khóa thanh toán hoặc quyền truy cập có thể cần lan truyền nhanh hơn và có cơ chế xác nhận.

## 16. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Gọi ERP là nguồn chuẩn cho mọi dữ liệu | ERP bị ép quản lý miền chuyên ngành không phù hợp | Phân miền, phân thuộc tính và owner |
| Cho phép mọi hệ thống sửa cùng một trường | Ghi đè lẫn nhau, không biết giá trị đúng | Single-writer hoặc approval-based update |
| Dùng “last write wins” cho dữ liệu pháp lý/tài chính | Bản cập nhật không có thẩm quyền có thể thắng | Xác minh, phê duyệt và version control |
| Dùng tên hiển thị làm khóa liên kết | Ghép nhầm đối tác/hàng hóa | Canonical ID, mapping và matching có kiểm soát |
| Dùng BI làm nơi sửa dữ liệu nguồn | Báo cáo không thể truy ngược giao dịch | Sửa tại SoR rồi phân phối lại |
| Tạo bản sao nhưng không có owner | Bản sao cũ, lỗi không ai xử lý | Gắn owner, SLA, lineage và reconciliation |
| Dual write không kiểm soát | Một giao dịch ghi hai nơi với kết quả khác | Chọn một nguồn ghi, event/outbox và đối soát |
| Chỉ chuyển danh mục, bỏ giao dịch mở | Đứt liên kết chứng từ và số dư | Migration trạng thái mở, mã tham chiếu và owner |
| Không giữ lịch sử thay đổi | Không giải thích được báo cáo kỳ cũ | Versioning, valid time và audit trail |
| Tích hợp lỗi nhưng không có hàng đợi xử lý | Mất dữ liệu hoặc gửi lặp | Retry, dead-letter queue, cảnh báo và runbook |

## 17. Bộ hồ sơ kiến trúc cần bàn giao

Để quyết định nguồn chuẩn trở thành cấu hình và vận hành thực tế, dự án nên bàn giao:

1. **Data domain catalog:** danh sách miền, đối tượng, thuộc tính quan trọng, phạm vi và chủ sở hữu.
2. **System-of-record matrix:** nguồn chuẩn, hệ thống nhập, consumer, quyền ghi và ngày hiệu lực.
3. **Data ownership/RACI:** Data Owner, Steward, requester, approver, system admin và consumer owner.
4. **Canonical data model và mapping:** mã chuẩn, ID nội bộ, đơn vị, tiền tệ, quan hệ và quy tắc matching.
5. **Data flow/lineage diagram:** nguồn, biến đổi, giao diện, đích, báo cáo và nơi lưu lịch sử.
6. **Data contract/interface catalog:** schema, version, SLA, retry, idempotency, lỗi và bảo mật.
7. **Data quality rules:** đầy đủ, hợp lệ, duy nhất, nhất quán, kịp thời và quy trình xử lý sai lệch.
8. **Migration/cutover plan:** chủ sở hữu trước/sau, ngày chuyển quyền ghi, dữ liệu mở, đối soát và rollback.
9. **Role/SoD matrix:** quyền tạo/sửa/duyệt/phát hành, phạm vi pháp nhân và log.
10. **SIT/UAT và reconciliation evidence:** kịch bản tạo/sửa/trùng/lỗi đồng bộ, báo cáo đối chiếu và chữ ký xác nhận.

### 17.1. Mẫu ma trận nguồn chuẩn có thể tái sử dụng

```text
DOMAIN:
BUSINESS OBJECT / ATTRIBUTE:
BUSINESS PURPOSE:
AUTHORITATIVE SOURCE:
SYSTEM OF RECORD:
SYSTEM OF ENTRY:
DOWNSTREAM CONSUMERS:
DATA OWNER:
DATA STEWARD:
REQUESTER / APPROVER:
CANONICAL ID / INTERNAL ID MAPPING:
WRITE PERMISSION / READ PERMISSION:
VALIDATION AND DUPLICATE RULES:
SYNC PATTERN / SLA:
VERSION / EFFECTIVE DATE:
CONFLICT RESOLUTION:
AUDIT / LINEAGE:
MIGRATION OWNER AND CUTOVER DATE:
RECONCILIATION / ACCEPTANCE EVIDENCE:
OPEN DECISIONS / RISKS:
```

Mỗi dòng cần được phê duyệt bởi chủ dữ liệu và kiến trúc sư giải pháp. Nếu một miền có nhiều SoR theo pháp nhân, phải tạo các dòng riêng và mô tả quan hệ tập đoàn; không điền một tên ứng dụng chung rồi coi là đã giải quyết.

## 18. Bài tập thực hành

### Đề bài

Một doanh nghiệp triển khai ERP mới, hiện đang dùng các hệ thống:

- **CRM:** quản lý khách hàng tiềm năng, liên hệ và hoạt động bán.
- **ERP cũ:** quản lý nhà cung cấp, PO, hóa đơn, công nợ và sổ cái.
- **WMS:** quản lý tồn theo kho/vị trí và phiếu nhận/xuất.
- **HRM:** quản lý nhân viên, phòng ban và trạng thái làm việc.
- **IAM:** quản lý tài khoản đăng nhập và nhóm quyền.
- **BI:** tổng hợp doanh thu, tồn kho và công nợ từ nhiều hệ thống.

Trong ERP mới, dự án muốn quản lý tài chính, mua hàng, bán hàng và công nợ. WMS, CRM, HRM, IAM và BI vẫn tiếp tục hoạt động. Các tình huống sau đã được xác định:

1. Sales thay đổi địa chỉ giao hàng của khách trên CRM.
2. Kế toán thay đổi hạn mức tín dụng của khách trong ERP.
3. HR cập nhật trạng thái nhân viên nghỉ việc trên HRM.
4. WMS nhận 60 chiếc hàng, nhưng thông điệp cập nhật tồn sang ERP mới bị gửi lại sau timeout.
5. Nhà cung cấp gửi yêu cầu thay đổi tài khoản ngân hàng qua portal; tài khoản mới chưa được xác minh.
6. BI hiển thị tồn vật lý theo WMS và giá trị tồn kế toán theo ERP, có thể cập nhật ở hai thời điểm khác nhau.

**Yêu cầu:**

1. Lập ma trận nguồn chuẩn cho ít nhất sáu miền/thuộc tính liên quan; chỉ rõ SoR, system of entry, consumer và Data Owner.
2. Xác định trường nào CRM được phép cập nhật, trường nào phải gửi yêu cầu sang ERP; giải thích vì sao địa chỉ giao hàng và địa chỉ xuất hóa đơn cần phân biệt.
3. Thiết kế luồng HRM → IAM/ERP khi nhân viên nghỉ việc, có thời gian hiệu lực, xử lý lỗi và kiểm tra quyền còn sót.
4. Đề xuất cách chống trùng cho thông điệp WMS gửi lại; nêu mã định danh và bằng chứng đối soát cần có.
5. Thiết kế quy trình xác minh tài khoản ngân hàng nhà cung cấp, nêu người yêu cầu, người xác minh, người phê duyệt và thời điểm consumer nhận thay đổi.
6. Giải thích cách BI trình bày hai chỉ tiêu tồn vật lý và giá trị tồn kế toán khi dữ liệu lệch thời điểm, không tự chọn một số làm nguồn chuẩn cho cả hai.
7. Đưa ra ít nhất bốn test case SIT/UAT và ba chỉ số vận hành cho kiến trúc nguồn chuẩn.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**1. Ma trận:** CRM có thể sở hữu lead/hoạt động bán và system of entry của địa chỉ giao hàng; ERP sở hữu hạn mức tín dụng, hóa đơn và công nợ; HRM sở hữu trạng thái nhân viên; IAM sở hữu tài khoản/nhóm quyền; WMS sở hữu sự kiện thao tác kho và tồn vị trí; ERP sở hữu giá trị tồn kế toán/GL; portal tiếp nhận đề nghị đổi ngân hàng nhưng ERP/MDM giữ thông tin đã xác minh; BI là consumer/analytical store.

**2. Địa chỉ:** CRM có thể cho Sales đề nghị hoặc thay đổi địa chỉ giao hàng theo quyền, đồng bộ sang ERP/OMS/WMS sau xác thực. Địa chỉ xuất hóa đơn thuộc quy trình pháp lý/kế toán của ERP hoặc MDM được chỉ định; không tự đổi theo địa chỉ giao hàng.

**3. Nhân viên nghỉ việc:** HRM phát sự kiện có employee ID, trạng thái và ngày hiệu lực; IAM khóa tài khoản đúng thời điểm; ERP thu hồi workflow/ủy quyền hoặc chuyển chứng từ đang chờ; các consumer xác nhận áp dụng. Có retry, cảnh báo và báo cáo quyền còn hiệu lực; không xóa lịch sử giao dịch.

**4. WMS:** dùng event ID duy nhất và reference phiếu nhận; consumer lưu trạng thái đã xử lý, cùng event gửi lại trả kết quả cũ thay vì tăng tồn lần nữa. Đối chiếu số lượng, kho/vị trí, lô, timestamp nghiệp vụ và timestamp nhận; nếu có hai event ID nhưng cùng chứng từ nguồn thì đưa vào kiểm tra trùng nghiệp vụ.

**5. Tài khoản NCC:** portal chỉ nhận yêu cầu; Data Steward/AP xác minh qua đầu mối đã đăng ký; approver độc lập phê duyệt; nguồn chuẩn cập nhật phiên bản và phát sự kiện; ERP/AP, cổng thanh toán và consumer nhận acknowledgment. Không dùng tài khoản mới trước khi xác minh xong.

**6. BI:** hiển thị “tồn vật lý theo WMS tại thời điểm X” và “giá trị tồn kế toán theo ERP tại thời điểm Y”, kèm độ trễ/last refresh và quy tắc đối soát. Không gộp thành một chỉ tiêu không rõ thời điểm.

**7. Test:** cập nhật địa chỉ giao hàng không đổi địa chỉ hóa đơn; sự kiện nhân viên nghỉ việc khóa quyền đúng ngày; gửi lại event WMS không tăng tồn hai lần; tài khoản ngân hàng chưa duyệt không được dùng thanh toán; consumer lỗi đồng bộ có retry/cảnh báo; BI hiển thị nguồn và thời điểm dữ liệu. Chỉ số có thể là tỷ lệ sync thành công, độ trễ đồng bộ và số xung đột dữ liệu chưa xử lý.

</details>

## 19. Checklist phê duyệt phân định hệ thống nguồn chuẩn

- [ ] Đã chia dữ liệu theo miền, đối tượng và thuộc tính; không chỉ gán một hệ thống làm master cho toàn doanh nghiệp.
- [ ] Mỗi miền/thuộc tính có Authoritative Source và System of Record được xác định.
- [ ] System of Entry, consumer và bản sao phân tích được phân biệt rõ.
- [ ] Có Data Owner, Data Steward, người yêu cầu và người phê duyệt.
- [ ] Mã chuẩn, ID nội bộ, matching, alias và quy tắc chống trùng được thống nhất.
- [ ] Quyền ghi và quyền đọc được kiểm soát theo hành động, pháp nhân và phạm vi dữ liệu.
- [ ] Có quy trình tạo/sửa/ngừng hiệu lực, lịch sử và ngày hiệu lực.
- [ ] Mô hình đồng bộ có SLA, version, acknowledgment, retry, idempotency và giám sát.
- [ ] Có quy tắc xử lý xung đột; không dùng last-write-wins cho dữ liệu nhạy cảm nếu chưa được phê duyệt.
- [ ] Có data contract, data lineage và quy trình thay đổi schema/mapping.
- [ ] Kế hoạch migration xác định thời điểm chuyển quyền ghi, dữ liệu mở và phương án đối soát.
- [ ] SIT/UAT kiểm thử cập nhật, trùng, lỗi, chậm, quyền và tình huống consumer mất kết nối.
- [ ] BI thể hiện đúng nguồn, định nghĩa, thời điểm và độ trễ dữ liệu.
- [ ] Chủ dữ liệu và kiến trúc sư đã phê duyệt ma trận nguồn chuẩn; các ngoại lệ còn mở có owner và hạn xử lý.

**Điểm cần ghi nhớ:** kiến trúc ERP đáng tin cậy không được xây bằng cách tuyên bố một ứng dụng là nguồn chuẩn cho tất cả. Cần xác định **miền dữ liệu nào, thuộc tính nào, ai có thẩm quyền và hệ thống nào lưu bản ghi chính thức**; sau đó quy định cách tạo, phê duyệt, phân phối, đối soát và xử lý xung đột. Khi các quyết định này được ghi thành ma trận nguồn chuẩn, hợp đồng dữ liệu, quyền và kịch bản kiểm thử, doanh nghiệp có nền tảng vững chắc cho tích hợp, phân quyền, di chuyển dữ liệu và vận hành ERP nhiều hệ thống.

