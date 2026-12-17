# Audit log và trách nhiệm theo dõi thao tác nhạy cảm

## 1. Vì sao ERP cần audit log cho thao tác nhạy cảm?

ERP tập trung dữ liệu tài chính, mua hàng, bán hàng, kho, nhân sự, tài sản và cấu hình vận hành. Một thay đổi nhỏ có thể ảnh hưởng nhiều quy trình: sửa tài khoản ngân hàng nhà cung cấp có thể chuyển tiền sai người nhận; cấp thêm quyền duyệt thanh toán có thể phá vỡ phân tách nhiệm vụ; sửa kỳ kế toán hoặc bút toán đã ghi sổ có thể làm thay đổi báo cáo; điều chỉnh tồn kho có thể ảnh hưởng giá vốn và khả năng giao hàng.

Khi xảy ra sai lệch, doanh nghiệp cần trả lời được: ai đã thực hiện, hành động gì, trên đối tượng nào, vào lúc nào, từ đâu, theo quyền nào, thay đổi trước và sau ra sao, có phê duyệt hay không, kết quả thành công hay thất bại và ai chịu trách nhiệm xử lý tiếp. Nếu chỉ có log máy chủ hoặc lịch sử đăng nhập, doanh nghiệp có thể biết người dùng đã vào hệ thống nhưng không biết họ đã thay đổi dữ liệu nghiệp vụ nào.

**Audit log** là bằng chứng có cấu trúc về các sự kiện quan trọng liên quan đến truy cập, thay đổi dữ liệu, cấu hình, phê duyệt và thực hiện nghiệp vụ. Audit log giúp hỗ trợ kiểm soát nội bộ, điều tra sự cố, kiểm toán, tuân thủ và truy vết thay đổi trong toàn bộ vòng đời ERP.

Trong dịch vụ **ERP_IMPLEMENTATION**, thiết kế audit log cần được xác định từ khảo sát yêu cầu, thiết kế giải pháp, phân quyền, tích hợp, migration, kiểm thử, cutover đến hỗ trợ vận hành. Không nên chờ tới khi go-live mới hỏi hệ thống có lưu lịch sử hay không; cần xác định trước sự kiện nào phải ghi, dữ liệu nào được phép lưu, ai được xem log, thời hạn lưu và ai có trách nhiệm phản hồi cảnh báo.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt audit log với application log, security log và integration log.
2. Xác định nhóm thao tác ERP cần ghi audit và mức độ rủi ro.
3. Thiết kế cấu trúc audit event có actor, action, object, time, outcome và correlation.
4. Truy vết người dùng thật đằng sau service account, tài khoản dùng chung hoặc thao tác được ủy quyền.
5. Ghi nhận thay đổi trước/sau mà không làm lộ dữ liệu nhạy cảm.
6. Bảo vệ tính toàn vẹn, khả năng truy cập và thời hạn lưu audit log.
7. Thiết lập giám sát, cảnh báo, điều tra và quy trình xử lý sự cố.
8. Phân công trách nhiệm giữa chủ quy trình, quản trị ERP, an ninh, kiểm toán và vận hành.

## 2. Phân biệt các loại log

Các loại log có thể dùng chung nền tảng lưu trữ nhưng phục vụ câu hỏi khác nhau. Không nên gọi tất cả là audit log.

| Loại log | Ghi nhận điều gì? | Câu hỏi chính |
| --- | --- | --- |
| Audit log | Ai đã xem/thay đổi/phê duyệt/thực hiện đối tượng nghiệp vụ hoặc cấu hình nào? | Ai làm gì, với dữ liệu nào và kết quả ra sao? |
| Security log | Đăng nhập, xác thực, thất bại đăng nhập, cấp/thu hồi phiên, phát hiện truy cập bất thường | Ai hoặc thành phần nào cố truy cập hệ thống? |
| Application log | Trạng thái xử lý nội bộ, lỗi chương trình, exception, thời gian thực thi | Ứng dụng gặp lỗi kỹ thuật gì? |
| Integration log | Request, message, API, queue, retry, mapping và kết quả giao tiếp hệ thống | Dữ liệu đi qua các hệ thống như thế nào? |
| Database audit/transaction log | Truy vấn hoặc thay đổi ở tầng cơ sở dữ liệu, transaction và commit | Cơ sở dữ liệu đã ghi nhận thao tác nào? |
| Business document history | Lịch sử phiên bản hoặc trạng thái của chứng từ | Chứng từ đã thay đổi qua các bước nghiệp vụ nào? |

Ví dụ, người dùng sửa điều khoản thanh toán của nhà cung cấp:

- Audit log ghi người sửa, supplier ID, field thay đổi, giá trị cũ/mới đã che phù hợp, thời điểm và kết quả.
- Security log có thể ghi phiên đăng nhập và phương thức xác thực.
- Application log có thể ghi lỗi nếu service cập nhật gặp exception.
- Database log có thể ghi transaction cập nhật bảng.
- Workflow history ghi yêu cầu thay đổi đã được ai phê duyệt.

Các nguồn bằng chứng bổ sung cho nhau. Database log không thay thế audit nghiệp vụ vì thường khó giải thích ý nghĩa như “thay đổi tài khoản nhận tiền của nhà cung cấp”. Ngược lại, audit log ứng dụng cũng không thay thế log kỹ thuật khi cần điều tra lỗi runtime.

## 3. Xác định thao tác nào là nhạy cảm

Không phải mọi thao tác đọc hoặc cập nhật đều có cùng mức rủi ro. Dự án cần lập danh mục thao tác nhạy cảm dựa trên tác động tài chính, quyền hạn, dữ liệu cá nhân, tuân thủ và khả năng gây gián đoạn.

### 3.1. Nhóm danh mục và đối tác

- Tạo, sửa, khóa hoặc hợp nhất khách hàng/nhà cung cấp.
- Thay đổi mã số thuế, địa chỉ pháp lý, điều khoản thanh toán.
- Thay đổi tài khoản ngân hàng, mã người thụ hưởng hoặc thông tin nhận tiền.
- Thay đổi mã hàng, đơn vị tính, quy cách, trạng thái hoặc dữ liệu định giá.
- Thay đổi cấu trúc tổ chức, pháp nhân, kho, cost center hoặc profit center.

### 3.2. Nhóm tài chính và thanh toán

- Tạo/sửa/xóa bút toán, journal, chứng từ AR/AP.
- Ghi sổ, đảo, hủy hoặc mở lại kỳ kế toán.
- Thay đổi tài khoản GL, tax code, tỷ giá hoặc quy tắc hạch toán.
- Tạo, duyệt, phát hành hoặc hủy lệnh thanh toán.
- Thay đổi hạn mức, payment block hoặc tài khoản clearing.
- Thay đổi thông tin ngân hàng hoặc cấu hình kết nối ngân hàng.

