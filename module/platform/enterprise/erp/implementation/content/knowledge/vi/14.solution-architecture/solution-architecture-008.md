# Cách quản lý cấu hình, mở rộng và thay đổi sau triển khai

## 1. Mục tiêu và bối cảnh vận hành ERP sau go-live

Go-live chỉ là thời điểm ERP bắt đầu trở thành một phần của hoạt động hằng ngày. Sau đó, doanh nghiệp tiếp tục thay đổi chính sách mua hàng, cơ cấu pháp nhân, mã dữ liệu, quy trình kho, biểu mẫu, báo cáo, kết nối ngân hàng và các hệ thống vệ tinh. Nhà cung cấp cũng phát hành bản vá, cập nhật bảo mật và phiên bản mới. Nếu mọi yêu cầu được xử lý bằng cách sửa trực tiếp trên môi trường production, hệ thống sẽ dần mất khả năng tái tạo, kiểm thử và nâng cấp.

**Quản lý cấu hình, mở rộng và thay đổi sau triển khai** là năng lực duy trì kiến trúc ERP trong suốt vòng đời vận hành: kiểm soát trạng thái cấu hình, đánh giá và phê duyệt thay đổi, quản lý extension và tích hợp, kiểm thử hồi quy, phát hành có kiểm soát, giám sát sau triển khai và cập nhật tài liệu. Mục tiêu là cho phép hệ thống thích ứng với nhu cầu mới mà vẫn giữ được tính toàn vẹn dữ liệu, kiểm soát nội bộ, khả năng hỗ trợ và tính ổn định của quy trình.

Bài học thuộc chương **Kiến trúc giải pháp** của dịch vụ **ERP_IMPLEMENTATION**. Dịch vụ bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Vì vậy, quản trị sau go-live phải duy trì được những quyết định kiến trúc đã thiết kế, đồng thời cung cấp cơ chế an toàn để thay đổi khi doanh nghiệp vận hành thực tế.

Sau bài học, người học có thể:

- Phân biệt cấu hình, dữ liệu chủ, extension, tích hợp, thay đổi lõi và thay đổi hạ tầng.
- Xác định chủ sở hữu, nguồn chuẩn, phiên bản và phạm vi áp dụng của từng cấu hình.
- Thiết lập quy trình change request theo mức rủi ro, từ yêu cầu thông thường đến emergency change.
- Quản lý vòng đời extension/API, dependency, tương thích phiên bản, bảo mật và hỗ trợ.
- Thiết kế môi trường, kiểm thử, phê duyệt, triển khai, rollback/forward-fix và hậu kiểm.
- Theo dõi configuration drift, lỗi tích hợp, quyền đặc biệt, hiệu năng và chất lượng dữ liệu.
- Tạo hồ sơ vận hành để đội nội bộ, SI và nhà cung cấp có thể tiếp tục hỗ trợ ERP sau khi dự án kết thúc.

**Phạm vi:** các quy tắc, chu kỳ và ví dụ trong bài là khung quản trị tham khảo. Cơ chế cấu hình, extension, API, môi trường và nâng cấp thực tế phải được xác nhận theo sản phẩm ERP, phiên bản, deployment model, hợp đồng và chính sách của doanh nghiệp. Không phải ERP nào cũng hỗ trợ cùng một cách quản lý cấu hình hoặc triển khai tự động.

## 2. Phân biệt cấu hình, dữ liệu và thay đổi phần mềm

Một trong những nguyên nhân gây lỗi vận hành là gọi mọi thay đổi là “sửa cấu hình”. Trước khi thực hiện, cần xác định chính xác đối tượng thay đổi và ai có quyền quản lý.

| Loại | Bản chất | Ví dụ ERP | Quản trị cần có |
|---|---|---|---|
| **Cấu hình (configuration)** | Tham số điều khiển hành vi chuẩn của sản phẩm | Kỳ kế toán, workflow, hạn mức duyệt, loại chứng từ, numbering, nhóm thuế | Catalog, owner, version, phê duyệt, môi trường và regression |
| **Dữ liệu chủ (master data)** | Danh mục đối tượng được nghiệp vụ sử dụng | Khách hàng, nhà cung cấp, mã hàng, kho, tài khoản, cost center | Data owner/steward, chất lượng, phê duyệt, lịch sử và quy tắc tạo/sửa |
| **Dữ liệu tham chiếu (reference data)** | Tập giá trị dùng để phân loại/chuẩn hóa | Tiền tệ, đơn vị tính, quốc gia, trạng thái, mã ngân hàng | Nguồn chuẩn, version, ngày hiệu lực và mapping |
| **Extension** | Thành phần bổ sung hành vi qua cơ chế mở rộng được hỗ trợ | Plugin tính điều kiện duyệt, event handler, custom object | Source/version, API contract, dependency, test, support và lifecycle |
| **Integration** | Trao đổi dữ liệu/sự kiện với hệ thống khác | WMS, MES, POS, ngân hàng, hóa đơn điện tử, HR | Interface contract, bảo mật, retry, idempotency, monitoring và reconciliation |
| **Core modification** | Can thiệp vào mã/schema/hành vi lõi của ERP | Sửa logic posting chuẩn hoặc cập nhật trực tiếp bảng hệ thống | Đánh giá vendor support, rủi ro upgrade, phê duyệt kiến trúc và kế hoạch loại bỏ |
| **Hạ tầng/nền tảng** | Thay đổi môi trường chạy và dịch vụ nền | Database, middleware, identity provider, network, storage | Quản trị hạ tầng, bảo mật, capacity, backup/DR và change window |
| **Thay đổi quy trình** | Thay đổi cách con người thực hiện công việc | Thêm bước kiểm tra, thay người duyệt, thay cut-off | Process owner, SOP, đào tạo, UAT và kiểm soát nội bộ |

**Master data không phải configuration.** Thêm một nhà cung cấp mới là hoạt động quản trị dữ liệu; thay quy tắc bắt buộc phân nhóm nhà cung cấp là thay đổi cấu hình hoặc quy trình. Hai việc có thể liên quan nhưng cần luồng phê duyệt và kiểm soát khác nhau.

### 2.1. Câu hỏi phân loại trước khi thực hiện

1. Thay đổi có làm thay đổi hành vi của ERP hay chỉ thêm một bản ghi dữ liệu?
2. Có tác động đến trạng thái chứng từ, quyền, hạch toán, tồn kho hoặc báo cáo không?
3. Có sửa mã, API, schema, event, script hay thành phần do nhà cung cấp quản lý không?
4. Có ảnh hưởng hệ thống khác hoặc giao dịch đang mở không?
5. Có phải yêu cầu pháp lý, kiểm soát bắt buộc, sửa lỗi hay nhu cầu mới?
6. Có thể hoàn tác an toàn hay cần forward-fix và đối soát?
7. Ai là người sở hữu nghiệp vụ, kỹ thuật, dữ liệu và vận hành sau thay đổi?

Nếu chưa xác định được loại thay đổi, chưa nên thực hiện trực tiếp trên production. Ghi nhận yêu cầu và giao cho người có trách nhiệm phân loại.

## 3. Nguyên tắc kiến trúc cần giữ trong suốt vòng đời

Quản trị thay đổi không chỉ là thủ tục hành chính. Nó phải bảo vệ những nguyên tắc giúp ERP vận hành bền vững.

### 3.1. Ưu tiên cơ chế chuẩn và điểm mở rộng được hỗ trợ

