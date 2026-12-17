# Sơ đồ ERP, hệ thống vệ tinh và các luồng dữ liệu

## 1. Mục tiêu của sơ đồ kiến trúc giải pháp

Trong dự án **ERP_IMPLEMENTATION**, ERP hiếm khi hoạt động độc lập. Hệ thống thường phải trao đổi dữ liệu với WMS quản lý kho, MES quản lý sản xuất, CRM quản lý khách hàng, POS hoặc thương mại điện tử, phần mềm nhân sự, ngân hàng, dịch vụ hóa đơn điện tử, nền tảng báo cáo và các ứng dụng hiện hữu. Nếu chỉ vẽ các module ERP mà không thể hiện hệ thống vệ tinh và luồng dữ liệu, nhóm dự án khó xác định ranh giới trách nhiệm, điểm tích hợp, nguồn dữ liệu chuẩn, rủi ro chuyển đổi và chi phí vận hành.

**Sơ đồ kiến trúc giải pháp** mô tả các thành phần hệ thống và quan hệ giữa chúng ở mức đủ để các bên thống nhất cách giải quyết bài toán nghiệp vụ. Sơ đồ cần giúp trả lời:

- ERP quản lý những năng lực nghiệp vụ nào, thành phần nào nằm ngoài ERP?
- Hệ thống nào sở hữu dữ liệu hoặc trạng thái nghiệp vụ nào?
- Dữ liệu đi từ đâu đến đâu, theo sự kiện nào, tần suất nào và qua cơ chế nào?
- Ai chịu trách nhiệm giao diện, mapping, lỗi, bảo mật, giám sát và đối soát?
- Kiến trúc đáp ứng yêu cầu về hiệu năng, sẵn sàng, phục hồi, phân quyền và mở rộng ra sao?
- Những thành phần nào được triển khai ở từng wave, và giao dịch xuyên wave được xử lý thế nào?

Bài học thuộc chương **Kiến trúc giải pháp**, trong phạm vi lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành. Nội dung tập trung vào sơ đồ hệ thống, ranh giới miền nghiệp vụ, tích hợp, dữ liệu, bảo mật và vận hành; đây là nền tảng để lập interface inventory, fit-gap, thiết kế chi tiết, migration plan, SIT/UAT, cutover và runbook.

Sau bài học, người học có thể:

1. Phân biệt sơ đồ bối cảnh, sơ đồ container/hệ thống, sơ đồ thành phần và sơ đồ luồng dữ liệu.
2. Xác định ERP core, hệ thống vệ tinh, nền tảng tích hợp và nền tảng dữ liệu.
3. Vẽ luồng dữ liệu có nguồn, đích, trigger, khóa định danh, giao thức, trạng thái và kiểm soát.
4. Chỉ định system of record theo từng miền dữ liệu và trạng thái nghiệp vụ.
5. Đánh giá các kiểu tích hợp API, sự kiện, batch/file và các yêu cầu vận hành đi kèm.
6. Chuyển sơ đồ thành danh mục tích hợp, quyết định kiến trúc, test case và tiêu chí nghiệm thu.

**Nguyên tắc:** Một đường nối trên sơ đồ phải thể hiện một quan hệ có ý nghĩa. Cần biết dữ liệu gì được trao đổi, vì sao, lúc nào, ai sở hữu và làm thế nào để xác nhận kết quả.

## 2. Phân biệt các loại sơ đồ kiến trúc

Không có một sơ đồ duy nhất thể hiện tốt mọi góc nhìn. Dùng nhiều sơ đồ có phạm vi rõ, liên kết với nhau bằng cùng tên hệ thống, mã giao diện và miền dữ liệu.

| Loại sơ đồ | Câu hỏi trả lời | Thành phần thường thể hiện | Đối tượng sử dụng |
| --- | --- | --- | --- |
| **Business context** | Ai tương tác với giải pháp và vì mục tiêu nào? | Doanh nghiệp, người dùng, đối tác, hệ thống ngoài | Sponsor, process owner, kiến trúc sư |
| **System context** | ERP và các hệ thống liên quan nằm ở đâu? | ERP, vệ tinh, bên thứ ba, actor, ranh giới tin cậy | Nghiệp vụ, IT, vendor |
| **Container/system landscape** | Các ứng dụng, dịch vụ và kho dữ liệu chính là gì? | ERP modules, WMS, API gateway, integration platform, database, BI | Solution architect, IT lead |
| **Component** | Một hệ thống được cấu tạo bởi các thành phần nào? | Service, module, adapter, queue, interface | Đội kỹ thuật và tích hợp |
| **Data flow / sequence** | Một giao dịch đi qua các hệ thống theo thứ tự nào? | Trigger, message, phản hồi, trạng thái, lỗi | BA, integration team, QA |
| **Deployment / infrastructure** | Thành phần chạy ở đâu và kết nối bằng hạ tầng nào? | Cloud/on-prem, network zone, node, region, backup, DR | Hạ tầng, an ninh, vận hành |
| **Data lineage** | Dữ liệu được tạo, biến đổi, lưu và dùng ở đâu? | Nguồn, mapping, dữ liệu đích, báo cáo, bút toán | Data owner, Finance, BI, kiểm toán |

Một sơ đồ context không cần mô tả chi tiết từng bảng dữ liệu. Ngược lại, sơ đồ sequence không thay thế sơ đồ deployment. Tránh nhồi mọi thông tin vào một hình khiến người xem không thể nhận diện ranh giới, hướng dữ liệu và trách nhiệm.

### 2.1. Quy ước ký hiệu trước khi vẽ

Thống nhất cách thể hiện:

- **Hộp hệ thống:** Một ứng dụng hoặc dịch vụ có ranh giới quản trị riêng.
- **Nhóm module:** Năng lực nghiệp vụ bên trong ERP, không mặc nhiên là một ứng dụng độc lập.
- **Kho dữ liệu:** Database, data warehouse, lakehouse hoặc kho tệp; ghi rõ mục đích nếu quan trọng.
- **Mũi tên một chiều:** Hướng trao đổi dữ liệu hoặc sự kiện.
- **Mũi tên hai chiều:** Chỉ dùng khi có hai luồng độc lập hoặc trao đổi qua lại; ghi rõ chiều nào mang dữ liệu gì.
- **Đường biên:** Phân biệt doanh nghiệp, cloud/on-prem, vùng mạng hoặc bên thứ ba.
- **Mã giao diện:** Ví dụ IF-ERP-WMS-001 để liên kết sơ đồ với interface register và test case.

Ghi chú bên cạnh mũi tên tối thiểu nên có **dữ liệu/đối tượng, trigger hoặc tần suất, kiểu tích hợp và trạng thái phản hồi**. Không dùng màu làm tín hiệu duy nhất; sơ đồ cần đọc được khi in đen trắng.

## 3. Bắt đầu từ năng lực và quy trình nghiệp vụ

Kiến trúc không nên được vẽ bằng cách liệt kê các sản phẩm mà vendor đang bán. Trước tiên cần xác định **năng lực nghiệp vụ và quy trình đầu cuối** doanh nghiệp cần hỗ trợ.

Ví dụ một doanh nghiệp phân phối:

| Năng lực | Quy trình liên quan | Hệ thống có thể tham gia |
| --- | --- | --- |
| Quản lý khách hàng và cơ hội | Lead-to-Order | CRM, ERP Sales |
| Tiếp nhận và xử lý đơn bán | Order-to-Cash (O2C) | E-commerce/POS, ERP Sales, WMS |
| Lập kế hoạch và thực hiện mua | Procure-to-Pay (P2P) | ERP Purchasing, WMS, AP, ngân hàng |
| Quản lý tồn kho | Inventory Management | WMS, ERP Inventory, MES nếu có |
| Sản xuất | Plan-to-Produce | ERP Planning, MES, QMS |
| Kế toán và báo cáo tài chính | Record-to-Report (R2R) | ERP Finance, ngân hàng, BI |
| Nhân sự và tiền lương | Hire-to-Retire / Payroll | HRIS, ERP Finance, ngân hàng |

**Một quy trình có thể trải qua nhiều hệ thống; một hệ thống có thể hỗ trợ nhiều quy trình.** Vì vậy, cần liên kết bản đồ quy trình với system landscape thay vì coi tên module là ranh giới nghiệp vụ.

### 3.1. Xác định phạm vi kiến trúc

Mỗi sơ đồ cần có:

1. **Tên và mã sơ đồ:** Ví dụ ARC-CTX-001, ARC-DATA-002.
2. **Mục đích:** Quyết định hoặc câu hỏi cần được trả lời.
3. **Phạm vi:** Pháp nhân, quốc gia, nhà máy/kho, quy trình và wave.
4. **Mốc thời gian:** Hiện trạng, giai đoạn cùng tồn tại, kiến trúc đích hoặc một phiên bản chuyển tiếp.
5. **Người sở hữu:** Người phê duyệt nội dung nghiệp vụ, kỹ thuật và bảo mật.
6. **Giả định và giới hạn:** Thành phần chưa được chọn, tích hợp chưa được xác nhận, môi trường mô phỏng.
7. **Liên kết:** Requirement ID, interface ID, decision ID, data object và test case.

