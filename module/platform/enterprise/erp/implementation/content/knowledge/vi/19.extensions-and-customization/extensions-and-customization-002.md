# Đặc tả chức năng cùng thiết kế kỹ thuật cho từng phần mở rộng

## 1. Mục tiêu và vai trò của đặc tả extension

Trong dịch vụ **ERP_IMPLEMENTATION**, sau khi lựa chọn giải pháp, khảo sát hiện trạng và fit-gap, dự án có thể phát hiện một số yêu cầu chưa được đáp ứng đầy đủ bằng quy trình chuẩn hoặc cấu hình có sẵn. Khi đó, doanh nghiệp cần quyết định có nên thay đổi quy trình, dùng cấu hình, tích hợp một hệ thống chuyên biệt hay phát triển **phần mở rộng (extension/customization)**.

Một extension có thể là trường dữ liệu bổ sung, validation, workflow, báo cáo, API, module, sự kiện xử lý nền hoặc giao diện với hệ thống ngoài. Dù quy mô nhỏ, nó vẫn có thể ảnh hưởng dữ liệu, phân quyền, SoD, tích hợp, migration, hiệu năng, kiểm thử, nâng cấp và hỗ trợ vận hành.

**Đặc tả chức năng (Functional Specification – FS)** mô tả người dùng cần đạt kết quả gì, quy trình thay đổi ra sao, điều kiện và quy tắc nghiệp vụ nào phải được áp dụng, cùng cách nghiệm thu. **Thiết kế kỹ thuật (Technical Design – TD)** mô tả giải pháp sẽ được xây dựng như thế nào: thành phần, dữ liệu, API, sự kiện, quyền, xử lý lỗi, triển khai và vận hành.

Hai tài liệu phải liên kết với nhau:

- FS trả lời **cần làm gì và vì sao**.
- TD trả lời **sẽ thực hiện bằng thành phần nào và kiểm soát ra sao**.
- Test specification chứng minh **giải pháp có đáp ứng FS và TD hay không**.
- Release/operation documentation giúp **triển khai, hỗ trợ, nâng cấp và khôi phục**.

Mục tiêu của bài là giúp người học lập được bộ đặc tả đủ rõ để chủ nghiệp vụ duyệt, kiến trúc sư đánh giá, đội phát triển triển khai, QA kiểm thử và đội vận hành tiếp nhận.

## 2. Khi nào cần extension và khi nào chưa nên tùy chỉnh?

Trước khi viết FS/TD, phải chứng minh nhu cầu không thể được đáp ứng hợp lý bằng quy trình hoặc tính năng chuẩn. Tùy chỉnh quá sớm làm tăng chi phí bảo trì và rủi ro khi nâng cấp ERP.

### 2.1. Thứ tự đánh giá phương án

1. **Làm rõ kết quả nghiệp vụ:** người dùng cần kết quả gì, vấn đề hiện tại là gì, hậu quả nếu không thay đổi?
2. **Điều chỉnh quy trình:** cách làm cũ có thể thay đổi mà vẫn đáp ứng kiểm soát và nghĩa vụ không?
3. **Cấu hình chuẩn:** workflow, validation, tham số, role, report builder hoặc rule engine có sẵn có đáp ứng không?
4. **Localization/module được hỗ trợ:** có thành phần chuẩn phù hợp phiên bản, thị trường và chính sách cập nhật không?
5. **Tích hợp:** có thể để hệ thống chuyên biệt xử lý phần riêng và trao đổi dữ liệu qua giao diện được hỗ trợ không?
6. **Extension:** chỉ phát triển phần còn thiếu khi các lựa chọn trên không đáp ứng hoặc không khả thi với chi phí/rủi ro chấp nhận được.

Không nên dùng extension để che một quy trình chưa thống nhất, dữ liệu chủ không có owner hoặc quyền truy cập chưa được thiết kế. Nếu đầu vào nghiệp vụ chưa rõ, đặc tả kỹ thuật sẽ chỉ đóng băng giả định.

### 2.2. Phân loại phần mở rộng

| Loại | Mô tả | Ví dụ |
|---|---|---|
| Trường/đối tượng dữ liệu | Bổ sung thuộc tính, quan hệ hoặc danh mục riêng. | Mã tham chiếu dự án trên yêu cầu mua. |
| Validation/business rule | Kiểm tra điều kiện khi tạo, gửi, duyệt hoặc ghi nhận. | Chặn gửi PO nếu cost center không thuộc pháp nhân. |
| Workflow/action | Bổ sung bước, điều kiện, thông báo hoặc tác vụ. | Gửi yêu cầu kiểm tra bổ sung khi PO thuộc nhóm rủi ro. |
| Report/analytics | Tạo báo cáo hoặc chỉ tiêu chưa có trong chuẩn. | Báo cáo các PO bị giữ do thiếu thông tin. |
| API/integration | Trao đổi dữ liệu với hệ thống khác. | Gửi trạng thái xác minh ngân sách tới dịch vụ lập kế hoạch. |
| Background job/event handler | Xử lý nền, đồng bộ hoặc tổng hợp. | Đồng bộ trạng thái tham chiếu theo lịch. |
| UI extension | Bổ sung thành phần giao diện hoặc thao tác. | Hiển thị thông tin kiểm tra và lý do bị chặn. |

Một extension có thể gồm nhiều loại. FS/TD cần xác định rõ ranh giới, thành phần sở hữu và trách nhiệm của từng hệ thống.

## 3. Cấu trúc bộ đặc tả cho từng extension

Mỗi extension nên có mã duy nhất, phiên bản và một bộ hồ sơ thống nhất. Không nên để yêu cầu ở một file, logic ở email, mapping ở bảng tính khác mà không có liên kết.