- Dùng cấu hình chuẩn khi có thể đáp ứng yêu cầu.
- Dùng API, event hook, plugin hoặc extension point được nhà cung cấp hỗ trợ khi cần bổ sung hành vi.
- Tách chức năng đặc thù ra dịch vụ ngoài ERP khi kiến trúc, quyền sở hữu dữ liệu và khả năng vận hành cho phép.
- Hạn chế sửa lõi, truy cập trực tiếp database hoặc phụ thuộc vào cấu trúc nội bộ không được công bố.
- Không coi thao tác thủ công ngoài hệ thống là giải pháp lâu dài nếu nó ảnh hưởng dữ liệu, kiểm soát hoặc đối soát.

Mỗi quyết định cần ghi **vì sao chọn cách đó**, phiên bản sản phẩm hỗ trợ và điều kiện nâng cấp. Một extension được hỗ trợ vẫn có chi phí kiểm thử và vận hành; side-by-side cũng cần theo dõi, bảo mật và đối soát.

### 3.2. Một nguồn chuẩn cho mỗi loại dữ liệu

Xác định system of record cho từng đối tượng:
- ERP có thể là nguồn chuẩn cho nhà cung cấp, đơn mua và bút toán.
- WMS có thể là nguồn chuẩn cho vị trí và thao tác vật lý trong kho.
- MES có thể là nguồn chuẩn cho dữ liệu sản xuất theo công đoạn.
- HR có thể là nguồn chuẩn cho hồ sơ nhân viên.
- Identity provider có thể là nguồn chuẩn cho danh tính và xác thực.

Khi nhiều hệ thống cùng có thể sửa một trường, phải xác định quyền ghi, quy tắc đồng bộ, xử lý xung đột và thời điểm hiệu lực. Không để một integration update âm thầm ghi đè dữ liệu do người dùng vừa sửa.

### 3.3. Bảo toàn tính toàn vẹn và truy vết

Mọi thay đổi trọng yếu phải có:
- Người yêu cầu, người phê duyệt và người thực hiện.
- Giá trị trước/sau hoặc version trước/sau.
- Lý do, thời điểm và phạm vi áp dụng.
- Chứng từ, log, test và quyết định liên quan.
- Cách khôi phục hoặc sửa sai nếu kết quả không đạt.

Với giao dịch đã ghi sổ hoặc đã phát hành chứng từ, không sửa lịch sử tùy tiện. Sử dụng quy trình điều chỉnh, đảo bút toán hoặc chứng từ thay thế theo chính sách kế toán và audit.

### 3.4. Thiết kế để quan sát và khôi phục

Một thành phần được triển khai phải có cách phát hiện khi lỗi, biết lỗi ảnh hưởng giao dịch nào và có cách xử lý:
- Logging có correlation ID.
- Monitoring trạng thái và độ trễ.
- Alert theo ngưỡng và mức độ ảnh hưởng.
- Retry có giới hạn, chống trùng và hàng đợi lỗi.
- Runbook xử lý, escalation và owner.
- Backup/restore hoặc forward-fix đã được kiểm chứng.

Không nên phát hành một extension hoặc integration nếu không biết ai trực, lỗi được phát hiện ở đâu và dữ liệu bị treo được đối soát thế nào.

## 4. Kiến trúc quản trị cấu hình

### 4.1. Configuration catalog

Tổ chức cần một danh mục cấu hình có thể tra cứu, không dựa vào trí nhớ của admin hoặc nhà thầu.

| Trường | Nội dung |
|---|---|
| Configuration ID | Mã duy nhất, ví dụ CFG-P2P-APPROVAL-01 |
| Tên và mô tả | Tham số hoặc rule điều khiển hành vi nào |
| Phân hệ/quy trình | P2P, O2C, Inventory, R2R, FA, HR hoặc phân hệ khác |
| Loại cấu hình | Global, legal entity, site, role, workflow, report, integration |
| Giá trị chuẩn | Giá trị được phê duyệt hoặc reference tới artifact |
| Giá trị theo đơn vị | Các biến thể được phép, phạm vi và lý do |
| Owner | Chủ nghiệp vụ, data owner hoặc technical owner |
| Approver | Vai trò được quyền phê duyệt thay đổi |
| Phiên bản/hiệu lực | Version, ngày bắt đầu/kết thúc và môi trường |
| Dependency | Cấu hình, extension, API, report hoặc role liên quan |
| Evidence | Change ID, test ID, release ID và log |
| Vòng đời | Draft, approved, deployed, deprecated, retired |

Cấu hình dùng chung và cấu hình theo pháp nhân/site nên có ranh giới rõ. Không tạo một tham số “local override” mà không giới hạn ai được dùng, đơn vị nào áp dụng và khi nào hết hiệu lực.

### 4.2. Cấu hình phân tầng

Tùy sản phẩm, có thể quản lý cấu hình theo thứ tự:
1. **Global baseline:** quy tắc và cấu hình dùng chung.
2. **Country/legal entity:** tham số theo quốc gia/pháp nhân.
3. **Site/warehouse/business unit:** biến thể vận hành được phép.
4. **User/role:** ngôn ngữ, hiển thị, quyền và phạm vi truy cập cá nhân.
5. **Runtime/environment:** endpoint, feature toggle, secret reference và tham số môi trường.

Không phải cấu hình nào cũng nên override ở mọi tầng. Ví dụ, người dùng có thể đổi ngôn ngữ hiển thị nhưng không tự đổi tài khoản GL hoặc rule phê duyệt. Tầng override phải được thiết kế theo **phân loại rủi ro và quyền sở hữu**, không phải mở toàn quyền cho tiện.

### 4.3. Source of truth và version hóa

Nguồn chuẩn có thể là:
- Configuration export/package được sản phẩm hỗ trợ.
- Kho version control cho script, mapping, extension và artifact.
- Configuration management database/catalog hoặc repository nội bộ.
- Change record liên kết đến bản cấu hình đã được phê duyệt.

Mỗi release cần có snapshot hoặc cách tái tạo trạng thái cấu hình. Nếu sản phẩm không cho export toàn bộ cấu hình, cần tài liệu hóa phần không thể tự động trích xuất và quy trình kiểm tra thủ công.

Không lưu mật khẩu, token, private key hoặc secret trực tiếp trong file cấu hình, ticket, log hay kho mã. Chỉ lưu tham chiếu tới secret manager hoặc cơ chế quản lý bí mật được phê duyệt.

### 4.4. Configuration drift

**Configuration drift** là chênh lệch giữa cấu hình thực tế và baseline/package được phê duyệt. Nguồn gây drift thường là:
- Admin sửa production trực tiếp.
- Cấu hình được copy giữa các entity nhưng thiếu tham số.
- Hotfix hoặc vendor patch thay đổi giá trị.
- Một local override hết hạn nhưng chưa được gỡ.
- Release pipeline bỏ qua package hoặc áp dụng sai thứ tự.
- Tài liệu đã cập nhật nhưng cấu hình chưa triển khai, hoặc ngược lại.

Cách kiểm soát:
1. Lưu baseline và manifest theo entity/môi trường.
2. Xác định danh mục tham số được phép khác nhau.
3. So sánh snapshot thực tế với baseline theo lịch.
4. Phân loại drift thành approved variance, expired exception, unauthorized change hoặc vendor-managed change.
5. Tạo ticket khắc phục, owner, thời hạn và mức rủi ro.
6. Đưa khác biệt hợp lệ vào package/version tiếp theo.
7. Rà soát quyền admin và audit log định kỳ.

Khác biệt đã được phê duyệt không phải drift trái phép. Nhưng nếu không có ID, lý do, owner và ngày hết hạn, tổ chức không thể chứng minh nó đang được quản trị.