### 3.3. Nhóm mua hàng, bán hàng và kho

- Thay đổi PO, SO, giá, chiết khấu, điều khoản hoặc hạn mức tín dụng.
- Duyệt ngoại lệ, vượt hạn mức hoặc thay đổi trạng thái chứng từ.
- Điều chỉnh tồn, chuyển kho, thay đổi lô/serial hoặc trạng thái QC.
- Xác nhận giao hàng, nhận hàng, trả hàng hoặc hủy giao dịch.
- Thay đổi định mức, BOM, routing hoặc thông số ảnh hưởng sản xuất.

### 3.4. Nhóm quyền và cấu hình

- Tạo/khóa người dùng, reset xác thực hoặc thay đổi phương thức MFA.
- Cấp/thu hồi role, privilege, quyền quản trị hoặc quyền truy cập pháp nhân.
- Thay đổi approval matrix, workflow, hạn mức duyệt hoặc rule SoD.
- Thay đổi cấu hình tích hợp, endpoint, credential reference hoặc scheduler.
- Thay đổi audit policy, log retention, quyền xem/xóa log.
- Tạo tài khoản khẩn cấp, sử dụng break-glass hoặc impersonation.

### 3.5. Nhóm dữ liệu và báo cáo

- Xuất dữ liệu hàng loạt hoặc tải báo cáo có thông tin nhạy cảm.
- Truy cập hồ sơ nhân sự, lương, thông tin định danh hoặc tài khoản ngân hàng.
- Thay đổi mapping, migration script, source-to-target crosswalk.
- Nạp lại dữ liệu, chạy mass update hoặc sửa dữ liệu hàng loạt.
- Thay đổi chính sách lưu trữ, archive hoặc xóa dữ liệu.

### 3.6. Ma trận phân loại rủi ro

| Mức | Ví dụ | Kiểm soát audit gợi ý |
| --- | --- | --- |
| Critical | Cấp quyền quản trị, thay tài khoản ngân hàng, sửa audit policy, ghi/đảo journal lớn | Ghi đầy đủ trước/sau, approval reference, cảnh báo tức thời và rà soát độc lập |
| High | Cấp role nghiệp vụ, duyệt thanh toán, điều chỉnh tồn, thay đổi hạn mức | Ghi actor, object, field, outcome, người duyệt và đối soát |
| Medium | Sửa master data thông thường, thay đổi thuộc tính quy trình | Ghi thay đổi, lý do và phiên bản |
| Low | Thao tác ít tác động, có thể truy vết bằng lịch sử chuẩn | Ghi theo chính sách và nhu cầu vận hành |

Phân loại phải được chủ quy trình, chủ dữ liệu, an ninh và kiểm soát nội bộ xác nhận. Không nên gắn mức Critical cho mọi sự kiện vì sẽ tạo quá nhiều cảnh báo và làm mất khả năng tập trung vào rủi ro thật.

## 4. Mô hình một audit event

Một audit event nên đủ thông tin để giải thích sự kiện độc lập với giao diện người dùng hoặc log kỹ thuật khác. Cấu trúc cần nhất quán giữa module và có thể mở rộng theo loại đối tượng.

### 4.1. Các trường cốt lõi

| Nhóm | Trường | Ý nghĩa |
| --- | --- | --- |
| Định danh | event_id | ID duy nhất của sự kiện |
| Thời gian | event_time, recorded_time, timezone | Thời điểm hành động và thời điểm log được ghi |
| Chủ thể | actor_id, actor_type, actor_name/reference | Người dùng, service account, batch hoặc hệ thống thực hiện |
| Người khởi tạo | initiating_user, delegated_by, impersonated_user | Người thật đứng sau thao tác ủy quyền/đại diện |
| Hành động | action, operation, outcome | Create, update, delete, approve, export; success/failure |
| Đối tượng | object_type, object_id, business_key | Supplier, payment, journal, role, inventory document |
| Thay đổi | changed_fields, before, after | Trường và giá trị trước/sau theo chính sách |
| Ngữ cảnh | company_code, plant, warehouse, module | Phạm vi tổ chức và nghiệp vụ |
| Truy vết | session_id, request_id, correlation_id, batch_id | Liên kết với phiên, request, workflow hoặc batch |
| Phê duyệt | approval_id, approver_id, workflow_step | Bằng chứng kiểm soát liên quan |
| Nguồn truy cập | source_application, channel, device/network context | Nơi phát sinh hành động |
| Kết quả | reason_code, error_code, result_reference | Lý do, lỗi hoặc target document/reference |
| Phân loại | risk_level, data_classification, policy_version | Mức rủi ro và quy tắc áp dụng |

Không phải sự kiện nào cũng có tất cả trường. Ví dụ, một lần đăng nhập thất bại không có object nghiệp vụ; một batch tự động có thể không có session người dùng. Schema cần quy định trường bắt buộc theo event type và tránh tạo các trường giả chỉ để lấp chỗ trống.

### 4.2. Ví dụ JSON đã che dữ liệu

~~~json
{
  "event_id": "AUD-2026-06-18-000184",
  "event_time": "2026-06-18T10:04:12+07:00",
  "recorded_time": "2026-06-18T10:04:12.184+07:00",
  "actor": {
    "id": "user-1042",
    "type": "human",
    "auth_context": "mfa"
  },
  "action": "CHANGE_REQUEST_CREATED",
  "object": {
    "type": "SUPPLIER_BANK_CHANGE_REQUEST",
    "id": "request-0088",
    "business_key": "VC-01"
  },
  "changed_fields": [
    {
      "name": "beneficiary_code",
      "before": "****-OLD",
      "after": "****-NEW"
    }
  ],
  "context": {
    "company_code": "TM01",
    "module": "AP",
    "source_application": "ERP"
  },
  "approval": {
    "workflow_id": "WF-0081",
    "approval_id": "APR-0081",
    "status": "PENDING"
  },
  "outcome": "SUCCESS",
  "correlation_id": "CORR-20260618-0081",
  "risk_level": "CRITICAL"
}
~~~

Đây là ví dụ cấu trúc, không phải bản ghi thực tế. Giá trị ngân hàng đã được che. Trong triển khai thật, phải xác định field nào được phép lưu, ai có thể xem giá trị trước/sau và liệu có cần lưu giá trị đầy đủ trong một kho audit có kiểm soát riêng hay không.

## 5. Ghi nhận actor và trách nhiệm cá nhân