Sơ đồ hiện trạng (*as-is*), kiến trúc chuyển tiếp (*transition*) và kiến trúc đích (*to-be*) cần được phân biệt. Một hình vẽ không ghi mốc thời gian có thể khiến nhóm dự án nhầm rằng hệ thống vệ tinh sẽ được thay thế ngay ở wave đầu.

## 4. Nhận diện ERP core và hệ thống vệ tinh

ERP thường là nền tảng tích hợp các năng lực quản trị cốt lõi, nhưng ranh giới module và mức độ mở rộng tùy sản phẩm, phiên bản, license và thiết kế doanh nghiệp.

### 4.1. Các nhóm thành phần thường gặp

| Nhóm | Ví dụ năng lực/thành phần | Vai trò điển hình |
| --- | --- | --- |
| **ERP core** | Finance, Procurement, Sales, Inventory, Planning, Manufacturing, Project, Asset | Ghi nhận giao dịch quản trị và điều phối quy trình lõi |
| **WMS** | Quản lý vị trí, nhận/xuất, picking, packing, cycle count | Điều hành tác nghiệp kho chi tiết |
| **MES** | Lệnh sản xuất, công đoạn, máy, tiêu hao, sản lượng | Điều hành thực thi sản xuất |
| **CRM** | Khách hàng, cơ hội, hoạt động bán hàng, dịch vụ | Quản lý tương tác và pipeline khách hàng |
| **POS / E-commerce** | Đơn bán tại cửa hàng, web order, thanh toán, trả hàng | Kênh giao dịch với khách |
| **HRIS / Payroll** | Hồ sơ nhân sự, chấm công, lương, phúc lợi | Quản lý vòng đời nhân sự và tính lương |
| **PLM / QMS** | BOM kỹ thuật, thay đổi thiết kế, chất lượng | Quản lý sản phẩm và chất lượng chuyên sâu |
| **Tax / E-invoice** | Phát hành chứng từ điện tử, trạng thái cơ quan/dịch vụ | Kết nối quy trình chứng từ theo yêu cầu địa phương |
| **Banking / Payment** | Lệnh thanh toán, sao kê, trạng thái ngân hàng | Thực thi và xác nhận giao dịch tiền |
| **Identity / IAM** | SSO, MFA, provisioning, role governance | Quản lý danh tính và quyền truy cập |
| **Integration platform** | API gateway, iPaaS/ESB, message broker, adapter | Điều phối, biến đổi, định tuyến và giám sát tích hợp |
| **Data platform / BI** | DWH/lakehouse, ETL/ELT, semantic model, dashboard | Phân tích và báo cáo liên hệ thống |

Không mặc định mọi doanh nghiệp đều cần tất cả thành phần trên. Nếu ERP đã đáp ứng tốt một năng lực và không có yêu cầu chuyên sâu buộc tách riêng, thêm một vệ tinh sẽ làm tăng số giao diện, dữ liệu trùng và chi phí hỗ trợ.

### 4.2. Câu hỏi quyết định năng lực nằm ở ERP hay vệ tinh

- Quy trình có cần xử lý chuyên sâu hoặc thời gian thực mà ERP không đáp ứng phù hợp không?
- Năng lực hiện có đã được kiểm chứng trên phiên bản và license dự kiến chưa?
- Dữ liệu có thể được sở hữu rõ ràng nếu chức năng chia giữa hai hệ?
- Lợi ích nghiệp vụ có lớn hơn chi phí tích hợp, bản quyền, vận hành và nâng cấp?
- Đối tác có cam kết đầu ra, SLA và hỗ trợ xuyên hệ thống?
- Nếu thay ERP hoặc vệ tinh sau này, dữ liệu và giao diện có thể chuyển đổi được không?

Kết luận kiến trúc phải dựa trên yêu cầu và bằng chứng fit-gap, không chỉ dựa trên tên sản phẩm hoặc câu trả lời “có API”.

## 5. Sơ đồ bối cảnh hệ thống (system context)

Sơ đồ context thể hiện ERP trong môi trường doanh nghiệp, các actor và hệ thống ngoài tương tác với nó. Mục tiêu là giúp người đọc nhận biết **ranh giới trách nhiệm và các quan hệ chính**.

~~~mermaid
flowchart TB
    subgraph EXT["Người dùng và đối tác"]
        U["Nhân viên / quản lý"]
        SUP["Nhà cung cấp"]
        CUS["Khách hàng"]
        BANK["Ngân hàng"]
        TAX["Dịch vụ hóa đơn / thuế"]
    end
    subgraph ENT["Doanh nghiệp"]
        ERP["ERP core<br/>Finance · Procurement · Sales · Inventory"]
        CRM["CRM"]
        WMS["WMS"]
        MES["MES"]
        POS["POS / E-commerce"]
        IAM["Identity / IAM"]
        INT["Integration platform"]
        BI["Data platform / BI"]
    end
    U --> ERP
    U --> CRM
    SUP <--> INT
    CUS <--> POS
    BANK <--> INT
    TAX <--> INT
    CRM <--> INT
    POS <--> INT
    WMS <--> INT
    MES <--> INT
    IAM --> ERP
    IAM --> CRM
    IAM --> WMS
    ERP <--> INT
    INT --> BI
    ERP --> BI
~~~

Sơ đồ này cho thấy các nhóm thành phần có liên hệ, chưa mô tả chi tiết từng luồng hay giao thức. Khi dùng cho dự án thật, cần thay bằng tên hệ thống, owner, ranh giới tổ chức, các hệ hiện hữu và phạm vi wave đã xác nhận.

### 5.1. Cách đọc và rà soát sơ đồ context

- Actor nào khởi tạo giao dịch? Actor nào nhận kết quả hoặc báo cáo?
- Hệ thống nào được kết nối trực tiếp với ERP, hệ nào đi qua integration platform?
- Có kết nối nào vượt ranh giới doanh nghiệp hoặc chứa dữ liệu nhạy cảm?
- Hệ thống nào chỉ đọc dữ liệu, hệ nào có quyền gửi lệnh làm thay đổi giao dịch?
- Có ứng dụng nào đang bị bỏ sót dù quy trình phụ thuộc vào nó?

Không vẽ người dùng như một hệ thống tích hợp. Người dùng truy cập qua giao diện và cơ chế định danh; hệ thống bên ngoài trao đổi qua giao diện kỹ thuật có hợp đồng dữ liệu.

## 6. Sơ đồ container/system landscape

Ở mức tiếp theo, thể hiện các ứng dụng, module, dịch vụ và kho dữ liệu chính. Mỗi hộp cần có tên, vai trò, môi trường/owner nếu cần, và các kết nối được đánh mã.

~~~mermaid
flowchart LR
    subgraph CHANNELS["Kênh và nghiệp vụ chuyên biệt"]
        CRM["CRM"]
        POS["POS / E-commerce"]
        WMS["WMS"]
        MES["MES"]
        HR["HRIS / Payroll"]
    end
    subgraph CORE["ERP platform"]
        SALES["Sales"]
        PROC["Procurement"]
        INV["Inventory"]
        FIN["Finance / AP / AR / GL"]
        MFG["Planning / Manufacturing"]
        MDM["Master data / workflow"]
    end
    subgraph INTEG["Integration layer"]
        API["API gateway / adapters"]
        BUS["Message broker / event bus"]
        ETL["Batch / file / ETL"]
    end
    subgraph DATA["Analytics"]
        DWH["Data warehouse / lakehouse"]
        BI["BI / reporting"]
    end
    CRM <--> API
    POS <--> API
    WMS <--> API
    WMS <--> BUS
    MES <--> BUS
    HR <--> ETL
    API <--> SALES
    API <--> PROC
    API <--> FIN
    BUS <--> INV
    BUS <--> MFG
    ETL <--> FIN
    MDM --> API
    FIN --> DWH
    INV --> DWH
    PROC --> DWH
    ETL --> DWH
    DWH --> BI
~~~

Sơ đồ minh họa một phương án logical. Nó không khẳng định ERP bên trong được xây bằng microservices hay mọi module đều là dịch vụ riêng. Nhiều ERP là một ứng dụng tích hợp theo module; các kết nối nội bộ có thể không đi qua message broker hoặc API gateway.

### 6.1. Ranh giới và trách nhiệm từng thành phần

Mỗi thành phần nên có hồ sơ:

| Thuộc tính | Ví dụ nội dung |
| --- | --- |
| System ID | SYS-ERP-001 |
| Tên/loại | ERP cloud, WMS on-prem, CRM SaaS |
| Business owner | Finance, Supply Chain, Sales, HR |
| Technical owner | Nhóm ứng dụng hoặc nhà cung cấp |
| Data domains | PO, GR, customer, inventory, invoice |
| Environments | DEV, TEST, UAT, PROD; sandbox bên ngoài nếu có |
| Integration endpoints | API, queue, file location hoặc connector được duyệt |
| Criticality | Mức độ ảnh hưởng khi ngừng |
| Availability/support | SLA, giờ hỗ trợ, lịch bảo trì |
| Lifecycle | Đang dùng, chuyển tiếp, thay thế, sunset |