## 5. Quản lý dữ liệu cấu hình và master data

Cấu hình và master data có thể ảnh hưởng lẫn nhau nhưng cần kiểm soát riêng.

### 5.1. Quy trình thay đổi master data

Một quy trình cơ bản:
1. Người có thẩm quyền gửi yêu cầu tạo/sửa/khóa dữ liệu.
2. Data steward kiểm tra đầy đủ, trùng lặp, format và bằng chứng.
3. Owner nghiệp vụ phê duyệt theo loại đối tượng và mức rủi ro.
4. Người được phân quyền thực hiện thay đổi.
5. Hệ thống ghi audit và ngày hiệu lực.
6. Các hệ thống liên quan nhận dữ liệu theo interface contract.
7. Chạy kiểm tra chất lượng và đối soát.
8. Đóng yêu cầu và lưu bằng chứng.

Ví dụ thay đổi tài khoản ngân hàng nhà cung cấp cần xác minh độc lập theo chính sách chống gian lận; không nên cho người tạo nhà cung cấp tự thay tài khoản và tự duyệt thanh toán.

### 5.2. Master data và configuration có thể tạo ra tác động khác nhau

| Thay đổi | Loại | Kiểm soát cần cân nhắc |
|---|---|---|
| Tạo mã nhà cung cấp mới | Master data | Kiểm tra trùng, thông tin pháp lý, owner và phê duyệt |
| Đổi nhóm tài khoản mặc định của nhà cung cấp | Master/configuration rule tùy thiết kế | Đánh giá ảnh hưởng AP/GL, giao dịch mở và mapping |
| Thêm kho mới | Master data + cấu hình tổ chức | Phân quyền, vị trí, quy tắc tồn, tích hợp WMS và báo cáo |
| Đổi ngưỡng duyệt PO | Configuration/policy | Process owner, SoD, test ranh giới và giao dịch đang chờ |
| Thêm trạng thái chứng từ mới | Thay đổi cấu hình/extension | Workflow, API, report, migration và regression |
| Thêm đơn vị tính | Reference/master data | Quy đổi, định mức, giá vốn, nhập xuất và báo cáo |

### 5.3. Hiệu lực và giao dịch đang mở

Mỗi thay đổi cần xác định:
- Có hiệu lực ngay hay từ ngày/kỳ nào?
- Giao dịch đã tạo nhưng chưa duyệt dùng rule cũ hay mới?
- Giao dịch đã duyệt nhưng chưa nhận hàng có phải đánh giá lại?
- Báo cáo lịch sử có được tính lại không?
- Hệ thống vệ tinh đã nhận bản ghi cũ có cần event cập nhật không?

Không tự động áp dụng quy tắc mới lên toàn bộ giao dịch lịch sử nếu chưa đánh giá tác động kế toán, audit và vận hành.

## 6. Quản lý extension và thành phần mở rộng

### 6.1. Extension lifecycle

Một extension nên được quản lý như một sản phẩm phần mềm nhỏ:
- Có business owner và technical owner.
- Có mục tiêu, phạm vi, người dùng và tiêu chí thành công.
- Có source code hoặc artifact được lưu trữ theo quyền sở hữu đã thỏa thuận.
- Có version, dependency và ma trận tương thích.
- Có test suite, pipeline phát hành và security review.
- Có monitoring, runbook, support tier và quy trình sunset.

Không triển khai extension chỉ vì một demo thành công. Phải chứng minh nó đáp ứng kịch bản thực tế, quyền, dữ liệu, tải và cách vận hành khi lỗi.

### 6.2. Extension point và API contract

Trước khi xây hoặc sửa extension, cần xác minh:
- Extension point/API có được nhà cung cấp công bố và hỗ trợ không?
- Có versioning và chính sách deprecation không?
- Có giới hạn payload, rate, timeout, concurrency hoặc execution time không?
- Extension chạy đồng bộ hay bất đồng bộ; transaction boundary ở đâu?
- Có thể retry không; cơ chế idempotency dùng khóa nào?
- Có quyền đọc/ghi dữ liệu theo least privilege không?
- Có môi trường sandbox và công cụ test tương thích không?
- Nhà cung cấp chịu trách nhiệm đến đâu khi nâng phiên bản?

Nếu chỉ có cách truy cập trực tiếp bảng nội bộ hoặc hook không công bố, phải ghi rõ rủi ro hỗ trợ và tương thích. Không mặc định một cơ chế “đã chạy được” là được phép dùng trong production.

### 6.3. Catalog extension

| Trường | Nội dung |
|---|---|
| Extension ID/name | Mã và tên thành phần |
| Business purpose | Gap/nghiệp vụ được giải quyết |
| Owner | Process owner và technical owner |
| Runtime/location | ERP native, platform extension, middleware hay external service |
| Version/dependencies | Extension version, ERP build, library/API contract |
| Data ownership | Dữ liệu nào đọc/ghi, nguồn chuẩn ở đâu |
| Security | Service account, scope, secret reference, audit |
| Performance | Volume, latency, timeout, concurrency và giới hạn |
| Monitoring | Log, metrics, alert, dashboard và health check |
| Test evidence | Unit, contract, E2E, security, performance, upgrade |
| Support | L1/L2/L3, vendor/SI, SLA, escalation |
| Lifecycle | Active, deprecated, replacement, retirement date |

### 6.4. Không để extension trở thành “hộp đen”

Bàn giao tối thiểu:
- Kiến trúc và sơ đồ luồng dữ liệu.
- Source/build artifact và hướng dẫn build/deploy theo hợp đồng.
- API/event contract, mapping và ví dụ payload đã ẩn danh.
- Cấu hình, dependency, license và version.
- Test suite và expected results.
- Monitoring, runbook, lỗi đã biết và cách xử lý.
- Quyền sở hữu, quyền truy cập, trách nhiệm bảo trì và exit plan.

Nếu chỉ nhà thầu biết cách restart hoặc sửa extension, doanh nghiệp đang có rủi ro phụ thuộc nhân sự/nhà cung cấp.

## 7. Quản lý tích hợp khi thay đổi ERP

Thay đổi cấu hình hoặc extension thường ảnh hưởng interface. Một field mới trong đơn mua có thể làm WMS, BI hoặc ứng dụng di động không đọc được payload.

### 7.1. Interface inventory

Mỗi kết nối cần ghi:
- Interface ID, nguồn, đích, business event và owner hai phía.
- Kiểu kết nối: API, event, message queue, file, batch hoặc database connector được hỗ trợ.
- Contract/schema version và mapping.
- Xác thực, mã hóa, quyền và quản lý secret.
- Tần suất, volume, latency, SLA và lịch batch.
- Retry, timeout, idempotency, ordering và dead-letter handling.
- Monitoring, correlation ID, alert và đối soát.
- Môi trường test, test data, lịch release và dependency.

### 7.2. Nguyên tắc thay đổi interface

- Không đổi tên/trường/kiểu dữ liệu mà không đánh giá consumer.
- Ưu tiên thay đổi tương thích ngược; nếu breaking change, version hóa contract và lập lịch chuyển consumer.
- Không dùng HTTP 200 hoặc thông điệp “received” làm bằng chứng nghiệp vụ đã post thành công.
- Retry phải chống tạo giao dịch trùng.
- Event phải có correlation ID/business key để truy vết.
- Xử lý event đến sai thứ tự hoặc đến muộn theo quy tắc được thiết kế.
- Reconcile số lượng, tổng giá trị và trạng thái nguồn–đích.
- Khi lỗi, có người sở hữu queue và quy trình reprocess được kiểm soát.