Một audit event chỉ hữu ích khi xác định được chủ thể thực hiện. Tài khoản đăng nhập, tài khoản kỹ thuật và người chịu trách nhiệm có thể khác nhau.

### 5.1. Phân biệt các loại actor

- **Human user:** người dùng đăng nhập trực tiếp.
- **Service account:** tài khoản kỹ thuật chạy API, integration hoặc job.
- **System actor:** hành động do hệ thống tự phát sinh, ví dụ scheduler hoặc rule engine.
- **Delegated actor:** người thao tác thay mặt người khác theo ủy quyền.
- **Emergency actor:** người dùng quyền khẩn cấp/break-glass.
- **External actor:** đối tác hoặc hệ thống bên ngoài gửi yêu cầu.

Không ghi mọi thao tác API dưới tên một service account chung rồi coi như đã truy vết đủ. Cần liên kết service account với client/application, request, token subject hoặc người khởi tạo nếu có.

### 5.2. Tài khoản dùng chung

Tài khoản dùng chung làm suy giảm khả năng quy trách nhiệm. Nên dùng định danh riêng cho từng người và tài khoản dịch vụ riêng theo mục đích. Nếu vì giới hạn hệ thống phải dùng tài khoản chung, cần lớp kiểm soát bổ sung như vault checkout, ticket, session recording hoặc proxy xác thực để xác định người sử dụng tại thời điểm thao tác.

### 5.3. Service account và tích hợp

Audit event do service account thực hiện cần lưu:

- Service account ID và tên ứng dụng.
- Client ID hoặc integration identity.
- Source system và endpoint/interface.
- Correlation ID và message/event ID.
- Initiating user hoặc workflow ID nếu có.
- Credential/key version reference, không lưu secret.
- Target object và kết quả commit.

Nếu một người dùng bấm nút trong hệ thống nguồn và tích hợp tự tạo chứng từ ERP, cần liên kết hành động của người dùng với service event và chứng từ đích. Nếu không thể xác định người khởi tạo, phải thể hiện rõ actor là hệ thống và nguồn yêu cầu, không gán nhầm cho một cá nhân.

### 5.4. Delegation và impersonation

Khi quản trị viên hỗ trợ người dùng hoặc một người được ủy quyền thao tác:

- Ghi actor thực tế.
- Ghi người được đại diện hoặc người ủy quyền.
- Ghi lý do, ticket hoặc thời hạn ủy quyền.
- Ghi phạm vi quyền và thời điểm bắt đầu/kết thúc.
- Ghi rõ thao tác nào được thực hiện trong phiên đại diện.

Không thay actor trong audit log thành người được đại diện nếu thao tác thực tế do quản trị viên thực hiện.

## 6. Ghi nhận cả thao tác thành công và thất bại

Audit log không chỉ ghi các thay đổi đã commit. Thao tác bị từ chối hoặc thất bại cũng có giá trị điều tra: người dùng có thể đang cố truy cập ngoài quyền, nhập sai nhiều lần, hoặc một quy trình có lỗi cấu hình.

### 6.1. Các kết quả cần phân biệt

| Outcome | Ý nghĩa |
| --- | --- |
| SUCCESS | Hành động hoàn tất theo điểm cuối đã định nghĩa |
| DENIED | Bị từ chối bởi quyền hoặc chính sách |
| REJECTED | Bị quy tắc nghiệp vụ hoặc workflow từ chối |
| FAILED | Lỗi kỹ thuật hoặc lỗi xử lý |
| PARTIAL | Một phần thao tác thành công |
| PENDING | Đang chờ xử lý/phê duyệt/kết quả bất đồng bộ |
| CANCELLED | Đã hủy theo quy trình |
| UNKNOWN | Không xác định được kết quả cuối, cần tra cứu |

### 6.2. Ghi nhận theo transaction

Với thao tác thay đổi dữ liệu, cần ghi được mối liên hệ giữa:

1. Yêu cầu thay đổi được nhận.
2. Quyền và validation được kiểm tra.
3. Transaction được commit hoặc rollback.
4. Audit event được ghi bền vững.
5. Kết quả được trả về cho người dùng hoặc hệ thống gọi.

Nếu chỉ ghi audit event trước khi commit rồi transaction thất bại, log có thể gây hiểu nhầm rằng dữ liệu đã thay đổi. Nếu chỉ ghi sau commit nhưng hệ thống lỗi trước khi ghi log, thay đổi có thể không có bằng chứng. Có thể dùng transactional outbox, audit event trong cùng transaction hoặc cơ chế đảm bảo tương đương theo kiến trúc.

### 6.3. Partial success

Với mass update hoặc batch, cần ghi tổng số bản ghi dự kiến, thành công, thất bại, bỏ qua và đang chờ. Mỗi đối tượng có thể cần event riêng hoặc child event liên kết batch. Không ghi một sự kiện “Mass update success” nếu chỉ một phần bản ghi được cập nhật.

## 7. Before/after và nội dung thay đổi

Ghi nhận trường thay đổi giúp điều tra và so sánh. Tuy nhiên, lưu toàn bộ payload có thể làm lộ dữ liệu cá nhân, tài khoản ngân hàng, lương hoặc bí mật hệ thống.

### 7.1. Nguyên tắc ghi thay đổi

- Chỉ ghi field thực sự thay đổi.
- Ghi loại thao tác và object ID ổn định.
- Ghi before/after theo schema và chính sách dữ liệu.
- Phân biệt null, empty, deleted và masked.
- Ghi lý do hoặc change request đối với thao tác trọng yếu.
- Lưu version/schema để diễn giải dữ liệu lịch sử.
- Ghi kết quả commit, không suy diễn từ request.

### 7.2. Masking và data minimization

Ví dụ với tài khoản ngân hàng, audit log thông thường có thể chỉ lưu bốn ký tự cuối hoặc fingerprint tham chiếu đã được phê duyệt thay vì toàn bộ số tài khoản. Với thông tin cá nhân, chỉ lưu các thuộc tính cần thiết để xác định thay đổi. Không ghi password, access token, private key, session secret hoặc dữ liệu xác thực vào audit log.

### 7.3. Phân biệt che dữ liệu và mất bằng chứng

Masking trong màn hình xem log không nhất thiết đồng nghĩa dữ liệu gốc phải bị xóa khỏi mọi kho. Nếu kiểm toán có yêu cầu lưu giá trị đầy đủ, có thể lưu trong vùng audit hạn chế truy cập, mã hóa và có quy trình phê duyệt riêng. Quyết định phải cân bằng mục đích kiểm toán, quyền riêng tư, quy định lưu giữ và nguyên tắc tối thiểu hóa dữ liệu.

### 7.4. Ví dụ thay đổi supplier