Đối với hệ thống SaaS hoặc bên thứ ba, cần ghi rõ trách nhiệm của nhà cung cấp, vùng dữ liệu, khả năng xuất dữ liệu, giới hạn API, lịch nâng cấp và cơ chế hỗ trợ. Không coi một dịch vụ bên ngoài là hộp đen không cần owner.

## 7. Xác định system of record theo miền dữ liệu

**System of record (SoR)** là hệ thống có thẩm quyền quản lý một đối tượng dữ liệu hoặc trạng thái nghiệp vụ đã xác định. Không nên gán một SoR chung cho mọi dữ liệu chỉ vì ERP là nền tảng trung tâm.

| Miền dữ liệu | SoR có thể là | Hệ nhận/tiêu thụ |
| --- | --- | --- |
| Supplier master | ERP hoặc MDM được chỉ định | WMS, Procurement, AP |
| Customer master | CRM/MDM hoặc ERP theo chính sách | ERP Sales, POS, E-commerce |
| Product/item master | ERP/PLM/MDM tùy thuộc vòng đời sản phẩm | WMS, MES, POS, BI |
| BOM/routing kỹ thuật | PLM hoặc ERP theo thiết kế | ERP Planning, MES |
| PO và điều kiện mua | ERP Procurement | WMS, AP, nhà cung cấp qua portal/EDI |
| GR và tồn kho tác nghiệp | WMS trước/sau cutover tùy wave | ERP Inventory, AP, BI |
| Production execution | MES nếu MES sở hữu trạng thái công đoạn | ERP Manufacturing, Quality |
| AP/AR/GL | ERP Finance | BI, ngân hàng, báo cáo quản trị |
| Payment execution status | Ngân hàng là nguồn xác nhận thực thi; ERP ghi nhận và đối soát | Treasury, AP/AR, BI |
| Identity và access | IAM/IdP được doanh nghiệp chỉ định | ERP, CRM, WMS, ứng dụng khác |

Một miền có thể có SoR theo **thuộc tính, pháp nhân, trạng thái hoặc giai đoạn rollout**. Ví dụ ERP quản lý PO, WMS quản lý trạng thái nhận hàng; ngân hàng xác nhận tiền đã chuyển, ERP ghi nhận việc phân bổ khoản thanh toán vào công nợ. Sơ đồ cần làm rõ ranh giới này.

### 7.1. Quy tắc tránh ghi hai nguồn

- Mỗi thuộc tính cần có owner và nguồn chuẩn hoặc quy tắc phân vùng rõ.
- Hệ nhận bản sao không được tự sửa thuộc tính do hệ nguồn sở hữu, trừ trường hợp ngoại lệ đã thiết kế.
- Nếu cho phép nhiều nơi tạo dữ liệu, phải có phạm vi sở hữu, khóa định danh và quy tắc hợp nhất.
- Thay đổi SoR phải có ngày hiệu lực, migration plan, cutover, phân quyền và đối soát.
- Báo cáo phải phân biệt bản sao với giao dịch gốc, tránh cộng hai lần.

## 8. Thiết kế luồng dữ liệu trên sơ đồ

Một mũi tên tích hợp phải trả lời được tối thiểu các câu hỏi:

| Thành phần của luồng | Nội dung cần ghi |
| --- | --- |
| Interface ID | Mã duy nhất, ví dụ IF-ERP-WMS-001 |
| Source / target | Hệ phát và hệ nhận |
| Business purpose | Lý do nghiệp vụ và bước quy trình liên quan |
| Data object | PO, GR, invoice, item master, payment status |
| Trigger | Sự kiện, lịch batch, yêu cầu người dùng hoặc mốc nghiệp vụ |
| Direction | Một chiều hay hai luồng riêng biệt |
| Pattern/protocol | API, event/message, file/batch, database view được kiểm soát |
| Payload/schema | Trường, kiểu, đơn vị, khóa, phiên bản |
| Timing/SLA | Real-time, near real-time, lịch batch, độ trễ cho phép |
| Acknowledgement | ACK kỹ thuật, trạng thái xử lý nghiệp vụ và cách tra cứu |
| Error/retry | Mã lỗi, retry, hàng đợi lỗi, owner, chống trùng |
| Security | Xác thực, quyền, mã hóa, phân loại dữ liệu |
| Reconciliation | Báo cáo, số lượng/giá trị/trạng thái, tần suất và ngưỡng |

### 8.1. Tránh mũi tên hai chiều không rõ nghĩa

Thay vì vẽ ERP ↔ WMS với nhãn “đồng bộ dữ liệu”, tách thành:

- **IF-001 ERP → WMS:** PO đã phát hành và các thay đổi được phép, có PO ID/line ID và phiên bản.
- **IF-002 WMS → ERP:** GR đã xác nhận, lượng nhận, kho, UOM, tham chiếu PO và event ID.
- **IF-003 WMS → ERP:** Tồn kho hoặc trạng thái kiểm kê nếu thuộc phạm vi và SoR đã được thống nhất.

Chiều dữ liệu, owner và quy tắc khác nhau cần có mã giao diện riêng. Cách này giúp lập test case, ước lượng chi phí và phân trách nhiệm rõ ràng.

## 9. Chọn kiểu tích hợp phù hợp

Không phải mọi dữ liệu đều cần API thời gian thực. Chọn pattern theo mục đích, khối lượng, độ trễ, độ tin cậy, khả năng hệ thống và mức độ cần phản hồi.

| Pattern | Khi phù hợp | Ưu điểm | Rủi ro/cần kiểm soát |
| --- | --- | --- | --- |
| **Synchronous API** | Cần phản hồi ngay để người dùng hoặc hệ thống quyết định bước tiếp | Phản hồi trực tiếp, hợp đồng rõ | Phụ thuộc khả dụng đầu nhận, timeout, latency và retry |
| **Asynchronous message/event** | Giao dịch cần xử lý tách rời, có thể chờ, cần giảm phụ thuộc thời gian chạy | Chịu được độ trễ, hàng đợi, scale consumer | Thứ tự, duplicate, eventual consistency và giám sát backlog |
| **Batch/file** | Khối lượng lớn, lịch định kỳ hoặc hệ cũ chỉ hỗ trợ file | Đơn giản với hệ thống cũ, phù hợp tổng hợp | Trễ dữ liệu, file thiếu/trùng, xử lý lại và bảo mật file |
| **Managed connector/iPaaS/ESB** | Có nhiều ứng dụng, mapping và routing cần quản trị tập trung | Tái sử dụng adapter, logging, orchestration | License, giới hạn nền tảng, lock-in và kỹ năng vận hành |
| **CDC (Change Data Capture)** | Cần phát hiện thay đổi dữ liệu từ nguồn có hỗ trợ và được phép | Có thể giảm độ trễ đồng bộ | Phụ thuộc cấu trúc DB, transaction semantics và hỗ trợ của vendor |
| **Manual controlled import** | Chuyển đổi nhỏ hoặc ngoại lệ có phê duyệt | Có thể dùng khi chưa có tích hợp | Rủi ro thao tác, cần kiểm soát file, quyền và đối soát |

### 9.1. Cây quyết định lựa chọn

~~~mermaid
flowchart TD
    A["Xác định nhu cầu dữ liệu"] --> B{"Cần phản hồi để quyết định ngay?"}
    B -->|Có| C["Xem xét synchronous API"]
    B -->|Không| D{"Có thể xử lý bất đồng bộ theo sự kiện?"}
    D -->|Có| E["Event/message với queue hoặc broker"]
    D -->|Không| F{"Khối lượng lớn hoặc theo lịch?"}
    F -->|Có| G["Batch/file có kiểm soát"]
    F -->|Không| H["Đánh giá connector/adapter hoặc phương án được duyệt"]
    C --> I["Chốt SLA, lỗi, retry, bảo mật, đối soát"]
    E --> I
    G --> I
    H --> I
~~~

Đây là hướng dẫn lựa chọn ban đầu, không phải quy tắc máy móc. Một quy trình có thể kết hợp API để kiểm tra dữ liệu, event để thông báo kết quả và batch để đối soát cuối ngày.

### 9.2. Không cam kết exactly-once chỉ bằng tên công nghệ

Trong môi trường phân tán, thông điệp có thể được gửi lại sau timeout hoặc consumer xử lý xong nhưng mất ACK. Vì vậy, thiết kế nên giả định có thể nhận lặp và dùng **idempotency key, event ID, kiểm tra trạng thái, transaction boundary và reconciliation** để đạt hiệu quả nghiệp vụ đúng một lần trong phạm vi đã định. Không chỉ ghi “message broker đảm bảo exactly-once” rồi bỏ qua lỗi giữa các hệ thống.