| Tài liệu/phần | Nội dung tối thiểu | Người xác nhận chính |
|---|---|---|
| Problem statement | Vấn đề, bối cảnh, mục tiêu, lợi ích và rủi ro nếu không làm. | Chủ nghiệp vụ |
| Fit-gap/decision record | Tính năng chuẩn đã thử, khoảng cách, phương án thay thế và lý do chọn extension. | Chủ quy trình, kiến trúc |
| Functional Specification | Phạm vi, actor, luồng, business rules, dữ liệu, ngoại lệ và acceptance criteria. | Process owner |
| Technical Design | Kiến trúc, thành phần, schema, API, quyền, lỗi, NFR và triển khai. | Solution architect/IT |
| Interface/data mapping | Trường nguồn/đích, định dạng, hệ số/chuyển đổi, trạng thái và lỗi. | Data owner, integration owner |
| Security/SoD assessment | Quyền, danh tính, dữ liệu nhạy cảm, audit và xung đột nhiệm vụ. | Security/control owner |
| Test specification | Unit, SIT, UAT, regression, security, performance và test data. | QA/test lead, process owner |
| Release/operation runbook | Build, cấu hình, triển khai, rollback, giám sát, hỗ trợ và owner. | Release manager, operations |

Mã extension cần được dùng trong yêu cầu, thiết kế, code/config, test case, release package, defect và tài liệu vận hành để truy vết hai chiều.

## 4. Functional Specification: mô tả nhu cầu và hành vi

### 4.1. Thông tin đầu tài liệu

FS nên bắt đầu bằng:

- Mã/tên extension, phiên bản, trạng thái tài liệu và ngày hiệu lực.
- Dự án, release/wave, pháp nhân, phân hệ và quy trình liên quan.
- Người đề xuất, process owner, reviewer và người phê duyệt.
- Tài liệu đầu vào: requirement ID, fit-gap ID, CR ID, quy trình TO-BE và quyết định kiến trúc.
- Lịch sử thay đổi và nội dung thay đổi theo từng phiên bản.

### 4.2. Vấn đề, mục tiêu và phạm vi

Mô tả hiện trạng bằng tình huống cụ thể, tần suất, người bị ảnh hưởng, lỗi/rủi ro và dữ liệu liên quan. Mục tiêu nên đo được, ví dụ giảm số lần nhập lại, chặn một loại dữ liệu không hợp lệ hoặc rút ngắn thời gian đối soát.

Phạm vi phải nêu:

- **In scope:** pháp nhân, địa điểm, loại giao dịch, phân hệ, người dùng và kênh giao dịch được áp dụng.
- **Out of scope:** giao dịch, đơn vị, chức năng hoặc tích hợp không được thay đổi.
- **Giả định:** điều kiện đầu vào chưa được xác minh nhưng đang dùng để thiết kế.
- **Phụ thuộc:** master data, hệ thống ngoài, license, API, quyền, quyết định nghiệp vụ hoặc thay đổi khác.
- **Ràng buộc:** phiên bản ERP, công nghệ được hỗ trợ, lịch triển khai, ngân sách và yêu cầu bảo mật.

### 4.3. Actor và quyền nghiệp vụ

Xác định từng actor: người tạo, người kiểm tra, người duyệt, người thực thi, người xem báo cáo, tài khoản tích hợp và quản trị viên. Với mỗi actor, ghi:

- Hành động được phép và bị cấm.
- Pháp nhân/đơn vị và loại giao dịch trong phạm vi.
- Trạng thái chứng từ được thao tác.
- Điều kiện SoD, ủy quyền và hạn mức.
- Dữ liệu nhạy cảm được xem hoặc sửa.

Không ghi “người dùng có quyền phù hợp” mà không chỉ rõ vai trò và hành động. Đặc tả phải nêu được người tạo có tự duyệt được không, người duyệt có sửa nội dung sau khi duyệt không và tài khoản máy có được thực hiện bước nghiệp vụ nào.

### 4.4. Luồng nghiệp vụ

Mỗi luồng cần thể hiện:

1. Sự kiện khởi phát và trạng thái trước khi xử lý.
2. Dữ liệu bắt buộc và nguồn dữ liệu.
3. Các bước kiểm tra, tính toán và quyết định.
4. Trạng thái thành công và hành động tiếp theo.
5. Trạng thái lỗi, giữ chờ, từ chối hoặc xử lý thủ công.
6. Thông báo, log và người chịu trách nhiệm.

Nên có ít nhất luồng chuẩn, luồng dữ liệu thiếu, luồng bị từ chối, luồng timeout/tích hợp lỗi và luồng gửi lại. Sơ đồ cần nhất quán với trạng thái thực tế của ERP.

### 4.5. Business rules

Mỗi quy tắc nên có ID, điều kiện, hành động, mức độ, thông điệp và cách kiểm thử.

| Trường | Cách mô tả |
|---|---|
| Rule ID | Mã duy nhất, ví dụ BR-01. |
| Condition | Điều kiện dữ liệu/trạng thái/actor để rule được kích hoạt. |
| Action | Cho phép, chặn, cảnh báo, chuyển tuyến hoặc tạo tác vụ. |
| Priority | Thứ tự khi nhiều rule cùng áp dụng. |
| Message | Thông điệp người dùng hoặc mã lỗi máy có thể xử lý. |
| Owner | Chủ nghiệp vụ có quyền xác nhận quy tắc. |
| Test reference | Test case chứng minh rule hoạt động. |

Nếu hai quy tắc xung đột hoặc dữ liệu bắt buộc thiếu, phải xác định hành vi mặc định. Với điều kiện an toàn/kiểm soát, thường cần giữ giao dịch và yêu cầu xử lý thay vì tự động cho qua.