| Trường | Trước | Sau | Kiểm soát |
| --- | --- | --- | --- |
| Beneficiary code | ****-OLD | ****-NEW | Bắt buộc xác minh độc lập |
| Payment status | Active | On Hold | Ghi reason code và workflow |
| Payment terms | Net 30 | Net 45 | Có yêu cầu và owner duyệt |

Một event có thể ghi ba field thay đổi nhưng phải có approval reference và actor cụ thể. Nếu tài khoản ngân hàng chỉ mới được đề nghị thay đổi, chưa được xác minh, audit phải thể hiện trạng thái Pending/On Hold chứ không ghi như đã có hiệu lực.

## 8. Ngữ cảnh và correlation để truy vết đầu-cuối

Một thao tác nhạy cảm có thể đi qua nhiều thành phần: người dùng, workflow, API gateway, middleware, ERP và hệ thống ngân hàng. Cần liên kết log của các thành phần bằng ID tương quan.

### 8.1. Định danh nên có

- event_id: định danh duy nhất của audit event.
- request_id: định danh request tại một thành phần.
- correlation_id: định danh luồng nghiệp vụ xuyên hệ thống.
- causation_id: sự kiện hoặc hành động tạo ra sự kiện hiện tại.
- session_id: phiên người dùng nếu có.
- workflow_id/approval_id: quy trình phê duyệt.
- batch_id/payment_id/document_id: định danh nghiệp vụ.
- source_event_id/target_object_id: liên kết nguồn và đích.

Không tái sử dụng một event ID cho nhiều sự kiện. Correlation ID có thể chung cho một quy trình nhưng mỗi event vẫn phải có event ID riêng.

### 8.2. Ví dụ luồng duyệt thanh toán

~~~mermaid
flowchart LR
    A["Maker lập lệnh"] --> B["Workflow approval"]
    B --> C["Checker phê duyệt"]
    C --> D["ERP tạo payment instruction"]
    D --> E["Integration gửi ngân hàng"]
    E --> F["Bank response"]
    F --> G["Statement reconciliation"]
    A -. "correlation_id" .-> G
    B -. "approval_id" .-> G
    D -. "payment_id" .-> G
~~~

Khi điều tra một dòng sao kê, người có quyền phải truy ngược được đến payment ID, các hóa đơn, người lập, người duyệt, request gửi ngân hàng và kết quả xử lý. Không nhất thiết tất cả log nằm cùng một hệ thống, nhưng phải có chỉ mục hoặc khả năng tìm kiếm theo ID chung.

## 9. Bảo vệ tính toàn vẹn của audit log

Audit log chỉ có giá trị khi có thể tin rằng nội dung không bị sửa/xóa trái phép và có thể phát hiện khi có can thiệp.

### 9.1. Nguyên tắc kiểm soát

- Tách quyền tạo log, xem log, quản trị nền tảng log và xóa/điều chỉnh log.
- Tài khoản nghiệp vụ không có quyền sửa/xóa audit event.
- Quản trị ERP không mặc nhiên có quyền xóa bằng chứng trong kho tập trung.
- Gửi bản sao log tới vùng lưu trữ hoặc nền tảng độc lập với hệ thống phát sinh.
- Bảo vệ log bằng mã hóa, kiểm soát truy cập và backup.
- Ghi audit cho thao tác truy cập, export, thay đổi cấu hình và quản trị kho log.
- Cảnh báo khi pipeline log bị gián đoạn hoặc lượng log bất thường giảm về 0.

### 9.2. Append-only và WORM

Kho append-only hạn chế việc sửa sự kiện đã ghi. WORM (Write Once, Read Many) có thể giúp giữ dữ liệu trong thời hạn đã định. Cần kiểm tra khả năng cấu hình retention lock, legal hold, phân quyền quản trị và quy trình hết hạn. Không nên tuyên bố log “bất biến tuyệt đối” chỉ vì lưu trên một dịch vụ có nhãn WORM; quyền quản trị, cấu hình retention và quy trình vận hành vẫn cần được kiểm soát.

### 9.3. Hash chain hoặc chữ ký

Có thể dùng hash chain, chữ ký số hoặc checksum định kỳ để phát hiện thay đổi nội dung. Cơ chế cần:

- Xác định chính xác byte/canonical representation được băm.
- Quản lý khóa ký riêng biệt và có rotation.
- Lưu checkpoint/hash ở miền kiểm soát độc lập.
- Kiểm tra định kỳ và ghi nhận kết quả verification.
- Có quy trình xử lý khi phát hiện sai lệch.

Hash không mã hóa dữ liệu và không ngăn người có quyền sửa nếu họ có thể tính lại toàn bộ chuỗi và thay checkpoint. Cần lưu checkpoint độc lập và kiểm soát quyền.

### 9.4. Đồng bộ thời gian

Thời gian audit phải đáng tin cậy. Cần đồng bộ đồng hồ theo nguồn thời gian được quản trị, ghi timezone hoặc UTC offset, phân biệt event time và recorded time, theo dõi clock drift. Không dùng timestamp do client tự gửi làm bằng chứng duy nhất về thời điểm.

## 10. Phân quyền xem và quản trị audit log

Audit log thường chứa thông tin nhạy cảm hơn một số màn hình nghiệp vụ. Cần thiết kế quyền riêng.

### 10.1. Vai trò tham khảo

| Vai trò | Quyền phù hợp |
| --- | --- |
| Business user | Xem lịch sử chứng từ thuộc phạm vi công việc nếu được phép |
| Process owner | Xem sự kiện thuộc quy trình và xử lý ngoại lệ |
| ERP administrator | Hỗ trợ kỹ thuật; quyền xem log nhạy cảm phải được giới hạn |
| Security analyst | Điều tra truy cập và hành vi bất thường theo phạm vi |
| Internal auditor | Truy cập bằng chứng chỉ đọc, có ghi nhận việc xem/export |
| Log platform administrator | Quản trị hạ tầng lưu trữ; không tự quyết định nội dung nghiệp vụ |
| Data protection/privacy officer | Rà soát quyền riêng tư, masking và retention |

### 10.2. Least privilege

- Chỉ cấp quyền xem theo pháp nhân, module và mức dữ liệu cần thiết.
- Tách quyền tìm kiếm, xem chi tiết, export và quản trị retention.
- Hạn chế export hàng loạt và yêu cầu lý do/ticket.
- Dùng MFA cho truy cập đặc quyền.
- Rà soát quyền định kỳ và thu hồi khi thay đổi vai trò.
- Ghi audit cả hành động xem, tìm kiếm rộng và tải log nhạy cảm khi phù hợp.