### 7.3. Ví dụ thay đổi payload

Payload minh họa trước thay đổi:

~~~json
{
  "purchaseOrderId": "PO-10021",
  "supplierId": "SUP-010",
  "amount": 125000000,
  "currency": "VND",
  "status": "APPROVED"
}
~~~

Bản mới bổ sung cost center và approval state:

~~~json
{
  "purchaseOrderId": "PO-10021",
  "supplierId": "SUP-010",
  "amount": 125000000,
  "currency": "VND",
  "status": "PENDING_REAPPROVAL",
  "costCenter": "CC-020",
  "approvalVersion": 2
}
~~~

Trước phát hành phải xác minh:
- WMS có bỏ qua field mới hay từ chối payload?
- Consumer có hiểu trạng thái PENDING_REAPPROVAL không?
- Đơn đã gửi trước thay đổi được xử lý thế nào?
- Có thể phát lại event mà không tạo lệnh kho trùng không?
- Báo cáo và đối soát có phản ánh đúng trạng thái mới không?

Nếu WMS chưa hỗ trợ version mới, có thể cần adapter tương thích hoặc lộ trình chuyển consumer. Không âm thầm gửi trạng thái mới cho một consumer chưa được kiểm thử.

## 8. Quy trình change management sau go-live

### 8.1. Các loại change

| Loại | Ví dụ | Quy trình |
|---|---|---|
| **Standard change** | Thay tham số đã định nghĩa, ít rủi ro, có script và test lặp lại | Quy trình chuẩn đã được phê duyệt trước; ghi nhận thực hiện và kiểm tra |
| **Normal change** | Đổi workflow, thêm extension, sửa interface hoặc báo cáo quan trọng | Impact assessment, phê duyệt, test, release và hậu kiểm |
| **Emergency change** | Lỗi bảo mật, sai dữ liệu tài chính, gián đoạn quy trình trọng yếu | Containment, phê duyệt khẩn có thẩm quyền, test an toàn tối thiểu, triển khai và hậu kiểm |
| **Data change** | Sửa master data, mapping, reference data hoặc dữ liệu chuyển tiếp | Data governance, kiểm tra/duyệt, audit và đối soát |
| **Vendor-managed change** | Patch hoặc upgrade do nhà cung cấp phát hành | Đánh giá release note, compatibility, sandbox test, readiness và lịch triển khai |
| **Process change** | Thay chính sách, vai trò, bước nghiệp vụ hoặc SLA | Process owner, policy approval, UAT, SOP và đào tạo |

Không được dùng nhãn Standard để rút ngắn một thay đổi có ảnh hưởng đến GL, quyền, tồn kho hoặc nghĩa vụ pháp lý. Phân loại phải dựa trên tiêu chí rủi ro được tổ chức phê duyệt.

### 8.2. Luồng thay đổi chuẩn

1. **Ghi nhận yêu cầu:** tạo Change ID, requester, lý do, entity, module, version và mức khẩn.
2. **Phân loại:** config, data, extension, integration, infrastructure, vendor patch hoặc process change.
3. **Xác minh hiện trạng:** tái hiện lỗi hoặc chứng minh nhu cầu; kiểm tra baseline, policy và giao dịch mẫu.
4. **Impact assessment:** quy trình, dữ liệu, API, quyền, báo cáo, NFR, migration, vận hành và các đơn vị bị ảnh hưởng.
5. **Thiết kế phương án:** cấu hình, extension, tích hợp, thay đổi quy trình, workaround hoặc hoãn.
6. **Estimate và phê duyệt:** công sức, chi phí, rủi ro, downtime, owner và thẩm quyền.
7. **Build/configure:** thực hiện trong môi trường được phép, lưu artifact và version.
8. **Test:** unit, contract, regression, SIT, UAT, security, performance và data reconciliation theo ảnh hưởng.
9. **Release readiness:** tài liệu, runbook, monitoring, backup/rollback, lịch freeze và support.
10. **Deploy:** theo kế hoạch, ghi phiên bản thực tế và kết quả.
11. **Post-implementation review:** theo dõi, đối soát, đóng defect và xác nhận mục tiêu.
12. **Close:** cập nhật catalog, architecture record, SOP, manifest và knowledge base.

### 8.3. Change request template

| Trường | Nội dung |
|---|---|
| Change ID/title | Mã và tên duy nhất |
| Requester / owner | Người yêu cầu, process owner, technical owner |
| Current state | Hành vi hiện tại, version, môi trường, cấu hình |
| Desired outcome | Kết quả mong muốn, trigger, ngoại lệ và tiêu chí đo |
| Classification/severity | Standard, normal, emergency, data, vendor hoặc process |
| Business justification | Bắt buộc, giảm rủi ro, tăng hiệu quả hoặc nhu cầu mới |
| Impacted components | ERP module, config, data, extension, API, report, security |
| Impacted entities | Pháp nhân, site, môi trường, đơn vị đang UAT/production |
| Proposed solution | Cách xử lý, phương án thay thế và lý do |
| Cost/schedule | Estimate, budget, dependency, downtime |
| Test plan/evidence | Test IDs, expected result, môi trường và owner |
| Release/recovery | Target version, deploy window, rollback/forward-fix |
| Approvals | Người phê duyệt và điều kiện |
| Closure | Actual result, residual risk, tài liệu cập nhật |

## 9. Đánh giá tác động và mức rủi ro

### 9.1. Sáu chiều impact assessment

| Chiều | Câu hỏi |
|---|---|
| Quy trình | Có thay đổi trạng thái, vai trò, phê duyệt, giao dịch mở hoặc điểm bàn giao không? |
| Dữ liệu | Có đổi field, ID, mapping, master data, kỳ, số dư hoặc lịch sử không? |
| Tích hợp | Consumer nào bị ảnh hưởng; có thay API/event/schema, retry hoặc batch không? |
| Bảo mật/kiểm soát | Có đổi role, SoD, audit, quyền admin, truy cập dữ liệu nhạy cảm không? |
| Kiến trúc/phiên bản | Có phụ thuộc ERP build, extension, vendor API, middleware hoặc database không? |
| Vận hành | Có downtime, tăng tải, đổi runbook, ca trực, SLA, backup/DR hay hỗ trợ không? |

### 9.2. Ma trận mức rủi ro tham khảo

| Mức | Đặc điểm | Phê duyệt/kiểm thử |
|---|---|---|
| **Thấp** | Thay đổi hiển thị hoặc tham số ít ảnh hưởng, có cách hoàn tác rõ | Owner nghiệp vụ và admin được ủy quyền; smoke test và kiểm tra sau thay đổi |
| **Trung bình** | Workflow hoặc báo cáo một phân hệ, có ảnh hưởng người dùng và dữ liệu nhưng phạm vi kiểm soát được | Process owner + IT/QA; regression theo dependency và UAT khi cần |
| **Cao** | Posting, quyền, interface, master data quan trọng, nhiều entity hoặc giao dịch mở | Design authority/change board, security/data/finance; SIT/UAT và reconciliation |
| **Nghiêm trọng** | Có nguy cơ mất dữ liệu, bypass kiểm soát, sai sổ, gián đoạn diện rộng hoặc rủi ro pháp lý | Gate riêng, lãnh đạo/owner có thẩm quyền; containment, test toàn diện phù hợp và quyết định go/no-go |