## 5. Yêu cầu chức năng và tiêu chí nghiệm thu

Yêu cầu chức năng nên viết theo hành vi có thể kiểm thử. Tránh câu mơ hồ như “hệ thống phải thông minh”, “xử lý nhanh” hoặc “dữ liệu đầy đủ”.

### 5.1. Mẫu yêu cầu

| Thành phần | Câu hỏi |
|---|---|
| FR ID | Mã yêu cầu nào? |
| Actor | Ai hoặc hệ thống nào khởi tạo? |
| Trigger | Sự kiện nào kích hoạt? |
| Preconditions | Điều kiện trước phải đúng là gì? |
| Input | Trường nào, nguồn nào, kiểu và độ dài? |
| Processing | Quy tắc, thứ tự và công thức nào được áp dụng? |
| Output | Kết quả, trạng thái, mã phản hồi hoặc thông báo nào? |
| Exception | Khi thiếu/sai dữ liệu hoặc hệ thống ngoài lỗi thì làm gì? |
| Acceptance criteria | Bằng chứng nào chứng minh đạt? |

### 5.2. Ví dụ câu yêu cầu kiểm thử được

**FR-01:** Khi người dùng gửi PO thuộc pháp nhân AP-VN, hệ thống phải kiểm tra mã cost center có hiệu lực và thuộc pháp nhân đó. Nếu mã không tồn tại, hết hiệu lực hoặc thuộc pháp nhân khác, hệ thống giữ PO ở trạng thái chưa gửi duyệt và hiển thị mã lỗi có thể tra cứu. Nếu hợp lệ, workflow tiếp tục theo quy trình mua hàng đã duyệt.

**FR-02:** Mỗi lần kiểm tra phải lưu thời điểm, phiên bản quy tắc, mã cost center và kết quả. Người dùng thông thường không được sửa trực tiếp kết quả kiểm tra.

**FR-03:** Khi cost center hoặc pháp nhân thay đổi sau khi kiểm tra, hệ thống phải chạy lại validation trước khi cho phép gửi duyệt.

### 5.3. Acceptance criteria

Tiêu chí chấp nhận nên dùng điều kiện Given/When/Then hoặc bảng đầu vào/kết quả:

| ID | Given | When | Then |
|---|---|---|---|
| AC-01 | PO thuộc AP-VN, cost center hợp lệ và còn hiệu lực. | Người dùng gửi PO. | Validation đạt, workflow tiếp tục. |
| AC-02 | Cost center không tồn tại. | Người dùng gửi PO. | Bị chặn, trạng thái không chuyển Submitted, có mã lỗi. |
| AC-03 | Cost center thuộc pháp nhân AP-SG. | Người dùng gửi PO AP-VN. | Bị chặn; không tự đổi pháp nhân hoặc mã. |
| AC-04 | PO đã validation đạt nhưng cost center được sửa. | Người dùng gửi lại. | Validation chạy lại theo dữ liệu mới. |
| AC-05 | Người dùng không có quyền sửa kết quả kiểm tra. | Gọi thao tác sửa qua UI/API. | Bị từ chối và có audit. |

Tiêu chí phải gắn với yêu cầu FR và test case. Không dùng một câu “UAT pass” làm tiêu chí nghiệm thu cho toàn bộ extension.

## 6. Thiết kế kỹ thuật: kiến trúc và ranh giới thành phần

TD chuyển hành vi trong FS thành thiết kế có thể triển khai và vận hành. Trước tiên phải xác định extension nằm ở đâu trong kiến trúc ERP và thành phần nào sở hữu logic.

### 6.1. Lựa chọn điểm mở rộng

Ưu tiên theo thứ tự:

1. Cấu hình hoặc extension point được nhà cung cấp hỗ trợ.
2. Module/add-on tách biệt có giao diện công khai và phiên bản riêng.
3. API/event integration qua hợp đồng được quản lý.
4. Tùy biến UI hoặc service layer theo kiến trúc hỗ trợ.
5. Thay đổi lõi sản phẩm chỉ khi được nhà cung cấp/kiến trúc cho phép và có đánh giá nâng cấp rõ ràng.

Tránh sửa trực tiếp bảng hệ thống, ghi vào database bằng script ngoài cơ chế hỗ trợ hoặc phụ thuộc vào tên bảng/API nội bộ không ổn định nếu có lựa chọn được hỗ trợ.

### 6.2. Sơ đồ thành phần tham khảo

~~~text
Người dùng / API client
        |
        v
ERP UI / API Gateway
        |
        v
Workflow / PO Service
        |
        v
Extension Validation Module
        |
        +----> Master Data / Cost Center
        |
        +----> Authorization / Policy
        |
        +----> Audit Event Store
        |
        +----> Response / Workflow decision

Monitoring + Logs + Metrics + Alerts
        |
        v
Operations / Support
~~~

Sơ đồ thực tế phải nêu rõ thành phần nằm trong ERP hay ngoài ERP, giao tiếp đồng bộ hay bất đồng bộ, nguồn dữ liệu chuẩn, điểm kiểm tra quyền và nơi lưu audit.

### 6.3. Ranh giới sở hữu dữ liệu

Mỗi dữ liệu cần một **system of record**:

- ERP có thể sở hữu PO, pháp nhân, trạng thái workflow và cost center nếu master data nằm trong ERP.
- Hệ thống nhân sự có thể sở hữu danh tính, phòng ban và trạng thái làm việc.
- Dịch vụ ngoài có thể sở hữu một kết quả xác minh chuyên biệt.

Extension không nên tạo bản sao dữ liệu chủ mà không có quy tắc đồng bộ, hiệu lực và xử lý xung đột. Nếu cần cache, phải ghi TTL, cách invalidation và hành vi khi dữ liệu nguồn không truy cập được.