### 10.3. Quản trị viên và quyền khẩn cấp

Quản trị viên có thể cần quyền rộng để xử lý sự cố, nhưng quyền này phải được kiểm soát bằng phê duyệt, thời hạn, lý do, session trace và rà soát độc lập. Break-glass không được trở thành tài khoản thường dùng. Mọi lần kích hoạt và thao tác trong phiên khẩn cấp phải có audit event và người rà soát sau sự kiện.

## 11. Lưu giữ, archive và xóa theo chính sách

Không có một thời hạn lưu audit log áp dụng cho mọi loại dữ liệu và mọi doanh nghiệp. Thời hạn phụ thuộc yêu cầu pháp lý, kiểm toán, hợp đồng, chính sách nội bộ, mục đích xử lý dữ liệu và khả năng điều tra.

### 11.1. Xây dựng retention matrix

| Nhóm log | Tiêu chí quyết định thời hạn | Cách xử lý |
| --- | --- | --- |
| Tài chính/kế toán | Quy định kế toán, thuế, kiểm toán và kỳ lưu hồ sơ | Lưu theo chính sách được pháp chế/tài chính duyệt |
| Truy cập và bảo mật | Mức độ rủi ro, yêu cầu điều tra và chính sách an ninh | Lưu tập trung, có thể phân tầng nóng/lạnh |
| Thay đổi master data | Tác động hợp đồng, thanh toán và truy vết | Liên kết với lịch sử master và chứng từ |
| Quyền và cấu hình | Yêu cầu kiểm soát đặc quyền và SoD | Lưu lịch sử cấp/thu hồi và thay đổi policy |
| Xuất dữ liệu | Phân loại dữ liệu, mục đích và điều tra truy cập | Giới hạn truy cập và retention theo chính sách |
| Tích hợp | Yêu cầu truy vết message và giao dịch | Lưu metadata, trạng thái và reference cần thiết |

### 11.2. Archive và legal hold

Trước khi archive, cần kiểm tra dữ liệu có thể tìm kiếm, đọc và xác minh tính toàn vẹn. Nếu có điều tra, tranh chấp hoặc legal hold, phải ngăn xóa theo lịch thông thường cho tới khi người có thẩm quyền giải phóng hold.

### 11.3. Xóa hết hạn

Việc xóa phải có quy tắc, phê duyệt và bằng chứng thực hiện. Không xóa log tùy tiện để giảm dung lượng hoặc che sự cố. Khi chính sách yêu cầu xóa dữ liệu cá nhân, cần phối hợp với pháp chế/privacy để xác định phần nào phải xóa, phần nào được giữ theo nghĩa vụ lưu trữ và cách ẩn danh phù hợp.

## 12. Giám sát và cảnh báo thao tác nhạy cảm

Audit log cần được phân tích để phát hiện hành vi bất thường, không chỉ lưu lại rồi chờ kiểm toán.

### 12.1. Quy tắc cảnh báo tham khảo

| Quy tắc | Điều kiện ví dụ | Mức ưu tiên |
| --- | --- | --- |
| Thay đổi tài khoản ngân hàng | Beneficiary/bank detail thay đổi hoặc được kích hoạt | Critical |
| Tự duyệt | Maker và approver là cùng actor hoặc cùng identity không được phép | Critical |
| Cấp quyền đặc quyền | Admin role hoặc quyền nhạy cảm được cấp | Critical |
| Dùng break-glass | Phiên khẩn cấp được kích hoạt | High/Critical |
| Thay đổi audit policy | Giảm mức ghi log, retention hoặc quyền xem log thay đổi | Critical |
| Mass export | Xuất vượt ngưỡng hoặc ngoài khung giờ/phạm vi bình thường | High |
| Sửa journal đã ghi sổ | Journal bị sửa/đảo hoặc kỳ được mở lại | High/Critical |
| Điều chỉnh tồn kho lớn | Điều chỉnh vượt ngưỡng được duyệt | High |
| Thất bại xác thực lặp lại | Nhiều lần thất bại hoặc pattern bất thường | Medium/High |
| Service account bất thường | Tài khoản chạy từ nguồn hoặc thời gian ngoài baseline | High |
| Tắt pipeline log | Không nhận log hoặc backlog vượt SLA | Critical |

Ngưỡng cụ thể phải dựa trên volume, lịch làm việc, quy trình và mức trọng yếu. Cần tránh cảnh báo quá nhạy khiến người vận hành bỏ qua cảnh báo thật.

### 12.2. Phân biệt bất thường và vi phạm

Một thao tác ngoài giờ hoặc một lần export lớn có thể hợp lệ nếu thuộc cutover hoặc kiểm toán. Cảnh báo là tín hiệu để kiểm tra, không tự động kết luận gian lận. Cần đối chiếu ticket, lịch thay đổi, approval, vai trò và phạm vi dữ liệu.

### 12.3. Phân nhóm và tương quan cảnh báo

Nhiều event có thể thuộc cùng một hành động: đăng nhập, mở màn hình, sửa master, gửi duyệt và commit. Nên nhóm theo actor, object, correlation ID, thời gian và ticket để giảm cảnh báo trùng, nhưng vẫn giữ nguyên từng event gốc.

## 13. Điều tra một thao tác nhạy cảm

Một cuộc điều tra cần tái dựng chuỗi sự kiện từ yêu cầu tới kết quả, kiểm tra bằng chứng độc lập và ghi lại kết luận.

### 13.1. Câu hỏi điều tra

1. Sự kiện nào đã xảy ra và đối tượng nào bị tác động?
2. Actor là người, service account hay hệ thống nào?
3. Người khởi tạo và người thực hiện có khác nhau không?
4. Hành động được thực hiện lúc nào, theo timezone nào?
5. Trạng thái trước và sau thay đổi là gì?
6. Có approval, ticket hoặc lý do nghiệp vụ không?
7. Quyền nào cho phép thao tác?
8. Có event liên quan trước/sau hoặc request từ hệ thống ngoài không?
9. Thay đổi đã commit và gây ảnh hưởng nghiệp vụ chưa?
10. Có dấu hiệu log bị thiếu, trễ, sửa hoặc xóa không?

### 13.2. Quy trình điều tra

1. Tiếp nhận cảnh báo hoặc yêu cầu kiểm toán, ghi incident/case ID.
2. Xác định phạm vi actor, object, thời gian và pháp nhân.
3. Bảo toàn log liên quan và áp dụng legal hold nếu cần.
4. Truy vấn audit log, security log, workflow, integration và business history.
5. Đối chiếu approval, ticket, source document và kết quả ở hệ thống đích.
6. Kiểm tra quyền tại thời điểm thao tác, không chỉ quyền hiện tại.
7. Đánh giá tác động dữ liệu, tài chính, vận hành và riêng tư.
8. Ghi kết luận, nguyên nhân, bằng chứng và mức độ tin cậy.
9. Chuyển xử lý khắc phục cho owner và theo dõi tới khi đóng.