Mức rủi ro phải được định nghĩa theo chính sách tổ chức. Có thể dùng xác suất × ảnh hưởng để ưu tiên, nhưng không quy điểm tổng thành sự cho phép tự động. Vi phạm gate bắt buộc về bảo mật, tài chính, dữ liệu hoặc pháp lý không được bù bằng điểm rủi ro trung bình.

### 9.3. Thay đổi cần xem xét giao dịch đang mở

Ví dụ thay ngưỡng duyệt hoặc trạng thái chứng từ:
- Đơn đang nháp có dùng rule mới khi gửi duyệt không?
- Đơn đã duyệt nhưng chưa nhận hàng có cần đánh giá lại?
- Đơn đã gửi sang WMS nhưng chưa phản hồi có phải đồng bộ lại?
- Đơn đã nhận một phần hoặc đã ghi AP/GL có được giữ nguyên?
- Queue event đang chờ sẽ được xử lý theo contract version nào?
- Báo cáo kỳ đã chốt có thay đổi hồi tố không?

Lập danh sách giao dịch mở, event đang chờ và owner xử lý. Không gửi lại hàng loạt message khi chưa đối chiếu trạng thái đích vì có thể tạo lệnh trùng.

## 10. Quản lý môi trường và promotion

### 10.1. Các môi trường thông thường

| Môi trường | Mục đích | Quy tắc |
|---|---|---|
| **Development** | Cấu hình, phát triển extension, unit test | Dữ liệu tổng hợp/ẩn danh; không kết nối production ngoài kiểm soát |
| **SIT/Integration** | Kiểm thử nhiều phân hệ và hệ thống vệ tinh | Endpoint test, account test, contract version đại diện |
| **UAT** | Người dùng xác nhận nghiệp vụ và kiểm soát | Data fixture đã duyệt, expected results, evidence và sign-off |
| **Pre-production/Staging** | Diễn tập release/cutover gần production | Cấu hình, topology và volume đại diện; quyền truy cập hạn chế |
| **Production** | Giao dịch thật | Chỉ release đã phê duyệt, monitoring và support sẵn sàng |

Một số ERP SaaS không cho khách hàng quản lý nhiều môi trường theo cách truyền thống. Khi đó, dùng sandbox/tenant/preview environment do vendor cung cấp và xác định giới hạn dữ liệu, lịch refresh, version và quyền.

### 10.2. Promotion giữa môi trường

Không sửa cấu hình độc lập ở từng môi trường nếu có cách tạo package và promote được hỗ trợ. Luồng tham khảo:
1. Tạo artifact trong Dev.
2. Review và kiểm tra dependency.
3. Promote cùng artifact/config package sang SIT.
4. Chạy test tích hợp, security và regression.
5. Promote sang UAT, người dùng ký kết quả.
6. Diễn tập triển khai tại staging/pre-prod.
7. Phê duyệt release và triển khai production.
8. So sánh cấu hình thực tế với manifest và chạy smoke test.

Giá trị theo môi trường như endpoint, secret, tenant ID và account cần được quản lý riêng bằng cơ chế an toàn. Không copy secret production vào Dev/UAT.

### 10.3. Configuration parity

Môi trường kiểm thử cần đủ tương đồng với production về:
- Phiên bản ERP, extension, interface contract.
- Cấu hình nghiệp vụ và cấu trúc tổ chức.
- Role, SoD và quyền service account.
- Middleware, network path, authentication và certificate.
- Volume dữ liệu, batch schedule và job.
- Báo cáo, logging, monitoring và timezone.

Không phải lúc nào cũng có thể sao chép production hoàn toàn; mọi khác biệt phải được ghi và đánh giá ảnh hưởng đến kết quả test. UAT trên một môi trường thiếu WMS integration không chứng minh được luồng kho đầu-cuối đã đạt.

## 11. Kiểm thử trước và sau thay đổi

### 11.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| Unit/component | Rule, validation, mapping đơn lẻ | Giá trị đơn mua vượt ngưỡng phải đi đúng workflow |
| Contract/API | Payload, schema, authentication, lỗi và version | WMS nhận trạng thái mới; consumer cũ được xử lý theo lộ trình |
| Regression | Chức năng hiện có không bị hỏng | Tạo PO, nhận hàng, hóa đơn, thanh toán |
| SIT end-to-end | Luồng liên phòng ban và hệ thống | P2P từ yêu cầu đến AP/GL và báo cáo |
| UAT | Người dùng xác nhận kết quả và khả năng vận hành | Key user thử đơn thường, ngoại lệ, ủy quyền |
| Security/SoD | Quyền tối thiểu và kiểm soát | Người lập không tự duyệt; user khác entity không xem dữ liệu |
| Performance | Tải, latency, batch và đóng kỳ | Ứng dụng workflow trong giờ cao điểm |
| Resilience/recovery | Timeout, retry, mất kết nối và phục hồi | Message gửi lặp không tạo đơn trùng |
| Data/reconciliation | Dữ liệu và số liệu không mất/sai | Sổ phụ, GL, tồn kho, báo cáo trước/sau |
| Operational acceptance | Hỗ trợ có thể vận hành | Alert, dashboard, runbook và escalation |

### 11.2. Chọn phạm vi regression theo dependency

Không phải thay đổi nào cũng cần chạy lại toàn bộ hệ thống, nhưng phạm vi regression phải dựa trên dependency map:
- Thay đổi workflow mua hàng: kiểm tra quyền, PO, nhận hàng, AP, báo cáo và WMS nếu liên quan.
- Thay đổi CoA/mapping: kiểm tra posting, AR/AP, GL, trial balance, báo cáo và migration.
- Thay đổi API kho: kiểm tra order, reservation, pick/ship, tồn khả dụng, queue và đối soát.
- Thay đổi role: kiểm tra cả người được phép và người bị chặn, quyền xem/xuất dữ liệu.
- Thay đổi report: xác nhận nguồn, filter, công thức, kỳ và quyền; không chỉ kiểm tra màn hình hiển thị.

### 11.3. Negative test bắt buộc khi có kiểm soát

Thử:
- Người không có quyền thực hiện hành động.
- Người tạo tự duyệt khi chính sách cấm.
- Giao dịch vượt hạn mức hoặc thiếu dữ liệu bắt buộc.
- API gọi trực tiếp bỏ qua UI.
- Gửi message trùng hoặc sai thứ tự.
- Timeout giữa hai hệ thống và retry.
- Chứng từ đã post hoặc kỳ đã khóa.
- Sửa/hủy/hoàn giao dịch sau phê duyệt.
- Người dùng khác pháp nhân truy cập dữ liệu.
- Dữ liệu lịch sử thiếu trường mới.

Một test thành công chỉ chứng minh luồng đó; phải lưu cả test bị từ chối đúng để chứng minh kiểm soát thực sự được cưỡng chế.

## 12. Release, triển khai và khôi phục

### 12.1. Release readiness

Trước khi triển khai, xác nhận:
- Change ID, version nguồn/đích và artifact đã được duyệt.
- Phạm vi entity, user, module và interface rõ.
- Test result đạt và defect còn mở được xử lý đúng thẩm quyền.
- Dữ liệu/migration và giao dịch đang mở có kế hoạch.
- Monitoring, alert, runbook, support và escalation đã sẵn sàng.
- Backup, recovery, rollback hoặc forward-fix được đánh giá.
- Lịch deploy không xung đột kỳ đóng sổ, kiểm kê hoặc mùa cao điểm.
- Người dùng và các hệ thống phụ thuộc đã được thông báo.
- Manifest và release note đã được cập nhật.

### 12.2. Chiến lược triển khai