## 7. Thiết kế dữ liệu và mô hình lưu trữ

### 7.1. Đặc tả trường dữ liệu

| Thuộc tính | Nội dung cần định nghĩa |
|---|---|
| Field ID/name | Tên kỹ thuật ổn định và nhãn hiển thị. |
| Business meaning | Ý nghĩa nghiệp vụ và cách sử dụng. |
| Data type/length | String, integer, decimal, date, enum, reference; độ dài/precision. |
| Required/nullable | Bắt buộc trong điều kiện nào? Có giá trị mặc định không? |
| Domain/validation | Tập giá trị, format, checksum, quan hệ tham chiếu. |
| Source/owner | Hệ thống nguồn và data owner. |
| Security classification | Công khai, nội bộ, nhạy cảm hoặc mức phân loại doanh nghiệp. |
| Retention | Thời hạn lưu, archive và quy tắc xóa. |
| Audit | Có lưu lịch sử thay đổi, người sửa và thời điểm không? |

### 7.2. Thiết kế bảng/đối tượng riêng

Nếu cần bảng extension, TD phải mô tả khóa chính, khóa ngoại, unique constraint, index, quan hệ, versioning và chính sách xóa. Không tạo bản sao trường đã có trong ERP nếu không có lý do rõ ràng.

Ví dụ đối tượng kiểm tra cost center có thể lưu:

| Trường minh họa | Kiểu | Mục đích |
|---|---|---|
| validation_id | UUID | Định danh một lần kiểm tra. |
| document_id | String/UUID | Tham chiếu PO trong ERP. |
| document_version | Integer | Phiên bản PO được kiểm tra. |
| legal_entity | String | Pháp nhân tại thời điểm kiểm tra. |
| cost_center_code | String | Mã cost center được kiểm tra. |
| rule_version | String | Phiên bản rule. |
| result | Enum | VALID, INVALID, ERROR, PENDING. |
| reason_code | String | Mã lý do. |
| checked_at | Timestamp | Thời điểm kiểm tra. |
| checked_by | Principal ID | Người dùng hoặc dịch vụ thực hiện. |

Đây là mô hình minh họa, không phải schema bắt buộc của một sản phẩm ERP cụ thể. Cần tránh lưu trường nhạy cảm không cần thiết hoặc sao chép toàn bộ nội dung chứng từ vào bảng audit.

### 7.3. Migration và dữ liệu lịch sử

Nếu extension thêm trường hoặc thay đổi quy tắc trên dữ liệu cũ, phải xác định:

- Dữ liệu cũ có cần backfill không?
- Giá trị mặc định có ý nghĩa nghiệp vụ hay chỉ để vượt validation?
- Bản ghi nào không thể xác định tự động và cần data owner xử lý?
- Giao dịch đã duyệt/đã ghi sổ có giữ nguyên lịch sử không?
- Mapping và script migration có thể chạy lại an toàn không?
- Đối soát số lượng, giá trị, khóa và trạng thái bằng báo cáo nào?

Không tự điền một giá trị “hợp lệ” cho dữ liệu lịch sử chỉ để migration thành công. Bản ghi thiếu căn cứ cần vào reject/exception log và được xử lý theo quyết định nghiệp vụ.

## 8. API, sự kiện và hợp đồng tích hợp

Nếu extension giao tiếp qua API hoặc event, TD cần có interface contract độc lập. Hợp đồng phải mô tả endpoint/topic, phương thức, schema, authentication, authorization, version, timeout, retry, idempotency và lỗi.

### 8.1. Đặc tả API

| Thành phần | Nội dung |
|---|---|
| Interface ID | Mã giao diện duy nhất, ví dụ IF-EXT-01. |
| Producer/consumer | Hệ thống gửi và nhận. |
| Endpoint/method | URL/path, GET/POST/PATCH hoặc giao thức tương ứng. |
| Payload | Schema, kiểu, bắt buộc/tùy chọn, giới hạn và ví dụ. |
| Authentication | OAuth/client credentials, certificate hoặc cơ chế được duyệt. |
| Authorization | Scope, resource, pháp nhân và hành động. |
| Timeout/retry | Thời gian chờ, số lần thử, backoff và lỗi được retry. |
| Idempotency | Khóa chống gửi lặp và thời gian giữ khóa. |
| Response/error | Mã trạng thái, reason code, correlation ID và cách xử lý. |
| Versioning | Tương thích ngược, deprecation và kế hoạch nâng phiên bản. |

### 8.2. Payload minh họa

~~~json
{
  "requestId": "req-2026-000184",
  "documentId": "PO-2407",
  "documentVersion": 3,
  "legalEntity": "AP-VN",
  "costCenterCode": "CC-OPS-01",
  "requestedAt": "2026-07-04T09:30:00+07:00"
}
~~~

Response minh họa:

~~~json
{
  "requestId": "req-2026-000184",
  "result": "VALID",
  "reasonCode": null,
  "ruleVersion": "CC-CHECK-1.2",
  "checkedAt": "2026-07-04T09:30:01+07:00",
  "correlationId": "corr-8f71"
}
~~~

Ví dụ chỉ minh họa cấu trúc. Dự án thực tế phải xác nhận format thời gian, timezone, mã định danh, schema version và danh sách trường được phép chia sẻ.

### 8.3. Xử lý retry và thông điệp trùng

Retry không được tạo nhiều lần một hành động nghiệp vụ. Dùng idempotency key gắn với request và phiên bản chứng từ; lưu trạng thái xử lý để khi nhận lại cùng yêu cầu, consumer trả kết quả phù hợp thay vì thực thi lại. Nếu cùng request ID nhưng payload khác, cần từ chối hoặc yêu cầu tạo request mới theo hợp đồng.