### 13.3. Bảo toàn bằng chứng

Khi trích xuất log phục vụ điều tra:

- Ghi người trích xuất, thời điểm, truy vấn và phạm vi.
- Giữ bản gốc ở chế độ chỉ đọc.
- Tính checksum cho gói bằng chứng khi phù hợp.
- Ghi chain of custody và các lần chuyển giao.
- Giới hạn người được xem và chia sẻ.
- Không chỉnh sửa nội dung log gốc để thuận tiện trình bày.

## 14. Ví dụ: thay đổi tài khoản ngân hàng nhà cung cấp

### 14.1. Tình huống

Nhà cung cấp đề nghị thay tài khoản nhận tiền. Nhân viên mua hàng tạo yêu cầu thay đổi; kiểm soát viên xác minh qua đầu mối đã đăng ký; trưởng mua hoặc người có thẩm quyền phê duyệt theo quy trình; sau đó master data mới được kích hoạt.

### 14.2. Các event cần ghi

| Bước | Event | Trường trọng yếu |
| --- | --- | --- |
| Tạo yêu cầu | SUPPLIER_BANK_CHANGE_REQUESTED | Actor, supplier ID, request ID, lý do |
| Xác minh | BENEFICIARY_VERIFICATION_COMPLETED | Người xác minh, phương thức, kết quả, reference |
| Phê duyệt | MASTER_CHANGE_APPROVED | Approver, approval ID, workflow step |
| Cập nhật | SUPPLIER_BANK_DETAILS_UPDATED | Field changed, before/after masked, target version |
| Kích hoạt | BENEFICIARY_ACTIVATED | Effective time, actor/system, status |
| Thanh toán | PAYMENT_INSTRUCTION_CREATED/SENT | Vendor, beneficiary version, payment ID |

### 14.3. Điều tra khi có sai lệch

Nếu khoản thanh toán đi tới tài khoản không mong muốn:

- Kiểm tra yêu cầu thay đổi và bằng chứng xác minh.
- Xác định ai đã sửa và ai đã phê duyệt.
- So sánh beneficiary version tại thời điểm tạo lệnh.
- Kiểm tra có thao tác bypass workflow hoặc dùng quyền khẩn cấp không.
- Truy vết payment ID tới bank reference và sao kê.
- Xác định thời điểm có thể ngăn hoặc thu hồi giao dịch.
- Bảo toàn log và thông báo các owner có thẩm quyền.

Không kết luận trách nhiệm chỉ từ tên tài khoản trong một log; cần xác minh actor, delegated identity, service account và quyền tại thời điểm thao tác.

## 15. Ví dụ: cấp quyền và thay đổi approval matrix

Một quản trị viên cấp role Payment Approver cho người dùng đang có role Payment Maker. Nếu không kiểm tra SoD, người đó có thể lập và tự duyệt thanh toán.

Audit event cần ghi:

- Người cấp quyền và người nhận quyền.
- Role/privilege trước và sau.
- Phạm vi pháp nhân, công ty hoặc tài khoản.
- Lý do, ticket và approval reference.
- Thời điểm hiệu lực và thời hạn nếu là quyền tạm thời.
- Kết quả kiểm tra xung đột SoD.
- Người phê duyệt và người rà soát sau cấp quyền.

Nếu thay approval matrix, phải lưu version cũ/mới, rule thay đổi, người đề nghị, người duyệt, thời điểm hiệu lực và các workflow bị ảnh hưởng. Không chỉ log “configuration updated”.

## 16. Ví dụ: sửa journal, điều chỉnh kho và thao tác hàng loạt

### 16.1. Journal

Audit cần ghi journal ID, company code, fiscal period, account, amount, currency, posting status, actor, approver, reversal reference và lý do. Với journal đã ghi sổ, sửa thường cần chứng từ đảo hoặc quy trình điều chỉnh; không ghi đè lịch sử làm mất dấu vết.

### 16.2. Điều chỉnh tồn kho

Ghi SKU, warehouse, location, lot/serial, trạng thái, quantity trước/sau, UOM, reason code, reference kiểm kê, người duyệt và target material document. Một điều chỉnh 100 chiếc phải truy được tới chứng từ kiểm kê hoặc lý do đã duyệt.

### 16.3. Mass update

Ghi batch ID, filter/selection criteria, số bản ghi dự kiến, số thành công, thất bại, bỏ qua, người chạy, script/job version và danh sách object ID hoặc tham chiếu có thể truy xuất. Không lưu một payload hàng triệu dòng vào một event duy nhất; dùng parent event và child event hoặc manifest có liên kết.

## 17. Giám sát audit log trong tích hợp và migration

Audit log không chỉ dành cho người thao tác trực tiếp trên giao diện ERP. Tích hợp và migration cũng có thể thay đổi dữ liệu nhạy cảm hàng loạt.

### 17.1. Tích hợp

Với mỗi lần tạo/sửa đối tượng qua API hoặc middleware, cần liên kết:

- Source system và integration identity.
- Initiating user hoặc business process nếu có.
- Request ID, correlation ID và message ID.
- Mapping/schema version.
- Target object ID và commit result.
- Số bản ghi thành công, bị từ chối và retry.

### 17.2. Migration

Với migration run, ghi:

- Migration run ID, source snapshot và target environment.
- Người phê duyệt và người thực hiện.
- Tool/script/mapping version.
- Phạm vi object và control totals.
- Kết quả nạp, lỗi, quarantine và reconciliation.
- Reset, retry, rollback hoặc corrective action.

Không ghi nhận một lần nạp dữ liệu là do người dùng cuối thực hiện nếu thực tế do migration service account chạy. Cần liên kết người phê duyệt/khởi tạo với tài khoản dịch vụ và run ID.

### 17.3. Thay đổi cấu hình tích hợp

Thay endpoint, certificate reference, schedule, retry policy hoặc mapping có thể ảnh hưởng tính đầy đủ dữ liệu và bảo mật. Cần ghi ai thay, phiên bản cũ/mới, change ticket, người duyệt, thời điểm triển khai và kết quả smoke test.

## 18. Kiến trúc thu thập và lưu trữ audit log

Một kiến trúc tham khảo:

~~~mermaid
flowchart LR
    A["ERP modules"] --> D["Audit event producer"]
    B["Identity / workflow"] --> D
    C["Integration / migration"] --> D
    D --> E["Durable event channel"]
    E --> F["Validation and enrichment"]
    F --> G["Central audit store"]
    G --> H["Search / reporting"]
    G --> I["SIEM / alerting"]
    G --> J["Archive / WORM"]
    I --> K["Incident workflow"]
~~~

### 18.1. Thành phần chính

- **Event producer:** phát sinh audit event tại điểm có ngữ nghĩa nghiệp vụ.
- **Durable channel:** hàng đợi hoặc cơ chế chuyển log có khả năng chịu lỗi.
- **Validation/enrichment:** kiểm tra schema, bổ sung metadata và loại bỏ secret theo policy.
- **Central audit store:** kho lưu trữ tập trung có kiểm soát truy cập.
- **Search/reporting:** tra cứu, báo cáo và hỗ trợ kiểm toán.
- **SIEM/alerting:** tương quan sự kiện và cảnh báo.
- **Archive/WORM:** lưu trữ dài hạn theo retention.
- **Incident workflow:** quản lý điều tra, owner, bằng chứng và khắc phục.

### 18.2. Kiểm soát pipeline log

Pipeline audit cũng là một hệ thống cần giám sát. Theo dõi:

- Event expected/produced/received/persisted.
- Queue depth và oldest event age.
- Schema validation failure.
- Dropped event hoặc retry.
- Storage capacity và retention job.
- Search/index lag.
- Integrity verification result.
- Trạng thái connector tới SIEM/archive.

Nếu pipeline log bị dừng, phải phát cảnh báo độc lập. Không thể dựa vào chính audit pipeline đang lỗi để là kênh duy nhất thông báo rằng audit pipeline đã lỗi.

### 18.3. Khi audit pipeline tạm thời không khả dụng

Thiết kế phải quy định cách ứng dụng phản ứng khi không thể ghi audit event. Không có một lựa chọn duy nhất cho mọi thao tác:

- Với thao tác có rủi ro rất cao như thay đổi beneficiary, cấp quyền quản trị hoặc sửa audit policy, có thể yêu cầu audit event được ghi bền vững trước khi cho phép commit, hoặc tạm chặn thao tác nếu không thể bảo đảm bằng chứng.
- Với thao tác ít rủi ro hơn, có thể dùng transactional outbox hoặc durable local buffer để giữ event và chuyển tiếp khi pipeline phục hồi, miễn là có giới hạn dung lượng, mã hóa, kiểm soát truy cập và cảnh báo.
- Không được âm thầm bỏ event, tự đánh dấu đã lưu hoặc tiếp tục vô hạn khi vùng đệm đầy.
- Nếu buffer gần đầy hoặc vượt ngưỡng tuổi, phải cảnh báo và áp dụng chính sách fail-closed/fail-open đã được chủ quy trình, an ninh và vận hành phê duyệt.
- Sau phục hồi, kiểm tra số lượng event đã phát, đang chờ và đã lưu; đối soát sequence/ID để phát hiện mất hoặc trùng.

Quyết định fail-closed có thể làm gián đoạn quy trình nghiệp vụ; fail-open có thể tạo khoảng trống bằng chứng. Phải đánh giá tác động, xác định nhóm thao tác áp dụng và diễn tập trước go-live.

## 19. Chỉ số chất lượng audit

| KPI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Audit event coverage | Số thao tác nhạy cảm có event / tổng thao tác nhạy cảm được xác định | Độ bao phủ |
| Actor attribution rate | Event xác định được actor/initiator / tổng event cần attribution | Khả năng quy trách nhiệm |
| Required field completeness | Giá trị trường bắt buộc hợp lệ / tổng trường bắt buộc | Chất lượng event |
| Audit delivery success | Event lưu bền vững / event được phát | Độ tin cậy pipeline |
| Event latency | Recorded time − event time | Độ trễ ghi log |
| Integrity verification pass rate | Số checkpoint kiểm tra đạt / tổng checkpoint | Khả năng phát hiện can thiệp |
| Alert acknowledgement time | Thời gian từ alert đến khi owner nhận xử lý | Khả năng phản ứng |
| Investigation closure time | Thời gian từ mở case đến kết luận/đóng | Hiệu quả điều tra |
| Unattributed privileged action count | Số thao tác đặc quyền không xác định được người/nguồn | Rủi ro trách nhiệm |
| Retention compliance | Số log còn trong thời hạn chính sách / số log cần lưu | Tuân thủ lưu giữ |

Không chỉ tối ưu số lượng log. Một triệu event thiếu actor hoặc object ID có thể kém giá trị hơn một tập event nhỏ nhưng đầy đủ và có thể truy vết. Cần đo theo nhóm thao tác trọng yếu và mức rủi ro.

## 20. RACI và trách nhiệm theo dõi thao tác nhạy cảm

| Hoạt động | Process/Data Owner | ERP/Security Admin | SOC/IT Operations | Internal Audit | Privacy/Legal |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xác định thao tác nhạy cảm | A/R | C | C | C | C |
| Định nghĩa event và field nghiệp vụ | A | R | C | C | C |
| Xây dựng audit producer/pipeline | C | A/R | R | I | C |
| Bảo vệ kho log và retention | C | R | A/R | C | C |
| Theo dõi alert và incident | C | R | A/R | I | C |
| Điều tra nghiệp vụ | A/R | C | R | C | C |
| Rà soát bằng chứng độc lập | C | I | C | A/R | C |
| Duyệt retention/legal hold | C | R | C | C | A/R |
| Khắc phục quyền hoặc quy trình | A/R | R | C | C | C |

RACI là mẫu tham khảo. Cần chỉ định rõ người chịu trách nhiệm cuối cùng cho từng quyết định. Quản trị viên vận hành log không nên tự điều tra và tự kết luận một sự kiện có liên quan đến quyền của chính mình mà không có rà soát độc lập.

## 21. Kiểm thử audit trong SIT/UAT