## 10. Mô tả chi tiết một luồng: ERP gửi PO sang WMS

### 10.1. Bối cảnh và dữ liệu

Giả sử ERP sở hữu PO; WMS sở hữu hoạt động nhận hàng. Khi PO được phê duyệt và phát hành, ERP gửi thông tin cần thiết sang WMS. WMS xác nhận đã nhận và sau đó gửi kết quả GR về ERP.

Các trường tham chiếu tối thiểu có thể gồm:

- Company code / pháp nhân.
- PO ID và PO line ID.
- Supplier ID, item ID, warehouse ID.
- Ordered quantity, UOM, ngày giao dự kiến.
- Phiên bản hoặc số lần thay đổi PO.
- Event/message ID và correlation ID.
- Thời điểm phát hành và trạng thái nghiệp vụ.

### 10.2. Sequence diagram

~~~mermaid
sequenceDiagram
    participant P as ERP Purchasing
    participant I as Integration Platform
    participant W as WMS
    participant A as ERP Inventory/AP
    P->>I: POReleased (PO ID, lines, version)
    I->>W: Validate and deliver PO
    W-->>I: Technical ACK / business result
    I-->>P: Delivery status and correlation ID
    W->>I: GoodsReceiptAccepted (GR ID, PO line, qty)
    I->>A: Validate GR reference and quantity
    A-->>I: Processed / Rejected / Pending
    I-->>W: Business acknowledgement
~~~

Sequence này chỉ mô tả logic khái niệm. Thực tế có thể WMS gửi event trực tiếp qua broker, ERP nhận qua API hoặc một integration platform thực hiện mapping. Cần chốt điểm nào là ACK kỹ thuật và điểm nào xác nhận GR đã được ghi nhận nghiệp vụ.

### 10.3. Luồng lỗi phải nằm trong thiết kế

| Tình huống | Xử lý mong đợi |
| --- | --- |
| PO thiếu warehouse mapping | Không tạo PO không hợp lệ ở WMS; trả mã lỗi và owner mapping |
| WMS timeout sau khi đã nhận | Tra cứu theo PO/event ID trước khi gửi lại |
| PO thay đổi sau khi WMS nhận | Gửi phiên bản mới, kiểm tra trạng thái nhận hàng và quy tắc thay đổi |
| GR gửi lặp | ERP phát hiện event/GR đã xử lý, không tăng tồn lần hai |
| GR tham chiếu PO line không tồn tại | Từ chối hoặc đưa hàng đợi lỗi theo hợp đồng |
| Lượng GR vượt lượng còn nhận | Áp dụng ngưỡng và workflow ngoại lệ đã duyệt |
| WMS ngừng hoạt động | Giữ hàng đợi, cảnh báo SLA, có quy trình vận hành dự phòng |

## 11. Data contract, mapping và phiên bản schema

Một interface không chỉ là URL hoặc tên file. Cần có **data contract** quy định ý nghĩa, cấu trúc, chất lượng, trạng thái và trách nhiệm dữ liệu.

### 11.1. Nội dung data contract

| Thuộc tính | Nội dung |
| --- | --- |
| Interface ID/name | IF-ERP-WMS-001 – ERP phát hành PO |
| Business owner | Chủ quy trình mua hàng |
| Technical owner | Nhóm ERP/integration và WMS |
| Source/target | ERP Purchasing → WMS |
| Trigger | PO chuyển sang trạng thái Released |
| Schema/version | Phiên bản payload, trường bắt buộc và tương thích |
| Key/relationship | PO ID, line ID, event ID, correlation ID |
| Mapping/transformation | Mã pháp nhân, kho, item, UOM, trạng thái, tiền tệ |
| Validation | Required, format, domain, effective date, duplicate |
| Error contract | Error code, retryable/non-retryable, owner, queue |
| SLA | Tần suất, độ trễ, availability, thời gian xử lý sự cố |
| Security | Authentication, authorization, encryption, data classification |
| Reconciliation | Báo cáo và tiêu chí khớp giữa nguồn/đích |
| Version lifecycle | Cách nâng schema, thời gian hỗ trợ bản cũ, deprecation |

### 11.2. Ví dụ payload khái niệm

~~~json
{
  "event_id": "EVT-PO-000781",
  "event_type": "PurchaseOrderReleased",
  "schema_version": "1.0",
  "source_system": "ERP",
  "target_system": "WMS",
  "correlation_id": "CORR-PO-1008",
  "company_code": "VN01",
  "po_id": "PO-1008",
  "po_version": 3,
  "supplier_id": "SUP-00045",
  "warehouse_id": "WH-01",
  "lines": [
    {
      "po_line_id": "10",
      "item_id": "SKU-A",
      "ordered_qty": 100,
      "uom": "EA"
    }
  ],
  "released_at": "2026-11-12T09:00:00+07:00"
}
~~~

Đây là ví dụ minh họa, không phải schema của một sản phẩm ERP/WMS cụ thể. Hợp đồng thực cần định nghĩa kiểu số, độ chính xác, trường null, đơn vị, timezone, bảng mã, quy tắc bảo mật và các trường được phép thay đổi sau phát hành.

### 11.3. Mapping không chỉ là đổi tên trường

Ví dụ ERP dùng UOM EA, WMS dùng BOX; một thùng có thể chứa số chiếc khác nhau theo sản phẩm. Mapping cần hệ số theo item và ngày hiệu lực, quy tắc làm tròn và xử lý khi hệ số chưa được phê duyệt. Không thể áp một hệ số chung cho toàn bộ mặt hàng.

Tương tự, trạng thái ERP Released có thể được chuyển thành WMS ReadyToReceive, còn WMS ReceiptAccepted được chuyển thành ERP GoodsReceived. Mapping trạng thái cần định nghĩa điều kiện, thời điểm, tác động và cách xử lý trạng thái không tương thích.

## 12. Nền tảng tích hợp: API gateway, ESB/iPaaS và event broker

Không phải dự án nào cũng cần một integration platform lớn. Tuy nhiên, khi có nhiều hệ thống và luồng, cần xác định thành phần nào chịu trách nhiệm kết nối và điều phối.

| Thành phần | Vai trò thường gặp | Cần làm rõ |
| --- | --- | --- |
| **API gateway** | Quản lý endpoint, xác thực, rate limit, routing, policy | Ai được gọi, giới hạn, version, log và bảo vệ endpoint |
| **ESB / iPaaS** | Kết nối adapter, orchestration, mapping và routing | License, connector, quản lý thay đổi, giới hạn throughput |
| **Message broker / event bus** | Định tuyến message/event, queue, subscription, replay theo khả năng nền tảng | Ordering, retention, duplicate, DLQ, schema governance |
| **File transfer service** | Trao đổi file có kiểm soát | Mã hóa, checksum, naming, lịch, file đến muộn/trùng |
| **ETL/ELT platform** | Trích xuất, biến đổi và nạp dữ liệu phân tích hoặc migration | Data quality, lineage, lịch, incremental/full load |
| **Monitoring/observability** | Thu log, metric, trace, alert và dashboard | Correlation ID, retention, phân quyền và owner trực |

### 12.1. Chọn kiến trúc tích hợp theo độ phức tạp

- Ít hệ thống, ít luồng, giao diện đơn giản: adapter/API trực tiếp có thể phù hợp nếu vẫn quản lý được bảo mật và giám sát.
- Nhiều hệ thống, mapping dùng chung, yêu cầu routing và logging tập trung: cân nhắc iPaaS/ESB.
- Nhiều sự kiện bất đồng bộ, consumer độc lập: cân nhắc message broker/event bus.
- Báo cáo liên hệ thống hoặc dữ liệu lịch sử lớn: dùng data platform/ETL/ELT theo mục tiêu phân tích.
- Hệ thống cũ chỉ trao đổi file: xây file gateway và reconciliation thay vì ép giao diện không được hỗ trợ.

Với ERP đóng gói hoặc SaaS, chỉ dùng API, event, connector, export hay CDC theo phương thức được nhà cung cấp hỗ trợ và doanh nghiệp cho phép. Không tự truy vấn hoặc ghi trực tiếp vào cơ sở dữ liệu nội bộ của ERP nếu đó không phải giao diện được hỗ trợ; cách này có thể phá vỡ tính toàn vẹn, bảo mật và điều kiện nâng cấp.

Tránh kết nối điểm-điểm quá nhiều mà không có danh mục và chuẩn chung. Nhưng cũng tránh đưa mọi luồng qua một nền tảng nặng nề nếu nó làm tăng chi phí và điểm lỗi tập trung không cần thiết.

## 13. Kiến trúc dữ liệu và báo cáo

ERP có dữ liệu giao dịch chi tiết; data platform/BI có thể kết hợp dữ liệu ERP với CRM, POS, WMS, MES và các nguồn khác để phân tích. Cần phân biệt:

- **Operational reporting:** Báo cáo phục vụ xử lý giao dịch và công việc hàng ngày, thường lấy dữ liệu gần hệ thống nghiệp vụ.
- **Financial/control reporting:** Báo cáo cần số liệu, kỳ, quyền và đối soát theo quy tắc tài chính/kiểm soát.
- **Analytical reporting:** Phân tích đa nguồn, xu hướng, dự báo, KPI và dashboard.
- **Regulatory/statutory output:** Chứng từ hoặc báo cáo theo yêu cầu áp dụng, cần owner chuyên môn và quy trình phê duyệt riêng.

Không tự coi data warehouse là nguồn chuẩn cho giao dịch vận hành. BI có thể cập nhật trễ theo batch; ERP/WMS vẫn sở hữu trạng thái giao dịch theo SoR đã thiết kế.

### 13.1. Data flow tới nền tảng phân tích

~~~mermaid
flowchart LR
    ERP["ERP transactional data"] --> ING["Ingestion / ETL-ELT"]
    CRM["CRM data"] --> ING
    WMS["WMS data"] --> ING
    POS["POS / E-commerce"] --> ING
    MES["MES data"] --> ING
    ING --> RAW["Raw / landing"]
    RAW --> CUR["Curated / conformed data"]
    CUR --> SEM["Semantic model / metrics"]
    SEM --> BI["BI dashboards / analytics"]
    CUR --> REC["Reconciliation and data quality"]
~~~

Trong thiết kế cần ghi rõ lịch nạp, watermark/incremental key, xử lý bản ghi đến muộn, deduplication, mapping master data và lineage từ chỉ số về nguồn. Các báo cáo tài chính phải có quy tắc chốt kỳ và xác nhận theo thẩm quyền, không chỉ dựa vào lịch refresh dashboard.

## 14. Bảo mật và ranh giới tin cậy

Sơ đồ kiến trúc cần thể hiện nơi dữ liệu đi qua ranh giới doanh nghiệp, vùng mạng và nhà cung cấp. Bảo mật phải được thiết kế từ đầu, không chỉ bổ sung khi chuẩn bị go-live.

### 14.1. Những lớp cần xác định

| Lớp | Câu hỏi |
| --- | --- |
| **Identity** | SSO/MFA, provisioning/deprovisioning, service identity và tài khoản khẩn cấp được quản lý thế nào? |
| **Authorization** | Role, pháp nhân, đơn vị, kho, trường dữ liệu và phân tách nhiệm vụ được kiểm soát ra sao? |
| **Network** | Vùng mạng, private endpoint, firewall, allowlist, VPN và outbound/inbound flow? |
| **Transport/data** | Mã hóa khi truyền/lưu, quản lý khóa, chứng thư và secret? |
| **Application/API** | Token scope, rate limit, input validation, API version và bảo vệ chống lạm dụng? |
| **Data governance** | Phân loại, masking, retention, residency, chia sẻ vendor và xóa dữ liệu? |
| **Audit/monitoring** | Log ai làm gì, correlation ID, cảnh báo, lưu trữ và điều tra? |

### 14.2. Nguyên tắc quyền tối thiểu

- Người dùng chỉ có quyền theo vai trò, pháp nhân và phạm vi nghiệp vụ cần thiết.
- Tài khoản dịch vụ dùng riêng, không dùng chung mật khẩu của nhân viên.
- Kết nối giữa hệ thống có xác thực và quyền tối thiểu; không mở toàn bộ mạng vì tiện tích hợp.
- Dữ liệu nhạy cảm được masking trong môi trường DEV/TEST khi phù hợp.
- Thay đổi quyền, mapping và routing có log, người duyệt và lịch sử.
- Kiểm thử cả trường hợp được phép lẫn bị từ chối, không chỉ test happy path.

Với hệ thống SaaS hoặc nhà cung cấp dịch vụ, phải xác minh trách nhiệm chia sẻ về danh tính, backup, log, sự cố, vùng dữ liệu và quyền truy cập hỗ trợ trong hợp đồng.

## 15. Yêu cầu phi chức năng và kiến trúc triển khai

Một sơ đồ logic tốt chưa chứng minh giải pháp đáp ứng khối lượng, độ sẵn sàng hoặc phục hồi. Cần có **non-functional requirements (NFR)** và sơ đồ deployment phù hợp.

| Nhóm NFR | Cần xác định | Bằng chứng/kiểm tra |
| --- | --- | --- |
| Hiệu năng | Số user đồng thời, giao dịch/giờ, batch window, thời gian phản hồi | Load/performance test theo kịch bản thực tế |
| Sẵn sàng | Giờ vận hành, mức downtime cho phép, SLA và cửa sổ bảo trì | Thiết kế HA, kiểm tra failover và SLA vendor |
| Phục hồi | RPO/RTO, backup, restore, DR region/site | Diễn tập restore/DR và đo kết quả |
| Mở rộng | Tăng user, pháp nhân, kho, giao dịch và dữ liệu lịch sử | Capacity model, giới hạn license/API |
| Bảo mật | Quyền, mã hóa, audit, phân vùng và kiểm soát dữ liệu | Security assessment, access test, log review |
| Tương thích | Phiên bản ERP, browser, thiết bị, connector và hệ vệ tinh | Compatibility test và upgrade assessment |
| Vận hành | Monitoring, alert, support, runbook, incident/problem management | Operational readiness review |
| Khả năng chuyển đổi | Export dữ liệu, schema, interface và phụ thuộc vendor | Data extraction test, exit plan và tài liệu |

### 15.1. Logical architecture và deployment architecture

Logical architecture mô tả **năng lực và quan hệ thành phần**. Deployment architecture mô tả **nơi chạy, vùng mạng, instance, kết nối, backup và DR**. Ví dụ ERP SaaS có thể kết nối WMS on-prem qua private connectivity hoặc integration runtime; nhưng chi tiết triển khai phải theo kiến trúc và dịch vụ thực tế được nhà cung cấp hỗ trợ.

~~~mermaid
flowchart TB
    subgraph CLOUD["Cloud / SaaS zone"]
        ERP["ERP SaaS"]
        IDP["Identity provider"]
        IPR["Integration runtime"]
        DWH["Cloud data platform"]
    end
    subgraph DMZ["Integration / controlled network zone"]
        GW["API gateway / secure transfer"]
        MON["Monitoring and logging"]
    end
    subgraph ONPREM["Enterprise on-prem zone"]
        WMS["Legacy WMS"]
        MES["MES"]
        FILE["Controlled file exchange"]
    end
    IDP --> ERP
    ERP <--> IPR
    IPR <--> GW
    GW <--> WMS
    GW <--> MES
    FILE <--> IPR
    IPR --> DWH
    ERP --> DWH
    ERP --> MON
    IPR --> MON
~~~

Sơ đồ trên là ví dụ logical-deployment kết hợp, không phải cấu hình mạng được khuyến nghị cho mọi nhà cung cấp. Phải kiểm tra tài liệu kết nối, vùng mạng, khả năng private connectivity, chứng thư, firewall, quyền outbound/inbound và trách nhiệm vận hành trước khi chốt.

### 15.2. Không để một thành phần tích hợp trở thành điểm lỗi không được kiểm soát

Nếu tất cả luồng đều qua một integration runtime, cần xem xét khả năng sẵn sàng, hàng đợi, giới hạn tải, backup cấu hình, failover, monitoring và kế hoạch khôi phục. Nếu có nhiều runtime, cần chuẩn hóa log, ID, quản lý phiên bản và cách điều tra xuyên luồng. Cân bằng giữa tập trung quản trị và khả năng chịu lỗi theo yêu cầu thực tế.

## 16. Quản lý interface inventory và architecture decision record

### 16.1. Interface inventory

Sơ đồ kiến trúc phải dẫn tới danh mục giao diện để estimate, build, test và bàn giao.

| Interface ID | Source → Target | Data object | Pattern | Trigger/timing | Owner | Criticality |
| --- | --- | --- | --- | --- | --- | --- |
| **IF-ERP-WMS-001** | ERP → WMS | PO/released changes | API/event tùy nền tảng | Khi PO phát hành/thay đổi | Purchasing + Integration | Cao |
| **IF-WMS-ERP-002** | WMS → ERP | GR/accepted quantity | Event/API | Khi nhận hàng được xác nhận | Warehouse + Integration | Cao |
| **IF-CRM-ERP-003** | CRM → ERP | Customer/order reference | API/batch | Khi khách/đơn đủ điều kiện | Sales + Data owner | Trung bình/cao |
| **IF-POS-ERP-004** | POS → ERP | Sales transaction/tender | Event/batch | Theo giao dịch hoặc lô | Retail + Finance | Cao |
| **IF-ERP-BANK-005** | ERP ↔ Bank | Payment instruction/status | API/file | Theo đợt thanh toán | Treasury + Integration | Cao |
| **IF-ERP-EINV-006** | ERP ↔ E-invoice service | Invoice request/status | API | Khi phát hành/điều chỉnh | Tax/AP + Integration | Cao |
| **IF-ERP-DWH-007** | ERP → Data platform | Finance/operations data | ETL/ELT | Theo lịch hoặc incremental | Data/BI owner | Trung bình/cao |