Với event bất đồng bộ, xác định:

- Event ID, aggregate/document ID và document version.
- Thứ tự sự kiện và cách xử lý sự kiện đến muộn.
- Dead-letter queue, retry policy và người xử lý.
- Cơ chế replay có kiểm soát và chống side effect trùng.
- Đối soát khi event đã gửi nhưng ERP chưa nhận hoặc ngược lại.

## 9. Bảo mật, phân quyền và kiểm soát

TD phải mô tả bảo mật như một phần của thiết kế, không để đến cuối dự án mới bổ sung.

### 9.1. Danh tính và quyền

- Người dùng được xác thực qua cơ chế IAM/SSO được doanh nghiệp duyệt.
- Service account có owner, mục đích, secret riêng, quyền tối thiểu và thời hạn rà soát.
- API kiểm tra quyền ở server, không chỉ ẩn nút giao diện.
- Quyền giới hạn theo pháp nhân, đối tượng, hành động và trạng thái.
- Tài khoản extension không tự tạo quyết định phê duyệt hoặc sửa quyền người dùng nếu không có thiết kế/ủy quyền riêng.

### 9.2. SoD và audit

Xác định các xung đột maker-checker, người sửa-người duyệt, admin-người duyệt và service account-người thực thi. Audit cần thể hiện:

- Principal thực hiện và loại principal (user/service).
- Hành động, đối tượng, phiên bản trước/sau và kết quả.
- Thời điểm, nguồn gọi, correlation ID và rule version.
- Người ủy quyền/delegation ID nếu hành động qua ủy quyền.
- Mã lý do khi bị từ chối hoặc xử lý ngoại lệ.

Không ghi secret, access token, mật khẩu hoặc toàn bộ dữ liệu nhạy cảm vào log. Log phải có kiểm soát truy cập, retention và khả năng truy vấn cho kiểm toán.

### 9.3. Bảo vệ dữ liệu

Đặc tả phải nêu phân loại dữ liệu, mục đích sử dụng, tối thiểu hóa trường, mã hóa khi truyền/lưu nếu yêu cầu, che dữ liệu trong môi trường không production, retention và xử lý xóa/ẩn danh. Nếu extension gửi dữ liệu sang hệ thống ngoài, phải có căn cứ chia sẻ và kiểm soát endpoint/recipient.

## 10. Xử lý lỗi, trạng thái và khả năng quan sát

Một extension hoàn chỉnh phải mô tả cả trường hợp thành công và thất bại.

### 10.1. Phân loại lỗi

| Nhóm lỗi | Ví dụ | Hành vi cần định nghĩa |
|---|---|---|
| Business validation | Cost center không hợp lệ. | Chặn nghiệp vụ, trả reason code và hướng dẫn sửa. |
| Authorization | Người dùng không có quyền. | Từ chối, không tiết lộ dữ liệu ngoài phạm vi, ghi audit. |
| Technical/transient | Timeout, network unavailable. | Retry có giới hạn hoặc chuyển PENDING/ERROR theo policy. |
| Data integrity | Thiếu tham chiếu, trùng khóa. | Không ghi một phần gây sai lệch; tạo exception có thể xử lý. |
| Configuration | Thiếu rule hoặc mapping. | Fail safely, báo owner cấu hình; không tự cho qua. |
| Dependency unavailable | Dịch vụ ngoài ngừng hoạt động. | Chuyển trạng thái có kiểm soát, thông báo và quy trình dự phòng được duyệt. |

### 10.2. Mã lỗi và thông điệp

Mỗi lỗi nên có mã ổn định, mức độ, nội dung hiển thị và hành động tiếp theo. Ví dụ:

| Code | Ý nghĩa | Hướng xử lý |
|---|---|---|
| EXT-VAL-001 | Cost center không tồn tại. | Kiểm tra master data với data owner. |
| EXT-VAL-002 | Cost center không thuộc pháp nhân. | Chọn mã đúng hoặc sửa phân bổ theo phê duyệt. |
| EXT-AUTH-001 | Principal không có quyền. | Yêu cầu cấp quyền qua quy trình chính thức. |
| EXT-DEP-001 | Dịch vụ kiểm tra không phản hồi. | Giữ giao dịch và xử lý theo retry/contingency đã duyệt. |
| EXT-CFG-001 | Không tìm thấy rule hiệu lực. | Chuyển owner cấu hình; không tự bypass. |

Thông điệp cho người dùng không nên lộ tên bảng, stack trace, token hoặc thông tin kỹ thuật nhạy cảm. Log kỹ thuật có thể giữ chi tiết hơn nhưng phải kiểm soát truy cập.

### 10.3. Monitoring và alert

Định nghĩa metric/log tối thiểu:

- Tổng số lần gọi, tỷ lệ thành công/thất bại và thời gian phản hồi.
- Số giao dịch Pending/Error và tuổi của giao dịch.
- Retry count, duplicate request, dead-letter queue và lỗi đồng bộ.
- Số lần bị từ chối do validation/quyền và các mẫu bất thường.
- Phiên bản extension, rule version, môi trường và correlation ID.

Alert phải có ngưỡng, người nhận, mức độ và runbook. Một dashboard không có owner hoặc không có quy trình xử lý cảnh báo sẽ không đủ cho vận hành.

## 11. Yêu cầu phi chức năng (NFR)

NFR cần được định lượng theo khối lượng và mức quan trọng của quy trình. Không dùng những từ như “nhanh”, “ổn định”, “an toàn” mà không có tiêu chí.