| Cách triển khai | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| **Big bang trong cửa sổ bảo trì** | Thay đổi đồng bộ, thời gian downtime có thể chấp nhận | Cutover dài, phụ thuộc nhiều hệ thống, rollback khó |
| **Theo wave/entity** | Nhiều pháp nhân/site, có thể kiểm soát phiên bản và tương thích | Nhiều version cùng tồn tại, phải có manifest và compatibility |
| **Canary/pilot** | Có thể bật trước cho nhóm nhỏ hoặc tenant thử nghiệm | Cần giới hạn phạm vi, đo kết quả và tiêu chí mở rộng |
| **Feature flag** | Sản phẩm hỗ trợ bật/tắt hành vi có kiểm soát | Flag phải có owner, trạng thái, quyền, thời hạn và kế hoạch xóa |
| **Blue/green hoặc deployment song song** | Kiến trúc/hạ tầng hỗ trợ hai môi trường và chuyển traffic | Dữ liệu giao dịch, đồng bộ và chuyển trạng thái phải được thiết kế |
| **Rolling release** | Thành phần độc lập có khả năng tương thích nhiều phiên bản | Consumer/producer version skew và event schema |

Không giả định ERP truyền thống hỗ trợ canary, feature flag hoặc blue/green. Chỉ dùng khi sản phẩm, hạ tầng và nhà cung cấp hỗ trợ; nếu không, chọn phương pháp release thực tế và kiểm soát được.

### 12.3. Rollback và forward-fix

Rollback phù hợp khi:
- Có thể phục hồi trạng thái trước mà không làm mất giao dịch hợp lệ.
- Dữ liệu/schema chưa bị biến đổi không thể đảo ngược.
- Các hệ thống tích hợp có thể quay về contract cũ.
- Đã diễn tập backup/restore và xác định thời gian phục hồi.

Forward-fix phù hợp khi:
- Giao dịch đã ghi vào sổ hoặc dữ liệu đã được consumer xử lý.
- Schema migration không thể đảo an toàn.
- Việc quay lại version cũ làm mất dữ liệu mới.
- Cần sửa tiếp và đối soát thay vì khôi phục nguyên trạng.

Quyết định phải dựa trên transaction boundary và khả năng phục hồi thực tế. Không ghi “rollback được” trong runbook nếu chưa diễn tập hoặc không có bằng chứng.

### 12.4. Post-implementation review

Sau release:
1. Kiểm tra service health, log, queue, batch và alert.
2. Chạy smoke test theo quy trình.
3. Đối soát giao dịch và số liệu nguồn–đích.
4. Theo dõi incident, performance và phản hồi key user.
5. Xác nhận SOP, training và quyền đúng.
6. Ghi defect phát sinh, root cause và corrective action.
7. Đóng change khi tiêu chí thành công đạt và residual risk được chấp nhận.

## 13. Quản lý thay đổi khẩn cấp

Emergency change áp dụng khi chờ quy trình thường có thể làm tăng rủi ro tức thời, ví dụ:
- Lỗ hổng bảo mật đang bị khai thác hoặc tài khoản đặc quyền bị lộ.
- Giao dịch có nguy cơ ghi trùng hoặc sai sổ ở phạm vi trọng yếu.
- Workflow cho phép bỏ qua kiểm soát thanh toán.
- Tích hợp gây mất hoặc nhân đôi lệnh xuất hàng.
- ERP ngừng hoạt động ảnh hưởng quy trình thiết yếu.

### 13.1. Quy trình khẩn cấp

1. Xác định sự cố, phạm vi, dữ liệu và quy trình bị ảnh hưởng.
2. Kích hoạt incident management và người chỉ huy xử lý.
3. Containment theo quyền: giới hạn chức năng, khóa account, dừng queue hoặc chuyển sang quy trình dự phòng đã phê duyệt.
4. Bảo toàn log, dữ liệu và chứng từ; không xóa dấu vết.
5. Xác định thay đổi tối thiểu để giảm rủi ro.
6. Lấy phê duyệt khẩn theo chính sách, ghi người duyệt và lý do.
7. Thực hiện kiểm tra an toàn phù hợp trước triển khai.
8. Triển khai trong cửa sổ khẩn, giám sát và đối soát.
9. Hậu kiểm, hoàn thiện test, tài liệu và release note.
10. Đưa hotfix vào baseline/nhánh được hỗ trợ hoặc retire sau khi có bản chính thức.

Emergency không có nghĩa bỏ qua kiểm soát. Nó thay đổi tốc độ và phạm vi quy trình phê duyệt theo chính sách, nhưng vẫn phải giữ bằng chứng và hậu kiểm.

### 13.2. Containment và sửa triệt để

Ví dụ lỗi người dùng có thể duyệt đơn của chính mình:
- Containment: tạm thu hồi quyền duyệt tương ứng hoặc chuyển duyệt sang người độc lập theo phương án được phê duyệt.
- Sửa triệt để: điều chỉnh role/workflow và kiểm thử UI/API.
- Hậu kiểm: truy xuất các đơn đã duyệt trong thời gian lỗi, đánh giá giao dịch và xử lý theo quy trình kiểm soát.
- Phòng ngừa: thêm negative test và cảnh báo nếu cấu hình drift.

Không chỉ sửa code rồi đóng incident; cần đánh giá dữ liệu và giao dịch đã bị ảnh hưởng.

## 14. Vận hành và hỗ trợ cấu hình/extension sau triển khai

### 14.1. Mô hình hỗ trợ nhiều lớp

| Lớp | Trách nhiệm |
|---|---|
| **L1 – Service desk/key user** | Tiếp nhận, phân loại, kiểm tra hướng dẫn, thu thập thông tin và xử lý thao tác được phép |
| **L2 – Functional/ERP admin/data/integration** | Phân tích quy trình, cấu hình, quyền, mapping, queue và đối soát |
| **L3 – Developer/SI/vendor** | Sửa extension, API, lỗi sản phẩm, tương thích phiên bản và vấn đề kiến trúc |
| **Process owner** | Quyết định ngoại lệ nghiệp vụ, chính sách và chấp nhận rủi ro theo quyền |
| **Security/internal control** | Rà quyền đặc biệt, SoD, audit và sự cố dữ liệu |
| **Service owner/operations** | SLA, monitoring, capacity, release calendar và báo cáo dịch vụ |

Cần có RACI và ranh giới hỗ trợ rõ. Ticket “ERP không chạy” phải được phân loại thành lỗi người dùng, dữ liệu, cấu hình, tích hợp, nền tảng hay sản phẩm để giao đúng nhóm.

### 14.2. Runbook tối thiểu

Một runbook nên ghi:
- Triệu chứng và điều kiện kích hoạt.
- Hệ thống, phiên bản, module và quy trình liên quan.
- Cách kiểm tra an toàn, log/metric/dashboard cần xem.
- Các hành động được phép theo vai trò.
- Hành động bị cấm hoặc cần phê duyệt.
- Cách xử lý queue, retry và reconciliation.
- Điều kiện escalation và người trực.
- Cách khôi phục, thông báo và đóng sự cố.
- Bằng chứng cần lưu và cách cập nhật knowledge base.

### 14.3. Chỉ số vận hành