Audit log cần được kiểm thử như một yêu cầu chức năng và kiểm soát phi chức năng.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| AUD-T01 | Tạo supplier mới | Ghi actor, object ID, field và outcome |
| AUD-T02 | Sửa beneficiary code | Ghi before/after đã mask, request và approval |
| AUD-T03 | Người không đủ quyền sửa bank detail | Ghi DENIED và actor; dữ liệu không đổi |
| AUD-T04 | Maker tự duyệt payment | Workflow chặn và có event từ chối |
| AUD-T05 | Cấp role đặc quyền | Ghi người cấp, người nhận, scope và approval |
| AUD-T06 | Dùng break-glass | Ghi lý do, thời hạn, session và reviewer |
| AUD-T07 | Service account tạo chứng từ qua API | Ghi integration identity và correlation ID |
| AUD-T08 | Mass update chỉ thành công một phần | Ghi tổng dự kiến, thành công, lỗi và batch |
| AUD-T09 | Transaction rollback | Audit outcome phản ánh không commit |
| AUD-T10 | Audit pipeline tạm ngừng | Có queue/retry và cảnh báo độc lập |
| AUD-T11 | Người dùng thường thử xóa audit log | Bị từ chối và có security/audit event |
| AUD-T12 | Quản trị log export dữ liệu | Ghi actor, query, phạm vi và lý do |
| AUD-T13 | Thay retention policy | Ghi before/after, approval và alert |
| AUD-T14 | Clock lệch giữa hai hệ thống | Phát hiện hoặc thể hiện event time/recorded time |
| AUD-T15 | Log chứa dữ liệu nhạy cảm | Masking và access policy được áp dụng |
| AUD-T16 | Điều tra theo correlation ID | Truy vết được workflow, ERP, integration và kết quả |

### 21.1. Tiêu chí nghiệm thu

- Tất cả thao tác nhạy cảm trong phạm vi có event theo schema đã duyệt.
- Actor và initiator được phân biệt đúng.
- Event thành công/thất bại/partial phản ánh đúng kết quả.
- Before/after đủ để điều tra và tuân thủ chính sách dữ liệu.
- Log có thể tìm kiếm theo actor, object, event ID và correlation ID.
- Người dùng không thể sửa/xóa bằng chứng ngoài quy trình.
- Cảnh báo đến đúng owner và có SLA.
- Retention, archive, backup và legal hold được kiểm chứng.
- Các thao tác xem/export/quản trị log cũng được audit.

## 22. Runbook khi phát hiện thao tác nhạy cảm bất thường

1. Ghi nhận alert/case ID, thời điểm và mức độ.
2. Xác định actor, initiator, object, action và outcome.
3. Bảo toàn audit/security/workflow log liên quan.
4. Kiểm tra quyền và approval tại thời điểm sự kiện.
5. Tìm các event trước/sau bằng correlation ID, session ID và object ID.
6. Xác định thay đổi đã commit hay chỉ là yêu cầu thất bại.
7. Đánh giá tác động tới tài chính, dữ liệu, quyền và vận hành.
8. Nếu cần, cô lập tài khoản/phiên hoặc tạm dừng quy trình theo thẩm quyền.
9. Chuyển owner nghiệp vụ, an ninh, privacy hoặc pháp chế xử lý.
10. Khắc phục bằng chức năng được hỗ trợ, giữ nguyên lịch sử.
11. Rà soát quyền, mapping, workflow hoặc cấu hình liên quan.
12. Ghi kết luận, bằng chứng, hành động phòng ngừa và người phê duyệt đóng case.

Không xóa event hoặc sửa trực tiếp audit store để “làm sạch” lịch sử. Nếu cần sửa dữ liệu nghiệp vụ, tạo giao dịch điều chỉnh mới có audit trail và liên kết với sự cố ban đầu.

## 23. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ghi log đăng nhập | Không biết người dùng thay đổi dữ liệu nào | Audit ở cấp nghiệp vụ và object |
| Ghi tất cả dưới một service account | Không truy được người khởi tạo | Liên kết initiating user, client và correlation |
| Chỉ ghi thao tác thành công | Bỏ sót hành vi bị từ chối hoặc lỗi | Ghi denied, rejected, failed và partial |
| Ghi “record updated” mà không có field | Không biết thay đổi gì | Lưu changed fields và before/after phù hợp |
| Lưu toàn bộ payload | Lộ PII, tài khoản và secret | Data minimization và masking |
| Cho quản trị viên xóa log | Mất bằng chứng và xung đột nhiệm vụ | Tách quyền, append-only và audit quản trị |
| Chỉ lưu log trong ERP | Có thể mất log khi hệ thống bị xâm nhập/sự cố | Gửi bản sao sang vùng độc lập |
| Không đồng bộ thời gian | Khó dựng lại trình tự sự kiện | Trusted time, timezone và clock monitoring |
| Coi hash là bảo mật dữ liệu | Hash không che nội dung | Mã hóa, access control và integrity riêng |
| Cảnh báo mọi thao tác | Alert fatigue, bỏ sót sự kiện trọng yếu | Risk-based rules và correlation |
| Không audit thao tác xem/export log | Không biết ai truy cập bằng chứng nhạy cảm | Audit cả log access và export |
| Không có owner xử lý alert | Cảnh báo không được khắc phục | RACI, SLA và escalation |

## 24. Checklist nghiệm thu audit log và trách nhiệm

- [ ] Có danh mục thao tác nhạy cảm theo module và mức rủi ro.
- [ ] Phân biệt audit, security, application, integration và database log.
- [ ] Event schema có event ID, actor, action, object, time, outcome và context.
- [ ] Ghi được initiating user, service account, delegation và impersonation.
- [ ] Có before/after hoặc changed fields theo chính sách dữ liệu.
- [ ] Ghi nhận success, denied, rejected, failed, partial và pending.
- [ ] Có correlation ID nối workflow, API, ERP document và batch.
- [ ] Có cơ chế đảm bảo event được ghi bền vững cùng kết quả transaction.
- [ ] Audit store được bảo vệ, phân quyền và tách nhiệm vụ quản trị.
- [ ] Có kiểm tra integrity, backup, archive và retention.
- [ ] Đồng hồ và timezone được quản lý nhất quán.
- [ ] Có masking, data minimization và không lưu secret.
- [ ] Có audit cho hành động xem, export và thay đổi chính sách log.
- [ ] Có cảnh báo cho thao tác đặc quyền và thay đổi trọng yếu.
- [ ] Alert có owner, severity, SLA, escalation và runbook.
- [ ] Điều tra có case ID, chain of custody và bằng chứng độc lập.
- [ ] SIT/UAT kiểm tra thao tác thành công, thất bại, partial và pipeline outage.
- [ ] Process Owner, ERP/Security Admin, Operations và Internal Audit ký đúng phạm vi.

**Nguyên tắc cần nhớ:** audit log phải trả lời được ai đã làm gì, trên đối tượng nào, vào thời điểm nào, theo quyền và phê duyệt nào, kết quả ra sao và ai chịu trách nhiệm theo dõi. Ghi log là bước đầu; giá trị kiểm soát chỉ hình thành khi log đầy đủ, có thể truy vết, được bảo vệ, được giám sát và có người xử lý. Với thao tác nhạy cảm, hãy thiết kế trách nhiệm và bằng chứng ngay từ đầu dự án ERP, thay vì chờ sự cố mới tìm cách khôi phục lịch sử.