| Nhóm | Nội dung cần đặc tả |
|---|---|
| Performance | Thời gian phản hồi mục tiêu, throughput, concurrent users, batch size và percentile đo. |
| Availability | Khung giờ, mức sẵn sàng, phụ thuộc dịch vụ ngoài và chế độ suy giảm. |
| Scalability | Số pháp nhân, giao dịch/ngày, tăng trưởng dữ liệu và khả năng mở rộng. |
| Security | Authentication, authorization, encryption, secret, audit, vulnerability handling. |
| Reliability | Retry, idempotency, timeout, recovery, queue durability và data integrity. |
| Maintainability | Tách module, coding standard, tài liệu, test coverage và khả năng thay owner. |
| Compatibility | Phiên bản ERP, module, browser, API contract và chính sách upgrade. |
| Operability | Log, metric, alert, dashboard, runbook, support owner và lịch bảo trì. |
| Accessibility/usability | Ngôn ngữ, thông báo lỗi, thao tác bàn phím và trải nghiệm theo vai trò. |

Ví dụ NFR có thể viết: “Trong môi trường SIT với 50 người dùng đồng thời và dataset đã thống nhất, 95% yêu cầu validation hoàn tất trong 2 giây, không tính thời gian chờ dịch vụ ngoài; tỷ lệ lỗi kỹ thuật dưới ngưỡng được QA và chủ hệ thống duyệt.” Con số mục tiêu phải do dự án xác nhận, không sao chép mặc định cho mọi ERP.

## 12. Thiết kế kiểm thử và truy vết

### 12.1. Các lớp kiểm thử

- **Unit test:** kiểm tra từng hàm/rule, biên dữ liệu và kết quả.
- **Component test:** kiểm tra extension với service/schema nội bộ.
- **SIT:** kiểm tra luồng ERP và hệ thống ngoài, dữ liệu, timeout, retry và đồng bộ.
- **UAT:** chủ nghiệp vụ xác nhận hành vi theo quy trình và tiêu chí chấp nhận.
- **Regression:** xác nhận chức năng chuẩn và các extension khác không bị ảnh hưởng.
- **Security/SoD test:** kiểm tra quyền, direct API, principal, dữ liệu ngoài scope và audit.
- **Performance/resilience test:** kiểm tra tải, lỗi phụ thuộc, khôi phục và queue.

### 12.2. Traceability matrix

| Requirement | Design component | Test case | Evidence |
|---|---|---|---|
| FR-01 kiểm tra cost center | Validation service / BR-01 | EXT-T-01, EXT-T-02 | Log, trạng thái PO, kết quả test. |
| FR-02 lưu kết quả | Validation record / audit | EXT-T-03 | Record ID, audit event. |
| FR-03 kiểm tra lại khi sửa | Workflow hook / version check | EXT-T-04 | Trước/sau version, log validation. |
| NFR-01 hiệu năng | API/service metrics | EXT-P-01 | Báo cáo tải và latency. |
| SEC-01 quyền sửa kết quả | Authorization policy | EXT-S-01 | Log từ chối và role matrix. |

Mỗi requirement cần có ít nhất một test chứng minh; mỗi thành phần quan trọng cần được kiểm thử; các lỗi phát hiện phải liên kết tới requirement, defect và release chứa bản sửa.

## 13. Release, nâng cấp và vận hành extension

### 13.1. Quản lý phiên bản

Mỗi extension cần version, tương thích ERP/module, schema version, API version, rule/config version và lịch sử thay đổi. Khi nâng cấp ERP, cần biết extension có dùng API/extension point được hỗ trợ không, có migration schema không và test suite nào phải chạy lại.

### 13.2. Gói phát hành

Release package nên có:

- Extension ID/version, build/package ID và dependency list.
- FS/TD đã duyệt và danh sách CR liên quan.
- Code/config/schema migration và checksum hoặc dấu nhận diện gói.
- Kết quả unit/SIT/UAT/regression/security/performance theo phạm vi.
- Secret/endpoint được cấu hình riêng tại môi trường đích, không đóng cứng trong package.
- Runbook triển khai, kiểm tra, rollback/forward-fix và owner.
- Hướng dẫn vận hành, dashboard, alert, error catalog và support contact.

### 13.3. Nâng cấp và rollback

Không giả định rollback code là đủ. Nếu extension đã ghi dữ liệu hoặc phát sự kiện sang hệ thống ngoài, cần đánh giá:

- Schema migration có tương thích ngược không?
- Giao dịch đã phát sinh có thể giữ nguyên khi quay lại code cũ không?
- Có cần script bù hoặc business reversal không?
- Event/queue đã gửi có thể bị xử lý lại hoặc gây trùng không?
- Có backup/restore và đối soát sau khôi phục không?

Nếu rollback không an toàn, có thể cần forward-fix hoặc quy trình nghiệp vụ đảo giao dịch có kiểm soát. Quyết định phải được nêu trong TD/runbook.

### 13.4. Hỗ trợ vận hành

Chỉ định owner nghiệp vụ và kỹ thuật; phân loại mức độ sự cố; định nghĩa SLA, lịch hỗ trợ, quy trình escalation, theo dõi lỗi, xử lý dữ liệu treo và quản lý secret. Tài liệu phải đủ để đội vận hành xử lý lỗi thường gặp mà không cần người viết code có mặt.

## 14. Ví dụ thực hành: EXT-PO-01 kiểm tra cost center khi gửi PO

**Tình huống giả định:** Doanh nghiệp triển khai ERP cho pháp nhân AP-VN. Quy trình chuẩn cho phép người mua tạo PO và gửi duyệt. Sau fit-gap, dự án xác định cần một kiểm tra bổ sung để bảo đảm cost center được chọn còn hiệu lực và thuộc đúng pháp nhân trước khi PO vào workflow. Ví dụ này minh họa cách lập FS/TD; không khẳng định đây là khoảng trống của một sản phẩm ERP cụ thể.