| KPI | Định nghĩa cần chốt | Ý nghĩa |
|---|---|---|
| Change success rate | Change không gây incident/rollback trong cửa sổ đo / tổng change đã triển khai | Chất lượng thay đổi; cần phân loại severity |
| Change lead time | Thời gian từ hồ sơ đủ đến triển khai | Khả năng đáp ứng nhu cầu |
| Emergency change rate | Tỷ lệ thay đổi khẩn cấp trên tổng change | Dấu hiệu kế hoạch hoặc chất lượng có vấn đề nếu tăng kéo dài |
| Configuration drift count | Số sai khác chưa được phê duyệt hoặc quá hạn | Mức tuân thủ baseline |
| Integration failure/aging | Số event lỗi và tuổi queue | Khả năng phát hiện, xử lý và đối soát |
| MTTR | Thời gian trung bình khôi phục theo quy ước | Khả năng phục hồi dịch vụ |
| Regression pass rate | Case đạt / case đã chạy | Chất lượng test; không tính blocked/not run là pass |
| Extension incident rate | Sự cố do extension theo kỳ và mức độ ảnh hưởng | Độ ổn định của phần mở rộng |
| Access review completion | Tỷ lệ quyền được rà soát đúng hạn | Kiểm soát đặc quyền và SoD |
| Reconciliation exception | Số lượng/giá trị chênh lệch chưa giải thích | Tính toàn vẹn dữ liệu |

Không tối ưu một KPI đơn lẻ. Ví dụ giảm change lead time bằng cách bỏ UAT có thể làm change success rate và chất lượng dữ liệu xấu đi.

## 15. Tình huống thực hành: thay đổi workflow mua hàng sau go-live

### 15.1. Bối cảnh giả định

Một doanh nghiệp đã go-live ERP cho mua hàng, kho và kế toán. Sau ba tháng, process owner muốn thay đổi quy tắc duyệt đơn mua:
- Đơn dưới 50 triệu đồng: trưởng bộ phận duyệt.
- Đơn từ 50 triệu đến dưới 200 triệu đồng: trưởng bộ phận và trưởng mua hàng duyệt.
- Đơn từ 200 triệu đồng trở lên: thêm giám đốc tài chính duyệt.
- Người tạo đơn không được tự duyệt.
- Nếu thay đổi tổng giá trị hoặc cost center sau khi duyệt, đơn phải quay lại trạng thái chờ duyệt theo rule mới.
- WMS chỉ được nhận lệnh xử lý khi PO đã Approved.
- Báo cáo cần thể hiện đơn Pending Reapproval và thời gian chờ.

Giả định ERP hỗ trợ workflow configuration và có API được công bố để gửi trạng thái đơn mua sang WMS. Không giả định mọi sản phẩm đều có cùng chức năng; đây là bài tập để lập phương án quản trị.

### 15.2. Phân loại thay đổi và impact assessment

| Thành phần | Phân loại | Ảnh hưởng cần đánh giá |
|---|---|---|
| Hạn mức duyệt | Configuration/policy | Process owner, pháp nhân, tiền tệ quy đổi và test ranh giới |
| Trạng thái Pending Reapproval | Configuration hoặc extension tùy sản phẩm | Workflow, report, API enum, giao dịch mở |
| Quy tắc người tạo không tự duyệt | Configuration/security control | Role, SoD, negative test UI/API |
| Thay đổi cost center/tổng tiền | Business rule | Xác định trường trọng yếu, version approval và reapproval |
| WMS chỉ nhận PO Approved | Integration contract/business rule | Consumer, retry, event order, đơn đã gửi và reconciliation |
| Báo cáo pending | Report configuration/development | Định nghĩa KPI, nguồn trạng thái, filter, quyền và lịch refresh |

### 15.3. Change plan

1. Process owner phê duyệt policy, ngưỡng, cách quy đổi và trường nào làm mất hiệu lực phê duyệt.
2. BA ghi kịch bản thường, vượt ngưỡng, sửa đơn, ủy quyền, hủy và nhận hàng một phần.
3. Solution architect xác minh workflow và API extension point được hỗ trợ.
4. Data/integration owner xác định trạng thái, payload, event ID và cách xử lý giao dịch đang chờ.
5. ERP admin cấu hình trong Dev, lưu snapshot và version.
6. QA chạy unit, security/SoD, contract API, SIT và regression.
7. Key user UAT theo role thực tế; tài chính và kho xác nhận tác động liên phòng ban.
8. Release manager xác định cửa sổ triển khai, open transactions, communication và runbook.
9. Deploy theo phê duyệt; đối soát PO ERP với trạng thái WMS, báo cáo và audit.
10. Theo dõi hypercare, incident và thời gian chờ duyệt; đóng change khi tiêu chí đạt.

### 15.4. Test case và expected results

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| CFG-PO-01 | Đơn 40 triệu do nhân viên A tạo | Chỉ trưởng bộ phận có quyền duyệt |
| CFG-PO-02 | Đơn 100 triệu | Cần trưởng bộ phận và trưởng mua hàng |
| CFG-PO-03 | Đơn 250 triệu | Cần thêm giám đốc tài chính |
| CFG-PO-04 | Người tạo thử tự duyệt | Bị chặn và có audit |
| CFG-PO-05 | Sửa tổng tiền sau duyệt làm vượt ngưỡng | Chuyển Pending Reapproval và chạy đúng tuyến mới |
| CFG-PO-06 | Sửa cost center sau duyệt | Reapproval theo policy, lưu giá trị trước/sau |
| CFG-PO-07 | WMS nhận PO Pending Reapproval | Không tạo lệnh xử lý kho |
| CFG-PO-08 | Event gửi trùng sau timeout | Không tạo PO/pick trùng |
| CFG-PO-09 | PO Approved được gửi WMS | Consumer nhận đúng một lệnh và trạng thái được đối soát |
| CFG-PO-10 | Báo cáo chờ duyệt | Hiển thị đúng trạng thái, owner, thời gian và filter |

Ngưỡng trong bài chỉ là giả định. Khi áp dụng thật, phải kiểm tra chính sách tiền tệ, giá trị trước/sau thuế, quy đổi ngoại tệ, phân quyền theo pháp nhân và các trường làm thay đổi rủi ro.

### 15.5. Giao dịch đang mở và release readiness

Trước khi bật rule mới, trích danh sách PO:
- Nháp/chưa gửi duyệt.
- Đang chờ duyệt.
- Đã duyệt nhưng chưa gửi WMS.
- Đã gửi WMS nhưng chưa nhận phản hồi.
- Đã pick/nhận một phần.
- Đã ghi nhận hóa đơn hoặc AP/GL.

Mỗi nhóm cần quy tắc chuyển tiếp. Không gửi lại event hàng loạt nếu chưa xác minh WMS đã nhận lệnh. Nếu trạng thái PO thay đổi, sử dụng cơ chế cập nhật/compensating message được thiết kế, có idempotency và đối soát.

Release chỉ sẵn sàng khi policy và quyền đã ký, test ranh giới đạt, WMS contract test đạt, báo cáo đúng, giao dịch mở được phân loại, runbook và hỗ trợ sẵn sàng. Sau deploy, đối soát số PO theo trạng thái và kiểm tra không có lệnh kho phát sinh từ đơn chưa Approved.

## 16. Quản lý tài liệu và kiến thức vận hành

Mọi thay đổi cần cập nhật tài liệu đúng phiên bản:
- Architecture decision record (ADR) nếu thay đổi quyết định kiến trúc.
- Configuration catalog và snapshot.
- Extension/integration catalog và contract.
- Data dictionary, mapping và ownership.
- Process blueprint, SOP và approval matrix.
- Test suite, expected results và evidence.
- Release note, deployment manifest và compatibility matrix.
- Runbook, monitoring dashboard và escalation.
- Training material, known issues và FAQ.
- Change record, incident và post-implementation review.