Các dòng trên chỉ là mẫu. Pattern và criticality phải được xác định theo sản phẩm, khối lượng, quy định, SLA và kiến trúc đã chọn.

### 16.2. Architecture decision record (ADR)

Khi lựa chọn giữa các phương án, ghi lại:

- **ADR ID/title:** Mã và quyết định cần đưa ra.
- **Context:** Yêu cầu, giới hạn và vấn đề hiện tại.
- **Options:** Các phương án được xem xét, kể cả không thay đổi.
- **Decision:** Phương án được chọn và người phê duyệt.
- **Consequences:** Tác động tích cực/tiêu cực, rủi ro, chi phí và phụ thuộc.
- **Evidence:** POC, benchmark, tài liệu vendor, security review, fit-gap.
- **Revisit trigger:** Điều kiện cần xem xét lại quyết định.

Ví dụ ADR: “Dùng event broker cho GR từ WMS thay vì gọi API đồng bộ”. Cần ghi vì sao không cần phản hồi ngay tại thời điểm quét nhận hàng, độ trễ cho phép, cách xử lý duplicate, backlog, DLQ, khả năng replay và owner hỗ trợ.

Không để quyết định quan trọng chỉ tồn tại trong email hoặc buổi họp. Khi kiến trúc thay đổi, cập nhật ADR, sơ đồ, interface inventory và test case cùng nhau.

## 17. Kiểm thử kiến trúc và tích hợp

Kiểm thử không chỉ xác nhận từng endpoint trả thành công. Cần kiểm tra **hợp đồng dữ liệu, hành vi đầu cuối, lỗi, bảo mật và vận hành**.

### 17.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit/component | Thành phần xử lý đúng logic nội bộ | Mapping UOM, validate trường, chuyển trạng thái |
| Contract/schema | Hai đầu hiểu cùng schema và phiên bản | Required field, enum, backward compatibility |
| Integration/SIT | Luồng qua hệ thống nguồn, trung gian và đích | PO phát hành, WMS nhận, GR trả về ERP |
| End-to-end | Quy trình hoàn tất từ đầu đến kết quả nghiệp vụ | P2P từ PR tới AP/payment |
| Security | Danh tính, quyền, dữ liệu và network policy đúng | User không có quyền sửa PO; token hết hạn |
| Performance/resilience | Tải, timeout, outage, backlog, replay | WMS gián đoạn rồi xử lý bù |
| Reconciliation | Nguồn/đích khớp theo cùng tập giao dịch và thời điểm | Tổng PO/GR, số lượng, trạng thái, AP |
| UAT | Key user xác nhận nghiệp vụ và ngoại lệ | Kho/AP duyệt cách xử lý nhận thiếu, hóa đơn lệch |

### 17.2. Bộ ca thử mẫu cho IF-ERP-WMS-001 và IF-WMS-ERP-002

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **INT-01** | PO phát hành hợp lệ | WMS nhận đúng PO ID, line, item, UOM và lượng |
| **INT-02** | PO thiếu mapping kho | Bị từ chối có mã lỗi; không tạo PO lỗi ở WMS |
| **INT-03** | Gửi lại cùng event sau timeout | Không tạo PO/GR trùng; trả trạng thái đã xử lý |
| **INT-04** | GR hợp lệ một phần | ERP cập nhật đúng lượng nhận và lượng còn lại |
| **INT-05** | GR tham chiếu PO line không tồn tại | Bị từ chối/đưa hàng đợi lỗi theo contract |
| **INT-06** | GR vượt lượng còn nhận | Kích hoạt chặn hoặc workflow ngoại lệ đã duyệt |
| **INT-07** | WMS ngừng hoạt động | Hàng đợi, cảnh báo và retry theo SLA; không mất giao dịch |
| **INT-08** | Cùng event ID nhưng payload thay đổi | Phát hiện xung đột; không ghi đè âm thầm |
| **INT-09** | User không có quyền thao tác hoặc service token hết hạn | Bị từ chối, log đầy đủ, không lộ secret |
| **INT-10** | Đối soát sau một ngày giao dịch | Tổng gửi/nhận/xử lý/lỗi và số lượng khớp theo cùng thời điểm |

### 17.3. Tiêu chí hoàn tất một interface

Một interface không nên được nghiệm thu chỉ vì happy path chạy thành công. Tiêu chí tối thiểu gồm:

- Schema, mapping và trạng thái được phê duyệt.
- Luồng thành công, lỗi dữ liệu, timeout, retry và duplicate được thử.
- Bảo mật, quyền, log và secret management đạt yêu cầu.
- SLA, alert, backlog, support owner và runbook đã được xác nhận.
- Có reconciliation report và quy trình xử lý exception.
- Có test evidence, defect closure và sign-off của owner nghiệp vụ/kỹ thuật.

## 18. Di chuyển dữ liệu và quan hệ với kiến trúc đích

Kiến trúc phải xác định dữ liệu nào được chuyển từ legacy sang ERP, dữ liệu nào giữ lại để tra cứu và dữ liệu nào tiếp tục đồng bộ trong coexistence.

### 18.1. Phân loại dữ liệu migration

| Nhóm | Ví dụ | Cách xử lý cần quyết định |
| --- | --- | --- |
| Master data | Customer, supplier, item, UOM, warehouse, chart of accounts | Làm sạch, mapping, owner, trạng thái và hiệu lực |
| Opening balances | GL, AP, AR, tồn kho, tài sản | Chốt thời điểm, mức chi tiết, đối soát và ký duyệt |
| Open transactions | PO/SO mở, GR chưa invoice, AP/AR chưa thanh toán | Migrate chi tiết hoặc hoàn tất ở legacy theo quyết định |
| Reference/history | Lịch sử hóa đơn, đơn cũ, giao dịch đã đóng | Migrate, archive hoặc truy cập read-only |
| Configuration | Workflow, tax code, payment term, role, mapping | Chuyển cấu hình có kiểm soát và kiểm tra phiên bản |
| Attachments/documents | Hợp đồng, chứng từ scan, hồ sơ giao dịch | Mapping ID, quyền, retention và khả năng truy xuất |

### 18.2. Luồng dữ liệu migration

~~~mermaid
flowchart LR
    LEG["Legacy systems"] --> EXT["Extract / snapshot"]
    EXT --> STG["Staging and profiling"]
    STG --> CLEAN["Cleanse / transform / map"]
    CLEAN --> LOAD["ERP load interfaces"]
    LOAD --> VAL["Validation and reconciliation"]
    VAL -->|Pass| SIGN["Business sign-off"]
    VAL -->|Mismatch| EX["Exception remediation"]
    EX --> CLEAN
    SIGN --> OPEN["Open for operations"]
~~~

Sơ đồ migration cần thể hiện **snapshot/time boundary**, dữ liệu delta, cách xử lý giao dịch phát sinh trong thời gian khóa, lỗi nạp lại và bằng chứng đối soát. Không dùng cùng một ID để nạp lặp thành giao dịch mới khi chạy lại migration.

## 19. Kiến trúc chuyển tiếp theo wave và coexistence

Kiến trúc đích có thể khác kiến trúc chuyển tiếp. Trong từng wave, một số năng lực vẫn ở hệ cũ, vì vậy cần sơ đồ riêng cho:

- **As-is:** Hệ thống hiện đang vận hành và các luồng hiện tại.
- **Transition/Wave 1:** ERP mới và hệ vệ tinh cũ cùng chạy, có bridge và routing.
- **Transition/Wave 2:** Thêm module hoặc pháp nhân mới, thay đổi SoR và giao diện.
- **Target:** Hệ thống đích sau khi chuyển hết phạm vi đã phê duyệt.

### 19.1. Ví dụ thay đổi SoR qua hai wave

| Đối tượng | As-is | Wave 1 | Wave 2 / Target |
| --- | --- | --- | --- |
| PO | Hệ mua hàng cũ | ERP | ERP |
| GR | WMS cũ | WMS cũ, gửi kết quả ERP | ERP Inventory tại kho đã cutover |
| AP invoice | Kế toán cũ | ERP AP | ERP AP |
| Inventory balance | WMS cũ | WMS là SoR, ERP nhận bản sao | ERP Inventory là SoR theo phạm vi đã chuyển |
| Supplier master | Nhiều nguồn | ERP/MDM theo thiết kế | ERP/MDM tiếp tục sở hữu |

### 19.2. Nguyên tắc chuyển wave

1. Chốt phạm vi pháp nhân/kho và các giao dịch được chuyển.
2. Xác định giao dịch đang mở, trạng thái message và dữ liệu delta.
3. Diễn tập migration và đối soát.
4. Khóa quyền ghi ở hệ cũ theo phạm vi và thời điểm.
5. Chuyển routing, quyền và SoR; kiểm thử giao dịch đầu tiên.
6. Theo dõi reconciliation và hypercare trước khi mở rộng wave tiếp theo.

Không thay đổi SoR hoặc routing chỉ bằng một thay đổi cấu hình đơn lẻ. Phải cập nhật sơ đồ, data contract, quyền, runbook và test case tương ứng.