### 14.1. Functional Specification rút gọn

| Thuộc tính | Đặc tả |
|---|---|
| Extension ID | EXT-PO-01 |
| Tên | Kiểm tra cost center trước khi gửi PO |
| Quy trình | Procure-to-Pay, bước submit PO |
| Phạm vi | AP-VN; PO ở trạng thái Draft; các loại PO được process owner xác nhận. |
| Ngoài phạm vi | AP-SG, hợp đồng khung không tạo PO, PO đã Posted và giao dịch ngoài loại đã thống nhất. |
| Actor | Requester; service/module validation; approver chỉ nhận PO hợp lệ. |
| Mục tiêu | Ngăn PO gửi duyệt khi cost center không tồn tại, hết hiệu lực hoặc không thuộc pháp nhân. |

**Business rules**

- BR-01: Cost center phải tồn tại trong master data và có trạng thái Active tại ngày hiệu lực giao dịch.
- BR-02: Cost center phải thuộc legal entity của PO.
- BR-03: Nếu PO có nhiều dòng với nhiều cost center, mỗi dòng phải được kiểm tra riêng.
- BR-04: Nếu thiếu cost center ở dòng bắt buộc, không cho submit.
- BR-05: Nếu cost center hoặc legal entity thay đổi sau validation, phải kiểm tra lại.
- BR-06: Người dùng không được sửa trực tiếp validation result; sửa dữ liệu nguồn phải qua quyền giao dịch và tạo audit.

**Luồng chuẩn**

1. Requester tạo PO nháp và nhập pháp nhân, dòng hàng/dịch vụ, cost center.
2. Khi chọn Submit, ERP kiểm tra dữ liệu bắt buộc và quyền người gửi.
3. Extension lấy cost center và legal entity từ phiên bản PO hiện hành.
4. Validation service kiểm tra tồn tại, trạng thái hiệu lực và quan hệ pháp nhân.
5. Nếu tất cả dòng hợp lệ, lưu kết quả và cho workflow chuẩn tiếp tục.
6. Nếu có dòng không hợp lệ, giữ PO ở Draft/Validation Error theo trạng thái được thiết kế, hiển thị reason code và không gửi duyệt.
7. Khi dữ liệu thay đổi, kết quả cũ hết hiệu lực và validation chạy lại.

**Acceptance criteria**

| ID | Dữ liệu/thao tác | Kết quả |
|---|---|---|
| AC-01 | Cost center Active, đúng AP-VN. | Submit thành công và workflow tiếp tục. |
| AC-02 | Cost center không tồn tại. | Bị chặn; reason EXT-VAL-001. |
| AC-03 | Cost center thuộc AP-SG. | Bị chặn; reason EXT-VAL-002. |
| AC-04 | Thiếu cost center ở dòng bắt buộc. | Bị chặn; không tạo approval task. |
| AC-05 | Sửa cost center sau lần validation đạt. | Validation cũ không được tái sử dụng; kiểm tra lại phiên bản mới. |
| AC-06 | Người dùng gọi API sửa validation result. | Bị từ chối và có audit. |

### 14.2. Technical Design rút gọn

**Thành phần**

- PO Submit Hook: gọi validation tại đúng điểm trước khi tạo approval task.
- Cost Center Validation Service: kiểm tra master data và quy tắc BR-01 đến BR-05.
- Validation Result Store: lưu kết quả theo PO ID và document version.
- Authorization Layer: kiểm tra quyền đọc master data và quyền thực hiện submit.
- Audit/Monitoring: ghi principal, rule version, kết quả, latency và correlation ID.

**Dữ liệu đầu vào**

| Field | Nguồn | Kiểu/điều kiện |
|---|---|---|
| po_id | ERP PO | ID bắt buộc. |
| po_version | ERP PO | Integer, tăng khi thay đổi trường ảnh hưởng validation. |
| legal_entity | ERP PO | Mã pháp nhân, bắt buộc. |
| cost_center_code | Dòng PO | Mã tham chiếu, bắt buộc theo loại dòng. |
| effective_date | ERP PO | Ngày dùng để kiểm tra hiệu lực. |
| request_principal | Security context | User/service identity đã xác thực. |

**Kết quả**

| Field | Ý nghĩa |
|---|---|
| validation_id | ID lần kiểm tra. |
| po_id/po_version | Chứng từ và phiên bản được kiểm tra. |
| result | VALID hoặc INVALID/ERROR. |
| reason_code | Mã lý do ổn định. |
| rule_version | Phiên bản quy tắc. |
| checked_at | Thời điểm và timezone. |
| checked_by | Principal thực hiện. |
| correlation_id | Liên kết log xuyên hệ thống. |

**Xử lý lỗi**

- Master data không truy cập được: không mặc định VALID; giữ giao dịch và trả lỗi kỹ thuật theo policy.
- Thiếu rule hoặc mapping: fail safely, tạo alert cho owner cấu hình.
- Timeout: retry có giới hạn; không tạo approval task trước khi có kết quả hợp lệ.
- Gửi lặp: idempotency theo PO ID + version + request key.
- PO đổi version khi request đang chạy: từ chối áp dụng kết quả cũ và yêu cầu kiểm tra lại.

**Bảo mật**

- Requester chỉ submit PO trong phạm vi quyền.
- Validation service chỉ đọc trường master data cần thiết.
- Không có endpoint cho người dùng sửa validation result.
- Service principal có scope riêng, secret được quản lý và log đầy đủ.
- Người quản trị kỹ thuật không được tự tạo quyết định duyệt nghiệp vụ.