Tài liệu phải cho người trực vận hành biết **hệ thống đang ở trạng thái nào, thay đổi nào đã được áp dụng, ai chịu trách nhiệm và cách xử lý khi có lỗi**. Không chỉ lưu slide thiết kế mà thiếu hướng dẫn thao tác hoặc bằng chứng thực thi.

## 17. Bài tập thực hành và tự đối chiếu

### 17.1. Đề bài

Một công ty đang vận hành ERP và có các yêu cầu:
1. Thêm một kho mới và gán cho chi nhánh.
2. Thay đổi rule: PO trên ngưỡng phải có thêm người duyệt.
3. Bổ sung field mã dự án vào payload gửi WMS.
4. Extension hiện tại gọi API cũ; vendor thông báo API đó sẽ ngừng hỗ trợ ở phiên bản tiếp theo.
5. Người dùng yêu cầu sửa trực tiếp một bản ghi PO đã post để thay đổi cost center.
6. Dashboard mua hàng cần hiển thị số PO bị từ chối và thời gian chờ duyệt.

**Yêu cầu:**
- Phân loại từng yêu cầu là master data, configuration, integration, extension, report hay transaction correction.
- Chỉ ra owner và approver cần tham gia.
- Xác định test và bằng chứng trước khi triển khai.
- Nêu yêu cầu nào có thể dùng standard change, yêu cầu nào cần normal change hoặc quy trình điều chỉnh nghiệp vụ.
- Đề xuất cách xử lý API sắp ngừng hỗ trợ và bản ghi PO đã post.

### 17.2. Gợi ý đáp án

| Yêu cầu | Phân loại | Owner/approver và kiểm soát |
|---|---|---|
| Tạo kho mới | Master data + cấu hình tổ chức theo sản phẩm | Data steward/kho, IT; kiểm tra mã, quyền, WMS, tồn đầu và báo cáo |
| Thêm cấp duyệt | Configuration/policy/process | Process owner và finance/procurement; kiểm tra SoD, ngưỡng và giao dịch mở |
| Thêm field dự án vào WMS payload | Integration contract | Integration owner hai phía, kiến trúc và data owner; version schema, contract test, retry |
| API cũ sắp ngừng | Extension lifecycle/vendor change | Technical owner, vendor/SI; đánh giá deprecation, nâng version, sandbox regression và deadline |
| Sửa PO đã post | Transaction correction | Kế toán/process owner; dùng reversal/adjustment hoặc chứng từ theo chính sách, không sửa trực tiếp lịch sử |
| Dashboard PO từ chối/thời gian chờ | Report configuration/development | Report owner/BI, procurement; định nghĩa trạng thái, timestamp, filter và đối soát |

**Test cần có:** tạo kho và phân quyền; PO ngay dưới/ngay trên ngưỡng; người lập tự duyệt; WMS nhận schema cũ/mới; extension gọi API phiên bản mới; retry event; report đối chiếu với dữ liệu nguồn; transaction correction có audit và liên kết chứng từ gốc.

**Standard change** chỉ phù hợp với các thao tác lặp lại, rủi ro thấp, đã có mẫu và được phê duyệt trước (ví dụ tạo kho theo quy trình master data chuẩn nếu chính sách cho phép). Thay workflow, API, extension và report quan trọng cần normal change với impact assessment và test. Sửa PO đã post phải theo quy trình điều chỉnh nghiệp vụ/kế toán phù hợp, không biến thành thao tác admin đơn giản.

## 18. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Sửa trực tiếp production không tạo change record | Không tái tạo được trạng thái, khó audit và nâng cấp | Catalog, approval, version, snapshot và deployment manifest |
| Coi master data là configuration | Sai owner và bỏ kiểm soát dữ liệu | Tách data governance khỏi config/change management |
| Coi cấu hình không cần test | Thay workflow/role có thể chặn hoặc mở sai giao dịch | Test ranh giới, negative, regression và UAT theo ảnh hưởng |
| Dùng API không được hỗ trợ | Extension dễ hỏng khi vendor nâng phiên bản | Dùng contract chính thức, kiểm tra deprecation và compatibility |
| Không có system of record | Nhiều hệ thống ghi đè dữ liệu lẫn nhau | Quy định quyền ghi, nguồn chuẩn và quy tắc đồng bộ |
| Retry tích hợp không chống trùng | Sinh PO, phiếu xuất hoặc journal lặp | Idempotency, correlation ID và reconciliation |
| Không xem xét giao dịch đang mở | Trạng thái cũ và mới bị trộn, dữ liệu lệch | Open transaction inventory và transition rule |
| Chỉ test UI | API có thể bypass kiểm soát | Negative test tại UI, API và batch |
| Không có monitoring/runbook | Sự cố kéo dài, không biết ai xử lý | Service owner, alert, support tier và runbook |
| Ghi “rollback được” nhưng chưa diễn tập | Mất dữ liệu hoặc không phục hồi được | Rehearsal và chọn forward-fix khi rollback không an toàn |
| Không cập nhật tài liệu | Người dùng/support làm theo quy trình cũ | Version hóa SOP, catalog, release note và knowledge base |
| Để extension không có owner | Phụ thuộc một cá nhân/nhà cung cấp | Owner, source, quyền, support, SLA và exit plan |

## 19. Checklist quản lý cấu hình, mở rộng và thay đổi sau go-live

- [ ] Mỗi cấu hình có ID, mô tả, owner, approver, version, phạm vi và ngày hiệu lực.
- [ ] Master data/reference data được quản lý bằng data governance riêng.
- [ ] Có baseline/snapshot và manifest theo entity, môi trường và phiên bản.
- [ ] Các override/local setting được giới hạn, có lý do và người sở hữu.
- [ ] Configuration drift được so sánh, phân loại và xử lý định kỳ.
- [ ] Extension có source/artifact, version, dependency, API contract và support owner.
- [ ] Tích hợp có system of record, interface inventory, retry, idempotency, monitoring và reconciliation.
- [ ] Mọi change có Change ID, classification, impact assessment và phê duyệt.
- [ ] Thay đổi dữ liệu, quyền, workflow, posting và report có tiêu chí kiểm thử cụ thể.
- [ ] Dev/SIT/UAT/staging/production được kiểm soát; secret không bị sao chép tùy tiện.
- [ ] Regression chọn theo dependency map, gồm negative test và cross-module khi cần.
- [ ] Giao dịch đang mở, queue và batch được xử lý theo transition plan.
- [ ] Release readiness có test evidence, runbook, monitoring, backup/recovery và lịch deploy.
- [ ] Rollback hoặc forward-fix được lựa chọn dựa trên khả năng phục hồi thực tế.
- [ ] Emergency change có containment, approver, hậu kiểm và cập nhật baseline.
- [ ] SOP, training, architecture record, catalog và release note được cập nhật.
- [ ] Support L1–L3, escalation, SLA, KPI và owner vận hành đã rõ.
- [ ] Sau deploy có post-implementation review, đối soát và theo dõi residual risk.

**Ghi nhớ:** Quản lý ERP sau go-live là quản lý một kiến trúc đang sống. Cấu hình phải có nguồn chuẩn và chủ sở hữu; extension phải có hợp đồng, version và người hỗ trợ; tích hợp phải có chống trùng, giám sát và đối soát; thay đổi phải được đánh giá, kiểm thử và phát hành theo mức rủi ro. Khi các năng lực đó được duy trì, doanh nghiệp có thể cải tiến quy trình mà vẫn bảo vệ dữ liệu, kiểm soát nội bộ và khả năng nâng cấp trong suốt vòng đời ERP.