## 20. Quản trị thay đổi kiến trúc và phụ thuộc nhà cung cấp

Trong dự án ERP, phiên bản sản phẩm, API, license, connector và chính sách SaaS có thể thay đổi. Mỗi thay đổi cần được đánh giá theo tác động:

- Quy trình và yêu cầu nghiệp vụ.
- Data contract, schema, mapping và SoR.
- Bảo mật, quyền và vùng dữ liệu.
- Interface inventory, SLA và chi phí.
- Test case, dữ liệu migration và báo cáo.
- Cutover, rollback và hỗ trợ vận hành.

### 20.1. Quản lý phiên bản interface

- Có schema version và nguyên tắc tương thích ngược.
- Xác định consumer nào dùng phiên bản nào.
- Thông báo thay đổi và thời gian chuyển đổi.
- Không xóa trường hoặc đổi ý nghĩa trường khi consumer chưa sẵn sàng.
- Có test contract và môi trường kiểm thử trước khi phát hành.
- Theo dõi phiên bản cũ đã ngừng sử dụng và đóng endpoint/credential theo quy trình.

### 20.2. Tránh lock-in không được đánh giá

Đối với iPaaS, connector hoặc dịch vụ độc quyền, cần kiểm tra:

- Dữ liệu và cấu hình có xuất được không?
- Mapping và orchestration có tài liệu, quản lý phiên bản và quyền bảo trì không?
- Phí theo message/API/connector có thể tăng thế nào theo quy mô?
- Nếu thay nhà cung cấp, có thể chuyển interface sang nền tảng khác không?
- Ai hỗ trợ khi lỗi nằm giữa ERP và hệ thống bên thứ ba?

Không cần loại bỏ công nghệ độc quyền chỉ vì có lock-in; cần hiểu và chấp nhận rủi ro trên cơ sở TCO, SLA và exit plan.

## 21. Tình huống thực hành: kiến trúc ERP cho doanh nghiệp phân phối

### 21.1. Bối cảnh

Một doanh nghiệp phân phối có một pháp nhân chính, hai kho, nhiều cửa hàng và kênh bán trực tuyến. Hiện trạng gồm:

- Phần mềm kế toán cũ quản lý GL, AP và AR.
- WMS cũ quản lý nhận hàng, vị trí và xuất kho.
- POS quản lý bán hàng tại cửa hàng.
- E-commerce quản lý đơn trực tuyến.
- CRM quản lý khách hàng và cơ hội.
- Ngân hàng nhận lệnh thanh toán và trả trạng thái.
- Dịch vụ hóa đơn điện tử xử lý yêu cầu phát hành.

Mục tiêu là triển khai ERP gồm Finance, Purchasing, Sales và Inventory theo hai wave. Wave 1 chuyển Finance/Purchasing và một phần Sales; WMS/POS vẫn tiếp tục hoạt động. Wave 2 chuyển Inventory tại kho thứ nhất và mở rộng Sales. Kho thứ hai có thể tiếp tục WMS cũ trong một giai đoạn nếu đáp ứng điều kiện coexistence.

### 21.2. Yêu cầu kiến trúc

1. ERP sở hữu PO, AP và GL sau cutover Finance/Purchasing; các khoản AR thuộc phạm vi Sales đã chuyển được ghi nhận trên ERP, còn kênh chưa chuyển tiếp tục gửi giao dịch theo interface đã duyệt.
2. WMS cũ sở hữu GR và tồn kho tại kho chưa chuyển.
3. POS/E-commerce gửi giao dịch bán sang ERP theo hợp đồng thống nhất, có ID chống trùng.
4. ERP gửi PO sang WMS; WMS trả GR có tham chiếu PO line.
5. ERP gửi yêu cầu hóa đơn tới dịch vụ ngoài và nhận trạng thái nghiệp vụ.
6. ERP trao đổi lệnh thanh toán/trạng thái với ngân hàng theo mô hình được duyệt.
7. Data platform nhận dữ liệu từ ERP và các nguồn được phép để tạo báo cáo hợp nhất.
8. Người dùng truy cập qua IAM/SSO theo role và phạm vi pháp nhân/đơn vị.

### 21.3. Bài làm kiến trúc tham khảo

~~~mermaid
flowchart TB
    subgraph SALES["Kênh bán và quan hệ khách hàng"]
        POS["POS"]
        WEB["E-commerce"]
        CRM["CRM"]
    end
    subgraph ERPZONE["ERP platform"]
        S["Sales"]
        P["Purchasing"]
        I["Inventory"]
        F["Finance: AP / AR / GL"]
    end
    subgraph EXT["Hệ thống vệ tinh / bên thứ ba"]
        W["WMS cũ"]
        BANK["Ngân hàng"]
        EIN["Dịch vụ hóa đơn"]
        IAM["IAM / SSO"]
    end
    subgraph PLATFORM["Nền tảng dùng chung"]
        INT["Integration platform"]
        DATA["Data platform / BI"]
    end
    POS --> INT
    WEB --> INT
    CRM <--> INT
    INT <--> S
    P <--> INT
    INT <--> W
    W <--> I
    S --> F
    P --> F
    F <--> INT
    INT <--> BANK
    INT <--> EIN
    IAM --> S
    IAM --> P
    IAM --> I
    IAM --> F
    S --> DATA
    P --> DATA
    I --> DATA
    F --> DATA
    INT --> DATA
~~~

Sơ đồ cần được bổ sung interface ID, hướng dữ liệu, SoR và trạng thái wave trước khi trở thành baseline triển khai. Đường WMS ↔ Inventory chỉ là quan hệ logic; trong Wave 1, WMS có thể là nguồn GR/tồn và ERP chỉ nhận bản sao/đối soát. Sau cutover kho, ERP Inventory mới sở hữu giao dịch tại phạm vi đó.

### 21.4. Interface inventory tối thiểu

| ID | Luồng | Dữ liệu | Điều kiện chính |
| --- | --- | --- | --- |
| **IF-01** | ERP Purchasing → WMS | PO/revision | Chỉ gửi PO phát hành; giữ ID/line/version |
| **IF-02** | WMS → ERP Inventory | GR/accepted quantity | Chống trùng, kiểm tra lượng còn nhận |
| **IF-03** | POS → ERP Sales | Sales/tender/return | Business ID duy nhất, xử lý gửi lặp |
| **IF-04** | E-commerce → ERP Sales | Web order/cancel | Mapping customer/item, trạng thái và tồn khả dụng |
| **IF-05** | ERP Finance ↔ Bank | Payment instruction/status | Phân quyền, xác nhận thực thi, đối soát |
| **IF-06** | ERP → E-invoice service và nhận kết quả | Invoice request/status | Trạng thái cuối, retry và tham chiếu chứng từ |
| **IF-07** | ERP/CRM/WMS/POS → Data platform | Giao dịch và master data được phép | Lineage, refresh, dedup và quyền báo cáo |

### 21.5. Rủi ro cần đưa vào RAID

- POS gửi lại giao dịch sau timeout làm tăng doanh thu hai lần.
- WMS và ERP cùng ghi nhận GR trong thời gian chuyển kho.
- Customer/item mapping không đồng nhất giữa POS, E-commerce, CRM và ERP.
- Dịch vụ hóa đơn nhận yêu cầu nhưng chưa trả trạng thái cuối.
- Ngân hàng đã thực thi lệnh nhưng ERP chưa cập nhật payment status.
- Data platform cập nhật trễ khiến báo cáo vận hành khác báo cáo giao dịch.
- Tài khoản dịch vụ có quyền quá rộng hoặc không có owner sau khi vendor bàn giao.

### 21.6. Điều kiện nghiệm thu kiến trúc

- Sơ đồ context, system landscape, data flow và deployment được đúng owner phê duyệt.
- SoR matrix, data contract và interface inventory thống nhất.
- Luồng trọng yếu đã qua SIT/UAT gồm lỗi, retry, quyền và đối soát.
- NFR có ngưỡng, phương pháp đo và bằng chứng kiểm tra.
- Migration, coexistence, cutover, rollback và support runbook được diễn tập theo phạm vi.
- Các rủi ro còn lại có owner, mức chấp nhận và thời hạn xử lý.

## 22. Bài tập độc lập: hoàn thiện luồng ERP–WMS–Finance

**Bối cảnh:** Một công ty bán buôn triển khai ERP Purchasing và Finance trước; WMS cũ tiếp tục vận hành kho. ERP là nguồn chuẩn PO và AP. WMS là nguồn chuẩn GR. Một PO có hai dòng:

| Dữ liệu | Dòng 10 | Dòng 20 |
| --- | ---: | ---: |
| Item | SKU-A | SKU-B |
| Ordered quantity | 100 EA | 50 EA |
| Đã nhận hợp lệ ở WMS | 60 EA | 50 EA |
| PO status | Released | Released |