### 14.3. Test và vận hành

| Test ID | Nội dung | Loại |
|---|---|---|
| EXT-T-01 | Cost center hợp lệ đúng pháp nhân. | Unit/SIT |
| EXT-T-02 | Cost center không tồn tại/hết hiệu lực. | Unit/SIT |
| EXT-T-03 | Cost center thuộc pháp nhân khác. | SIT/UAT |
| EXT-T-04 | Sửa cost center sau validation. | Regression |
| EXT-T-05 | Timeout master data service. | Resilience |
| EXT-T-06 | Gửi lặp cùng PO version. | Integration/idempotency |
| EXT-T-07 | User gọi API sửa validation result. | Security |
| EXT-T-08 | Nhiều dòng PO, chỉ một dòng sai. | UAT |

NFR minh họa: validation nội bộ có mục tiêu phản hồi 95th percentile dưới 2 giây trong điều kiện tải đã thống nhất; số liệu chính thức phải được xác nhận bằng test trên môi trường dự án. Theo dõi tỷ lệ VALID/INVALID/ERROR, latency, số PO bị giữ, lỗi master data và request trùng.

### 14.4. Đóng gói bàn giao

EXT-PO-01 chỉ được nghiệm thu khi:

- FS/TD được process owner và kiến trúc phê duyệt.
- Rule và dữ liệu master có owner, ngày hiệu lực và mapping rõ.
- Unit/SIT/UAT/security/regression theo phạm vi đạt.
- Không còn lỗi chặn; ngoại lệ còn lại có phê duyệt, owner và hạn.
- Release package, rollback/forward-fix, log, dashboard và runbook được bàn giao.
- Người dùng và helpdesk biết cách xử lý reason code, dữ liệu sai và dịch vụ không khả dụng.

## 15. Những lỗi thường gặp khi viết FS/TD

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Bắt đầu thiết kế trước khi chứng minh fit-gap. | Tùy chỉnh trùng chức năng chuẩn, tăng chi phí. | Ghi kết quả thử chuẩn và quyết định kiến trúc. |
| FS chỉ mô tả màn hình. | Thiếu quy tắc, trạng thái, ngoại lệ và kết quả nghiệp vụ. | Mô tả actor, trigger, input, processing, output và exception. |
| TD chỉ có sơ đồ tổng quát. | Developer phải tự suy đoán schema, API, quyền và lỗi. | Bổ sung contract, data model, sequence, security và runbook. |
| Không có owner cho dữ liệu. | Validation sai hoặc migration không có người xác nhận. | Gắn data owner và system of record. |
| Không định nghĩa idempotency/retry. | Tạo giao dịch hoặc tác vụ trùng. | Đặc tả request key, trạng thái và xử lý replay. |
| Chỉ kiểm thử luồng thành công. | Không biết hệ thống xử lý timeout, sai quyền và dữ liệu thiếu. | Thêm test âm tính, security, resilience và regression. |
| Không tính tương thích nâng cấp. | Extension hỏng sau khi ERP đổi phiên bản. | Dùng extension point được hỗ trợ và có regression suite. |
| Không bàn giao runbook. | Vận hành phụ thuộc người phát triển. | Có owner, monitoring, error catalog, support và rollback. |

## 16. Checklist nghiệm thu bộ đặc tả cho mỗi extension

### Functional Specification

- [ ] Có problem statement, mục tiêu, lợi ích và căn cứ fit-gap.
- [ ] Phạm vi in-scope/out-of-scope, giả định và phụ thuộc được xác định.
- [ ] Actor, vai trò, pháp nhân, hành động và điều kiện SoD rõ ràng.
- [ ] Có luồng chuẩn, luồng ngoại lệ, trạng thái và điểm kiểm soát.
- [ ] Business rules có ID, điều kiện, hành động, ưu tiên, message và owner.
- [ ] Yêu cầu chức năng có input, processing, output và exception.
- [ ] Acceptance criteria có thể kiểm thử và liên kết với test case.

### Technical Design

- [ ] Chọn extension point được hỗ trợ; ranh giới thành phần và system of record rõ.
- [ ] Có data model, field definition, key, index, versioning và migration impact.
- [ ] API/event contract có schema, auth, scope, version, timeout, retry và idempotency.
- [ ] Bảo mật, quyền, SoD, secret, audit và retention được thiết kế.
- [ ] Có error catalog, trạng thái lỗi, monitoring, metric, alert và runbook.
- [ ] NFR định lượng về performance, availability, scalability, security và maintainability.
- [ ] Có phương án release, upgrade, rollback/forward-fix và xử lý dữ liệu đã phát sinh.

### Kiểm thử và bàn giao

- [ ] Traceability từ requirement đến design, code/config, test và release.
- [ ] Có unit, SIT, UAT, regression, security và resilience test theo mức rủi ro.
- [ ] Dữ liệu test và môi trường được xác định, không dùng dữ liệu production tùy tiện.
- [ ] Defect, ngoại lệ và sign-off có owner và bằng chứng.
- [ ] Tài liệu người dùng, hỗ trợ, vận hành và trách nhiệm sau go-live đã bàn giao.

**Kết quả cần đạt:** mỗi extension ERP có đặc tả chức năng mô tả rõ nhu cầu và hành vi, thiết kế kỹ thuật chỉ ra cách xây dựng và kiểm soát, cùng bằng chứng kiểm thử và kế hoạch vận hành. Khi các tài liệu được liên kết bằng ID, phiên bản và owner, doanh nghiệp có thể đánh giá chi phí/rủi ro trước khi phát triển, nghiệm thu đúng yêu cầu và duy trì phần mở rộng an toàn qua các lần phát hành ERP.