WMS gửi GR cho dòng 10 là 60 EA và dòng 20 là 50 EA. Sự kiện GR của dòng 10 bị timeout sau khi gửi; WMS chưa biết ERP đã xử lý hay chưa. Kế toán nhận hóa đơn có 110 EA, nhưng hóa đơn không ghi rõ từng dòng tham chiếu GR. Nhóm dự án cần hoàn thiện sơ đồ và hợp đồng dữ liệu trước SIT.

**Nhiệm vụ:**

1. Vẽ hoặc mô tả các thành phần trong context/system landscape: ERP Purchasing, ERP Finance, WMS, integration platform và người dùng.
2. Chỉ định SoR cho PO, GR, AP invoice và payment status.
3. Viết hai interface: ERP → WMS cho PO; WMS → ERP cho GR. Nêu trigger, ID, payload chính, ACK và retry.
4. Tính lượng còn nhận theo từng dòng và tổng; nêu cách kiểm tra GR bị gửi lại.
5. Xác định vì sao chưa thể kết luận hóa đơn 110 EA đã match đầy đủ với GR nếu thiếu tham chiếu dòng.
6. Đề xuất ít nhất bốn test case SIT và báo cáo đối soát cần có.

### 22.1. Gợi ý tự đối chiếu

**Lượng còn nhận:**

\[
\text{Dòng 10}=100-60=40\ \text{EA}
\]

\[
\text{Dòng 20}=50-50=0\ \text{EA}
\]

\[
\text{Tổng còn nhận}=40+0=\mathbf{40\ EA}
\]

ERP Purchasing là SoR của PO; WMS là SoR của GR trong giai đoạn này; ERP AP là SoR của hóa đơn/công nợ sau khi đủ điều kiện ghi nhận; ngân hàng xác nhận thực thi thanh toán còn ERP ghi nhận/đối soát công nợ.

**IF-01 ERP → WMS:** Trigger khi PO được Released hoặc thay đổi hợp lệ; payload có PO ID, line ID, version, item, warehouse, quantity, UOM, delivery date; WMS trả ACK kỹ thuật và trạng thái xử lý. Khi timeout, ERP/integration tra cứu theo event/PO version trước khi phát lại.

**IF-02 WMS → ERP:** Trigger khi GR được xác nhận; payload có GR ID/line, PO ID/line, accepted quantity, UOM, event ID, warehouse và thời điểm. ERP kiểm tra PO line còn hiệu lực, lượng còn nhận và event đã xử lý chưa; trả Processed/Rejected/Pending. Cùng event ID được gửi lại không được tăng lượng nhận lần hai.

Không thể kết luận hóa đơn 110 EA match chỉ từ tổng số. Cần biết hóa đơn có phân bổ 60 EA vào dòng 10 và 50 EA vào dòng 20 hay không, đúng mã hàng/UOM/đơn giá và các tham chiếu GR nào. Một hóa đơn 110 EA có thể chứa SKU khác hoặc lượng phân bổ khác; tổng số bằng nhau không chứng minh đúng đối tượng.

| Test ID | Kịch bản | Expected |
| --- | --- | --- |
| **ARCH-01** | PO Released gửi WMS | WMS nhận đúng hai dòng và version |
| **ARCH-02** | GR dòng 10 được gửi lại sau timeout | ERP chỉ ghi nhận 60 EA một lần |
| **ARCH-03** | GR dòng 20 đủ 50 EA | Dòng 20 còn nhận 0; tổng còn nhận 40 EA |
| **ARCH-04** | Hóa đơn 110 EA thiếu phân bổ/tham chiếu dòng | Không tự kết luận match; chuyển kiểm tra/giữ theo quy tắc AP |
| **ARCH-05** | Đối soát ERP và WMS cuối ca | PO, GR, lượng nhận, lượng còn nhận và trạng thái event khớp |

Báo cáo tối thiểu: PO gửi nhưng WMS chưa xử lý; GR WMS chưa ghi nhận ERP; lượng PO còn nhận theo dòng; hóa đơn chưa match/đang giữ; event timeout/retry/trùng. Owner Purchasing xác nhận PO, Kho xác nhận GR, AP xác nhận hóa đơn, IT/integration xử lý message và QA lưu bằng chứng SIT.

## 23. Sai lầm thường gặp khi vẽ kiến trúc ERP

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Vẽ ERP ở giữa rồi nối mọi hệ thống bằng một mũi tên hai chiều | Không rõ dữ liệu, owner và trạng thái | Tách interface theo chiều, data object và mã ID |
| Coi tất cả module ERP là hệ thống độc lập | Hiểu sai ranh giới kỹ thuật và chi phí tích hợp | Phân biệt module logic và application/container thực |
| Không chỉ định SoR | Dữ liệu bị sửa ở nhiều nơi và khó đối soát | SoR matrix theo miền/thuộc tính/trạng thái |
| Chỉ vẽ kiến trúc đích | Bỏ sót tích hợp chuyển tiếp và wave | Có as-is, transition và target view |
| Cho rằng có API là tích hợp xong | Thiếu schema, quyền, lỗi, retry, SLA và đối soát | Data contract và test evidence |
| Dùng batch cho giao dịch cần phản hồi tức thời | Bước sau chờ quá lâu hoặc quyết định sai | Chọn pattern theo nghiệp vụ và độ trễ |
| Dùng event nhưng không có idempotency | Gửi lặp tạo giao dịch trùng | Event ID, trạng thái, dedup và reconciliation |
| Coi ACK kỹ thuật là hoàn tất nghiệp vụ | Báo cáo sai trạng thái | Phân biệt ACK, processed và matched |
| Bỏ qua bảo mật ở mũi tên tích hợp | Lộ dữ liệu hoặc quyền quá rộng | Trust boundary, IAM, network và data classification |
| Không có monitoring/owner cho bridge | Lỗi không ai nhận xử lý | Alert, queue, SLA, runbook và case owner |
| Không tính NFR | Kiến trúc chạy demo nhưng không đáp ứng tải | Capacity, performance, HA/DR và resilience test |
| Không liên kết sơ đồ với SIT/UAT | Sơ đồ đẹp nhưng không thể nghiệm thu | Interface ID, test ID, evidence và sign-off |

## 24. Checklist hoàn thiện và phê duyệt sơ đồ kiến trúc

- [ ] Sơ đồ có mục tiêu, mã, phạm vi, phiên bản, mốc thời gian và owner.
- [ ] Có business/system context thể hiện actor, đối tác, hệ thống và ranh giới doanh nghiệp.
- [ ] Có system landscape/container phân biệt ERP core, vệ tinh, integration platform và data platform.
- [ ] Module logic được phân biệt với ứng dụng/dịch vụ triển khai thực tế.
- [ ] Có sơ đồ as-is, transition theo wave và target khi dự án cần nhiều giai đoạn.
- [ ] Mỗi hệ thống có owner nghiệp vụ/kỹ thuật, miền dữ liệu, môi trường và mức criticality.
- [ ] Có SoR matrix theo miền dữ liệu/trạng thái và quyền tạo/sửa.
- [ ] Mỗi mũi tên có Interface ID, source/target, data object, trigger, pattern và SLA.
- [ ] Data contract có schema, key, mapping, validation, version, error, retry và bảo mật.
- [ ] Có quy tắc idempotency, duplicate, ordering, replay và reconciliation.
- [ ] Đã chọn API/event/batch/file/connector theo yêu cầu và giới hạn thực tế.
- [ ] Có sơ đồ luồng dữ liệu và sequence cho các giao dịch trọng yếu.
- [ ] Data platform/BI có lineage, lịch nạp, grain, quyền và quy tắc chốt báo cáo.
- [ ] Security view thể hiện IAM, quyền, trust boundary, network, encryption và audit.
- [ ] NFR có chỉ số đo, ngưỡng, phương pháp test và owner.
- [ ] Deployment view có môi trường, vùng mạng, kết nối, backup/DR và trách nhiệm vận hành.
- [ ] Interface inventory liên kết với requirement, fit-gap, SOW, test case và defect.
- [ ] Các luồng migration/open items và coexistence có snapshot, delta, đối soát và cutover.
- [ ] SIT/UAT bao phủ happy path, lỗi dữ liệu, timeout, retry, quyền, hiệu năng và đối soát.
- [ ] Có ADR cho quyết định quan trọng, giả định, hệ quả và điều kiện xem xét lại.
- [ ] Sơ đồ và hợp đồng được owner nghiệp vụ, kiến trúc, dữ liệu, bảo mật và vận hành phê duyệt theo thẩm quyền.

**Kết quả mong đợi:** Sơ đồ kiến trúc ERP có giá trị khi người đọc nhìn thấy **hệ thống nào thực hiện năng lực nào, dữ liệu thuộc về ai, giao dịch đi qua đâu, lỗi được xử lý thế nào và kết quả được đối soát ra sao**. Khi context, system landscape, data flow, deployment, SoR và interface inventory thống nhất với nhau, dự án có thể kiểm soát thiết kế, chi phí tích hợp, bảo mật, migration, kiểm thử, cutover và hỗ trợ vận hành bằng cùng một bộ bằng chứng.
