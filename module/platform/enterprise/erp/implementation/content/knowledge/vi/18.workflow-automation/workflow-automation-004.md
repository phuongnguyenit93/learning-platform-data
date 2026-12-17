# Xử lý workflow không tìm được người duyệt, người duyệt vắng mặt hoặc chứng từ chờ quá hạn bằng tuyến ngoại lệ

## 1. Vì sao workflow ERP cần tuyến ngoại lệ?

Workflow ERP thường chuyển chứng từ qua nhiều bước kiểm tra và phê duyệt: yêu cầu mua hàng, đơn mua, hóa đơn nhà cung cấp, thanh toán, điều chỉnh tồn kho, đơn bán, chiết khấu hoặc bút toán. Luồng chuẩn thường giả định rằng hệ thống luôn tìm được người duyệt phù hợp, người đó đang làm việc và sẽ xử lý đúng hạn. Thực tế có thể khác: chức danh đã đổi nhưng ma trận phê duyệt chưa cập nhật; người duyệt nghỉ phép hoặc nghỉ việc; chứng từ bị giữ vì thiếu dữ liệu; thông báo không đến; hoặc người duyệt đã nhận nhưng không xử lý.

Nếu workflow không có cách xử lý, chứng từ có thể nằm vô thời hạn, giao dịch bị trễ, người dùng tìm cách gửi lại hoặc nhờ quản trị viên sửa trực tiếp. Nếu tự động chuyển chứng từ sang bất kỳ người nào hoặc tự phê duyệt khi hết giờ, hệ thống lại có nguy cơ vượt thẩm quyền, vi phạm phân tách nhiệm vụ (SoD) và làm mất dấu vết trách nhiệm.

Trong dịch vụ **ERP_IMPLEMENTATION**, tuyến ngoại lệ là một phần của thiết kế quy trình đích, cấu hình workflow, phân quyền, tích hợp, kiểm thử liên phòng ban, chuyển đổi hệ thống và hỗ trợ vận hành. Một thiết kế tốt phải trả lời được: **khi nào phát hiện ngoại lệ, ai chịu trách nhiệm xử lý, chứng từ được chuyển tới đâu, điều kiện nào cho phép tiếp tục và bằng chứng nào chứng minh việc xử lý hợp lệ**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt ba tình huống: không tìm được người duyệt, người duyệt vắng mặt và chứng từ chờ quá hạn.
2. Thiết kế bộ phân giải người duyệt (approver resolver) và tuyến dự phòng có kiểm soát.
3. Phân biệt nhắc việc, chuyển cấp, ủy quyền và tái phân công.
4. Thiết lập SLA, bộ đếm thời gian, lịch làm việc và điều kiện tạm dừng.
5. Bảo vệ SoD, hạn mức, pháp nhân và quyền dữ liệu khi dùng tuyến ngoại lệ.
6. Xử lý workflow lỗi kỹ thuật, thông điệp gửi trùng và trạng thái không nhất quán.
7. Xây dựng RACI, audit trail, KPI và bộ test SIT/UAT cho các tình huống ngoại lệ.

## 2. Ba tình huống phải xử lý khác nhau

| Tình huống | Dấu hiệu | Nguyên nhân thường gặp | Hành động chính |
| --- | --- | --- | --- |
| **Không tìm được người duyệt (No approver found)** | Engine không phân giải được người dùng hoặc nhóm duyệt hợp lệ khi tạo bước phê duyệt | Thiếu mapping chức danh, đơn vị, cost center, pháp nhân, hạn mức; người giữ vai trò đã rời tổ chức; dữ liệu tổ chức sai | Giữ chứng từ ở trạng thái chờ xử lý tuyến, báo lỗi có mã và chuyển tới workflow owner/đầu mối quản trị được chỉ định |
| **Người duyệt vắng mặt (Approver unavailable)** | Người duyệt đã được xác định nhưng không thể xử lý trong khoảng thời gian cần thiết | Nghỉ phép, công tác, tài khoản khóa, nghỉ việc, sự cố đăng nhập | Dùng ủy quyền hợp lệ, người thay thế đã được duyệt hoặc tái phân công theo chính sách |
| **Chứng từ chờ quá hạn (Overdue/pending approval)** | Người duyệt còn hiệu lực nhưng chưa hành động trong SLA | Quá tải, thông báo thất lạc, tranh chấp nghiệp vụ, thiếu thông tin, ưu tiên thấp | Nhắc việc, cảnh báo, chuyển cấp; chỉ tái phân công khi có căn cứ và thẩm quyền |

Ba tình huống có thể nối tiếp nhau. Ví dụ, chứng từ quá hạn được chuyển cấp nhưng người quản lý cũng không có trong ma trận phê duyệt; lúc này phát sinh thêm **No approver found** ở tuyến chuyển cấp. Vì vậy cần thiết kế tuyến ngoại lệ có khả năng kiểm tra chính nó, tránh tạo ra một vòng chuyển cấp không có điểm kết thúc.

### 2.1. Không đồng nhất các hành động

- **Reminder – nhắc việc:** gửi thông báo cho người đang có trách nhiệm; không đổi người sở hữu bước phê duyệt.
- **Escalation – chuyển cấp:** thông báo hoặc chuyển trách nhiệm xử lý lên cấp quản lý/đầu mối được quy định; không mặc nhiên cấp quyền phê duyệt.
- **Delegation – ủy quyền:** cho một người khác thực hiện quyền trong phạm vi, thời hạn và điều kiện đã được phê duyệt.
- **Reassignment – tái phân công:** thay người chịu trách nhiệm của bước đang chờ theo quy tắc được kiểm soát.
- **Re-route – định tuyến lại:** tính lại tuyến phê duyệt dựa trên dữ liệu hoặc chính sách đã sửa; cần giữ lịch sử tuyến cũ và lý do.
- **Auto-approval – tự động phê duyệt:** hệ thống tự chuyển trạng thái thành Approved; đây là một quyền quyết định nghiệp vụ đặc biệt, không phải biện pháp xử lý mặc định khi quá hạn.

**Hết SLA không đồng nghĩa chứng từ được phê duyệt.** Bộ đếm thời gian có thể kích hoạt nhắc việc, chuyển cấp hoặc tạo case hỗ trợ; không được tự động bỏ qua phê duyệt bắt buộc trừ khi chính sách đã quy định rõ một cơ chế tự động hợp lệ cho loại giao dịch cụ thể.

## 3. Nguyên tắc thiết kế tuyến ngoại lệ

### 3.1. Giữ nguyên thẩm quyền nghiệp vụ

Tuyến dự phòng phải đáp ứng cùng các điều kiện về hạn mức, pháp nhân, loại chứng từ, ngân sách và SoD như tuyến chuẩn. Không chuyển chứng từ lên một tài khoản quản trị viên chỉ vì tài khoản đó có thể thao tác được.

### 3.2. Có owner cho mọi trạng thái chờ

Mỗi bước đang chờ phải có:

- Người hoặc nhóm chịu trách nhiệm hiện tại.
- Thời điểm bắt đầu chờ và hạn xử lý.
- Trạng thái và lý do đang chờ.
- Đầu mối nhận escalations nếu không xử lý.
- Hành động được phép và điều kiện kết thúc.

Nếu không tìm được approver, chứng từ phải có **exception owner** được xác định trước, chẳng hạn workflow support queue hoặc process owner; không để một task không người sở hữu trong hệ thống.

### 3.3. Không làm suy yếu kiểm soát khi chuyển tuyến

Mỗi lần nhắc, ủy quyền, tái phân công hoặc chuyển cấp phải kiểm tra lại:

- Người nhận còn hoạt động và có đúng phạm vi pháp nhân/đơn vị không?
- Người nhận có đủ hạn mức và loại quyền cần thiết không?
- Có xung đột SoD với người tạo, người nhập hoặc người đã xử lý bước trước không?
- Người nhận có được xem dữ liệu nhạy cảm của chứng từ không?
- Việc ủy quyền có còn hiệu lực tại thời điểm hành động không?

### 3.4. Không mất lịch sử và không tạo hành động lặp

Workflow cần lưu ai đã được phân công, ai đã nhận thông báo, ai chuyển tuyến, lý do, thời gian, trạng thái trước/sau và phiên bản chính sách. Nếu một timer hoặc message được gửi lại, hệ thống không được tạo hai task hoặc hai lần phê duyệt.

### 3.5. Có điểm kết thúc và cơ chế tiếp tục

Mỗi tuyến ngoại lệ phải kết thúc bằng một trong các trạng thái rõ ràng: đã phân công hợp lệ, đã ủy quyền hợp lệ, đang chờ chủ quy trình quyết định, bị từ chối, bị hủy theo quyền, hoặc được giữ để xử lý. Không để chứng từ chuyển qua nhiều cấp vô hạn.

## 4. Thiết kế bộ phân giải người duyệt (Approver Resolver)

Approver resolver xác định người hoặc nhóm có quyền phê duyệt cho một chứng từ theo quy tắc. Resolver phải sử dụng dữ liệu tổ chức và chính sách đã được quản trị, không suy đoán từ tên người dùng hoặc chọn người đang trực tuyến.

### 4.1. Các đầu vào của resolver

| Đầu vào | Ví dụ | Tác động đến quyết định |
| --- | --- | --- |
| Loại chứng từ | PO, invoice, payment, journal | Chọn ma trận phê duyệt tương ứng |
| Pháp nhân | VN01, SG01 | Giới hạn người duyệt theo đơn vị |
| Bộ phận/cost center | CC-PUR-01 | Chọn owner và cấp quản lý |
| Giá trị và tiền tệ | 450.000.000 VND | Xác định ngưỡng phê duyệt |
| Loại giao dịch | Mua thường, mua đầu tư, điều chỉnh | Áp dụng tuyến chuyên biệt |
| Người tạo/người nhập | Buyer A, AP Clerk B | Kiểm tra SoD và xung đột |
| Trạng thái chứng từ | Draft, Submitted, Returned | Xác định bước workflow hợp lệ |
| Chính sách/phiên bản | AP-Approval-v3 | Bảo đảm tuyến có thể truy vết |
| Lịch làm việc/vắng mặt | Nghỉ phép đã duyệt | Kiểm tra khả năng xử lý và delegation |

### 4.2. Thứ tự phân giải gợi ý

Một mô hình tham khảo:

1. Xác thực chứng từ đủ dữ liệu định tuyến: pháp nhân, đơn vị, loại giao dịch, giá trị, người tạo.
2. Tìm ma trận phê duyệt đúng phiên bản và ngày hiệu lực.
3. Tính cấp phê duyệt theo ngưỡng và loại chứng từ.
4. Lấy người/nhóm được chỉ định từ tổ chức hoặc approval group.
5. Kiểm tra trạng thái tài khoản, ngày hiệu lực, lịch vắng mặt và quyền hiện tại.
6. Kiểm tra SoD, phạm vi dữ liệu và hạn mức.
7. Nếu người chính vắng mặt, tìm delegate hợp lệ theo quy tắc.
8. Nếu không có người hợp lệ, tạo exception case cho owner đã định trước.
9. Lưu resolver result, policy version và lý do chọn hoặc từ chối từng ứng viên.

### 4.3. Pseudocode minh họa

~~~text
resolveApprover(document, approvalStep):
    validateRequiredRoutingFields(document)
    policy = getEffectiveApprovalPolicy(document.type, document.company, document.date)
    candidates = policy.findCandidates(document.orgUnit, document.amount, approvalStep)

    eligible = []
    for candidate in candidates:
        if not candidate.identityActive:
            continue
        if not candidate.hasRequiredRoleAndScope(document):
            continue
        if not candidate.withinApprovalLimit(document.amount, document.currency):
            continue
        if violatesSoD(candidate, document):
            continue
        if candidate.isUnavailable:
            delegate = findValidDelegate(candidate, document, approvalStep)
            if delegate is not null and passesAllChecks(delegate, document):
                eligible.append(delegate)
            continue
        eligible.append(candidate)

    if eligible is empty:
        createNoApproverException(document, approvalStep, policy.version)
        return WAITING_FOR_ROUTE_RESOLUTION

    return assignAccordingToPolicy(eligible)
~~~

Đây là logic khái niệm, không phải cú pháp của một sản phẩm ERP cụ thể. Hệ thống thực tế cần xử lý thêm nhóm duyệt, phê duyệt song song, quorum, nhiều cấp, tiền tệ quy đổi, thời điểm hiệu lực và thay đổi tổ chức.

### 4.4. Không chọn người thay thế chỉ theo cấp bậc

Người quản lý cao hơn chưa chắc có quyền duyệt mọi loại giao dịch. Người thay thế phải có **thẩm quyền được ủy quyền hoặc được chỉ định**, đúng pháp nhân, ngưỡng, loại giao dịch và không vi phạm SoD. Chức danh cao hơn không tự động tạo ra quyền trong ERP.

## 5. Tuyến khi không tìm được người duyệt

### 5.1. Nguyên nhân và cách phân loại

| Nguyên nhân | Kiểm tra | Cách xử lý |
| --- | --- | --- |
| Thiếu mapping đơn vị/cost center | Trường định tuyến có null hoặc mã không hợp lệ | Yêu cầu chủ dữ liệu sửa mapping, sau đó tính lại tuyến |
| Chức danh không có trong ma trận | Không tìm thấy role/approval group phù hợp | Process owner bổ sung/duyệt ma trận |
| Người duyệt đã nghỉ việc hoặc bị khóa | Identity không active tại thời điểm xử lý | Cập nhật tổ chức và chọn người thay thế có thẩm quyền |
| Không có cấp duyệt phù hợp ngưỡng | Giá trị vượt ngưỡng tối đa trong ma trận | Chuyển tới cấp có thẩm quyền đã được xác định hoặc ban phê duyệt |
| Dữ liệu chứng từ không đầy đủ | Thiếu pháp nhân, tiền tệ, giá trị hoặc loại giao dịch | Trả về người tạo để bổ sung; không tự gán mặc định |
| Resolver lỗi kỹ thuật | Không đọc được policy/IdP hoặc timeout | Retry có kiểm soát, tạo incident và giữ chứng từ ở trạng thái an toàn |
| Ma trận hết hiệu lực | Không có policy active cho ngày giao dịch | Chuyển workflow owner/chủ quy trình xác nhận phiên bản đúng |

### 5.2. Luồng xử lý đề xuất

~~~mermaid
flowchart TD
    A["Chứng từ gửi duyệt"] --> B["Resolver kiểm tra dữ liệu và policy"]
    B --> C{"Có approver hợp lệ?"}
    C -- "Có" --> D["Tạo task và ghi nhận người nhận"]
    C -- "Không" --> E["Giữ trạng thái Pending Route"]
    E --> F["Tạo exception case + mã lý do"]
    F --> G["Thông báo Workflow Owner / Process Owner"]
    G --> H{"Đã sửa dữ liệu hoặc có quyết định tuyến?"}
    H -- "Có" --> I["Kiểm tra lại policy, quyền và SoD"]
    I --> C
    H -- "Chưa" --> J["Theo dõi SLA ngoại lệ và chuyển cấp"]
    J --> G
~~~

### 5.3. Trạng thái chờ phân giải tuyến

Nên có trạng thái riêng như **Pending Route Resolution** hoặc **No Approver – Exception Open**. Trạng thái này khác với Pending Approval vì chưa có người duyệt được giao. UI và báo cáo cần hiển thị:

- Mã lý do: NO_ROLE, NO_SCOPE, NO_ACTIVE_USER, LIMIT_EXCEEDED, POLICY_MISSING, ROUTER_ERROR.
- Bước phê duyệt đang lỗi.
- Owner xử lý và thời hạn.
- Dữ liệu cần bổ sung hoặc quyết định đang chờ.
- Số lần thử phân giải lại và thời điểm gần nhất.

Không để chứng từ vẫn hiển thị “đang chờ người A” nếu A chưa từng được phân công hợp lệ.

## 6. Tuyến khi người duyệt vắng mặt

### 6.1. Nguồn dữ liệu vắng mặt

Tình trạng vắng mặt có thể đến từ hệ thống nhân sự, lịch nghỉ phép, lịch trực, danh bạ doanh nghiệp hoặc chức năng delegation trong ERP. Cần xác định **nguồn sự thật**, thời gian đồng bộ và cách xử lý khi dữ liệu vắng mặt chưa được cập nhật.

| Trường | Mục đích |
| --- | --- |
| Approver identity | Người duyệt gốc |
| Absence type | Nghỉ phép, công tác, nghỉ dài hạn, khóa tài khoản |
| Start/end time | Khoảng thời gian vắng mặt và múi giờ |
| Delegate identity | Người được ủy quyền |
| Scope | Loại chứng từ, pháp nhân, đơn vị, ngưỡng và hành động |
| Approval reference | Người/đơn vị phê duyệt việc ủy quyền |
| Effective date | Thời điểm bắt đầu và kết thúc |
| Revocation/status | Trạng thái hủy, hết hạn hoặc thay đổi |

### 6.2. Nguyên tắc ủy quyền

Ủy quyền phải:

- Có người ủy quyền và người nhận được xác định rõ.
- Có phê duyệt theo chính sách và ngày hiệu lực.
- Giới hạn loại chứng từ, pháp nhân, phạm vi dữ liệu và hạn mức.
- Không cho delegate vượt quyền của người ủy quyền hoặc vượt chính sách tối đa.
- Kiểm tra SoD với người tạo, người nhập và các bước đã xử lý.
- Có thời điểm hết hạn và cơ chế tự thu hồi.
- Ghi log cả người ủy quyền, delegate và hành động thực tế.

**Ủy quyền không được dùng để phá vỡ SoD.** Nếu người ủy quyền là người tạo chứng từ, không được chuyển quyền duyệt sang tài khoản khác rồi coi như đã tách nhiệm vụ mà không kiểm tra xung đột theo policy.

### 6.3. Các tình huống đặc biệt

| Tình huống | Hành động |
| --- | --- |
| Nghỉ phép có delegate đã duyệt | Chuyển task cho delegate trong scope/thời hạn hợp lệ |
| Nghỉ đột xuất, chưa có delegate | Chuyển tới backup approver được chỉ định hoặc exception owner |
| Người duyệt nghỉ việc | Thu hồi identity và quyền; tái phân giải theo tổ chức hiện hành |
| Delegate cũng vắng mặt | Tìm tuyến backup tiếp theo; giới hạn số tầng delegation |
| Ủy quyền hết hạn khi task đang chờ | Revalidate quyền; chuyển lại người chính hoặc tuyến ngoại lệ |
| Delegate không đủ hạn mức | Không nâng hạn mức tự động; chuyển cấp theo ma trận đã duyệt |
| Người duyệt trở lại khi delegate đã xử lý | Giữ nguyên quyết định hợp lệ và lịch sử; không tạo task duyệt lần hai |

### 6.4. Không dùng hộ tài khoản

Người thay thế phải đăng nhập bằng danh tính của chính mình. Không chia sẻ mật khẩu, token hoặc dùng tài khoản của người vắng mặt. Hệ thống cần ghi rõ **được ủy quyền bởi ai** nhưng actor thực hiện vẫn là delegate.

## 7. Tuyến khi chứng từ chờ quá hạn

### 7.1. Thiết kế SLA theo bước và mức rủi ro

SLA nên khác nhau theo loại chứng từ, giá trị, mức độ ảnh hưởng và thời điểm kinh doanh. Không nên đặt cùng một hạn cho một yêu cầu mua nhỏ và lệnh thanh toán có giá trị lớn.

Ví dụ minh họa:

| Loại bước | Mức ưu tiên | SLA xử lý tham khảo | Hành động khi gần hạn/quá hạn |
| --- | --- | --- | --- |
| Duyệt PR/PO thông thường | Normal | 2 ngày làm việc | Nhắc trước hạn, chuyển quản lý sau quá hạn |
| Duyệt PO vượt ngưỡng | High | 1 ngày làm việc | Nhắc sớm, chuyển cấp có thẩm quyền |
| Duyệt hóa đơn AP | Normal | 2 ngày làm việc | Nhắc người duyệt, báo AP lead |
| Duyệt thanh toán đến hạn | Critical | Theo lịch thanh toán và cut-off được duyệt | Cảnh báo trước cut-off, escalations ngay |
| Duyệt điều chỉnh tồn lớn | High | Theo SLA kho/kiểm soát | Nhắc và chuyển inventory controller |

Các thời lượng là ví dụ, doanh nghiệp phải xác nhận theo lịch làm việc, quy mô, chính sách và nghĩa vụ thực tế.

### 7.2. Nhịp nhắc và chuyển cấp

Một chuỗi tham khảo:

1. **T0 – giao task:** thông báo người duyệt, ghi thời điểm bắt đầu SLA.
2. **Trước hạn:** gửi reminder theo ngưỡng đã quy định, ví dụ khi đã sử dụng 70–80% SLA.
3. **Đến hạn:** đánh dấu Overdue, gửi nhắc lần tiếp theo và thông báo owner/manager.
4. **Quá hạn cấp 1:** chuyển cấp cho quản lý hoặc process owner; quyết định có thể tái phân công nếu policy cho phép.
5. **Quá hạn cấp 2:** đưa vào exception queue/incident hoặc báo cáo điều hành.
6. **Quá cut-off nghiệp vụ:** áp dụng phương án liên tục kinh doanh đã duyệt; không tự duyệt thay.

Escalation cần có **mốc, người nhận, hành động yêu cầu và hạn phản hồi**. Chỉ gửi email cho quản lý mà không gán owner xử lý thường không giải quyết được task đang bị treo.

### 7.3. Tính SLA theo lịch làm việc

SLA cần xác định:

- Dùng giờ làm việc hay giờ lịch.
- Múi giờ áp dụng theo pháp nhân hay trung tâm vận hành.
- Ngày nghỉ lễ, cuối tuần, ca làm và thời gian cut-off.
- Thời điểm bắt đầu: khi task được phân công thành công hay khi chứng từ được submit?
- Có tạm dừng khi thiếu thông tin hoặc chờ bên ngoài không?
- Khi đổi người duyệt, SLA giữ nguyên hay bắt đầu lại? Quy tắc phải rõ.

Ví dụ: một bước có SLA 8 giờ làm việc, được giao lúc 15:00 thứ Hai; đơn vị làm việc 08:00–17:00 và nghỉ 12:00–13:00. Nếu không có ngày nghỉ, còn 2 giờ trong ngày thứ Hai và 6 giờ vào sáng thứ Ba; hạn là 14:00 thứ Ba. Nếu chứng từ được trả về bổ sung lúc 16:00 thứ Hai và policy cho tạm dừng SLA, thời gian chờ người tạo bổ sung phải được ghi riêng, không âm thầm xóa khỏi lịch sử.

### 7.4. Tạm dừng SLA có kiểm soát

Chỉ tạm dừng khi lý do được định nghĩa, ví dụ:

- Chờ người tạo bổ sung chứng từ bắt buộc.
- Chờ xác nhận của bộ phận chuyên môn hoặc bên thứ ba.
- Hệ thống ngừng hoạt động được ghi nhận bằng incident.

Khi pause phải ghi người thực hiện, lý do, thời điểm bắt đầu/kết thúc, bằng chứng và người duyệt nếu policy yêu cầu. Không cho người duyệt tự pause vô thời hạn để tránh bị tính quá hạn.

## 8. Thiết kế trạng thái và chuyển trạng thái workflow

### 8.1. State model tham khảo

| Trạng thái | Ý nghĩa | Chuyển tiếp hợp lệ |
| --- | --- | --- |
| Draft | Đang tạo, chưa gửi | Submit, Cancel |
| Submitted | Đã gửi workflow | Resolving, Rejected, Withdrawn |
| Resolving | Engine đang tìm người duyệt | Pending Approval, Pending Route Resolution, Error |
| Pending Approval | Có người duyệt hợp lệ và task đang chờ | Approved, Rejected, Returned, Overdue |
| Pending Route Resolution | Không tìm được người duyệt hợp lệ | Pending Approval, Returned, Cancelled theo quyền |
| Approver Unavailable | Người được phân công không thể xử lý | Delegated, Reassigned, Pending Route Resolution |
| Overdue | Quá SLA nhưng chưa có quyết định | Pending Approval, Escalated, Reassigned theo policy |
| Escalated | Đã chuyển cấp, đang chờ xử lý | Pending Approval, Reassigned, Returned, Rejected |
| Returned | Trả người tạo bổ sung | Resubmitted, Cancelled |
| Approved | Đã đủ phê duyệt theo policy | Posted/Executed hoặc bước tiếp theo |
| Rejected | Bị từ chối theo quyền | Closed hoặc tạo phiên bản mới theo policy |
| Error/Retry Pending | Lỗi kỹ thuật cần xử lý | Resolving, Pending Approval, Manual Review |
| Cancelled/Withdrawn | Đã hủy/rút hợp lệ | Kết thúc; không tự mở lại không có lịch sử |

Tên trạng thái và số lượng trạng thái tùy nền tảng. Điều quan trọng là không dùng một trạng thái “Pending” chung cho cả **đang chờ người duyệt**, **chưa tìm được người duyệt**, **lỗi kỹ thuật** và **đang chờ bổ sung**.

### 8.2. Quy tắc chuyển trạng thái

- Mỗi transition có điều kiện, actor/role, kiểm tra dữ liệu và audit event.
- Chỉ trạng thái cho phép mới được nhận hành động tương ứng.
- Tái phân công không được tạo hai task cùng quyền quyết định nếu không phải phê duyệt song song.
- Sau khi đã Approved/Rejected, timer cũ phải bị vô hiệu hóa.
- Khi policy thay đổi, task đang chờ phải có quy tắc áp dụng phiên bản cũ hay tính lại; không tự thay đổi thẩm quyền giữa chừng.
- Gửi lại cùng command/event không được làm lặp transition hoặc phát sinh hai quyết định.

## 9. Tuyến ngoại lệ không được phá vỡ SoD và hạn mức

### 9.1. Những kiểm tra bắt buộc

Trước khi giao task cho người thay thế, hệ thống cần kiểm tra:

1. Identity đang hoạt động và không bị khóa.
2. Role phù hợp với loại chứng từ và hành động.
3. Scope bao gồm đúng pháp nhân, đơn vị, kho hoặc cost center.
4. Hạn mức duyệt đủ theo giá trị và tiền tệ của chứng từ.
5. Người nhận không phải người tạo/nhập hoặc người bị cấm bởi SoD.
6. Không có xung đột với người đã duyệt bước trước.
7. Delegation/backup còn hiệu lực và có phê duyệt.
8. Người nhận được quyền xem dữ liệu cần thiết, không mở rộng dữ liệu ngoài phạm vi.

### 9.2. Ví dụ minh họa

Buyer A tạo PO 450.000.000 VND cho pháp nhân VN01. Ma trận quy định:

- Trưởng bộ phận mua hàng duyệt đến 200.000.000 VND.
- Giám đốc mua hàng duyệt đến 500.000.000 VND.
- CFO duyệt trên 500.000.000 VND hoặc trường hợp đặc biệt theo chính sách.

Trưởng bộ phận mua hàng vắng mặt và có delegate là Buyer B. Buyer B chỉ có quyền lập PO, không có quyền duyệt PO. Hệ thống **không được chuyển quyền duyệt cho Buyer B** chỉ vì có khai báo delegate. Resolver phải tìm người thay thế đủ hạn mức và role, ví dụ Giám đốc mua hàng nếu người này được chỉ định hợp lệ. Nếu người này cũng vắng mặt hoặc có xung đột SoD, chuyển tới tuyến ngoại lệ đã được process owner phê duyệt.

Số tiền, ngưỡng và vai trò trong ví dụ chỉ minh họa cách kiểm tra; không phải ma trận thẩm quyền mặc định.

### 9.3. Không tự nâng hạn mức

Nếu không có người duyệt đủ hạn mức, workflow phải chuyển tới cấp có thẩm quyền đã được định nghĩa hoặc giữ chứng từ chờ quyết định. Không chia nhỏ giá trị, đổi pháp nhân, thay loại giao dịch hoặc tự nâng hạn mức để đi qua tuyến dễ hơn.

## 10. Tích hợp với HR, IdP và hệ thống thông báo

### 10.1. Nguồn dữ liệu danh tính và tổ chức

Workflow có thể phụ thuộc vào:

- HRIS: nhân viên, quản lý, phòng ban, trạng thái làm việc, ngày nghỉ.
- Identity Provider: tài khoản active/locked, nhóm, MFA và session.
- ERP organization model: pháp nhân, business unit, cost center, kho.
- Approval matrix: vai trò, hạn mức, cấp duyệt và hiệu lực.
- Calendar/absence service: nghỉ phép, lịch trực và ngày làm việc.

Phải xác định hệ thống nào là **nguồn sự thật** cho từng thuộc tính. Ví dụ HRIS có thể là nguồn chức danh, nhưng approval matrix trong ERP hoặc hệ thống quản trị workflow mới là nơi lưu ngưỡng phê duyệt. Không để hai nguồn cập nhật lẫn nhau mà không có quy tắc ưu tiên.

### 10.2. Thông báo không phải là quyết định

Email, push notification hoặc chat chỉ là kênh nhắc người dùng. Nếu gửi thông báo thất bại, task vẫn phải tồn tại trong inbox workflow và có thể được tìm thấy qua dashboard. Nếu thông báo được gửi hai lần, không được tạo hai quyết định.

### 10.3. Các sự kiện cần đồng bộ

| Sự kiện | Tác động |
| --- | --- |
| Employee created/activated | Có thể đủ điều kiện nhận role theo quy trình cấp quyền |
| Manager changed | Có thể ảnh hưởng resolver cho task mới |
| Employee suspended/terminated | Thu hồi quyền và xử lý task đang chờ |
| Absence started/ended | Bật/tắt delegation theo thời gian |
| Role/approval limit changed | Xem xét task mới và task đang chờ theo version policy |
| Notification failed | Retry gửi thông báo, không tạo lại approval task |
| ERP/IdP unavailable | Giữ trạng thái an toàn, retry và chuyển incident |

## 11. Lỗi kỹ thuật, retry và bảo toàn trạng thái

Workflow cũng có thể thất bại vì timeout, lỗi mạng, message queue, lỗi resolver hoặc đồng bộ chậm. Cần phân biệt **lỗi định tuyến nghiệp vụ** với **lỗi kỹ thuật**.

### 11.1. Nguyên tắc xử lý

- Mỗi lần khởi tạo workflow có instance ID; mỗi bước/task có ID; mỗi sự kiện có event/correlation ID.
- Command tạo task, reassignment, delegation và escalation phải có khóa chống lặp phù hợp.
- Retry có giới hạn, backoff và điều kiện dừng; không retry vô hạn.
- Lỗi không thể tự phục hồi phải vào exception queue/dead-letter queue hoặc incident có owner.
- Trước khi retry, kiểm tra thao tác trước đã commit hay chưa để tránh tạo task/approval trùng.
- Giữ thứ tự sự kiện quan trọng, đặc biệt khi người duyệt được thay đổi hoặc chứng từ bị hủy.
- Có báo cáo task không owner, timer quá hạn, message lỗi và policy không hợp lệ.

### 11.2. Ví dụ timeout khi tạo task

Giả sử engine gửi lệnh tạo approval task cho AP Approver. Dịch vụ workflow đã tạo task nhưng phản hồi bị timeout; engine gọi lại cùng command. Nếu không có idempotency, có thể xuất hiện hai task cho cùng bước và hai người cùng phê duyệt.

Kết quả đúng: lần gọi lại với cùng command ID trả về task đã tạo hoặc trạng thái đã xử lý; chỉ tồn tại một task có hiệu lực. Log lưu cả hai lần gọi, kết quả và cùng correlation ID.

### 11.3. Không sửa trực tiếp database để giải phóng task

Khi task bị kẹt, không xóa row hoặc đổi status trực tiếp trên database production để “cho chạy tiếp” nếu không có quy trình kỹ thuật được phê duyệt. Phải dùng chức năng quản trị/workflow recovery được hỗ trợ hoặc change/incident có log, backup và kiểm tra sau xử lý. Sửa DB có thể phá quan hệ task, timer, audit và chứng từ.

## 12. Ma trận tuyến ngoại lệ mẫu

| Mã | Tình huống | Người nhận đầu tiên | Hành động | Tuyến tiếp theo | Điều kiện đóng |
| --- | --- | --- | --- | --- | --- |
| EX-WF-01 | Không có approver theo role | Workflow Owner | Kiểm tra ma trận và dữ liệu định tuyến | Process Owner/Approval Matrix Owner | Có approver hợp lệ hoặc quyết định trả/hủy |
| EX-WF-02 | Không có approver đủ hạn mức | Approval Authority Owner | Kiểm tra ngưỡng và cấp thẩm quyền | Cấp cao hơn theo chính sách | Người duyệt đủ quyền được phân công |
| EX-WF-03 | Người duyệt nghỉ có delegate hợp lệ | Delegate | Xử lý task trong scope | Backup approver nếu delegate không khả dụng | Quyết định và audit được ghi |
| EX-WF-04 | Người duyệt nghỉ, không có delegate | Process Owner/Backup Coordinator | Tìm người thay thế có quyền | Exception queue/CAB theo mức rủi ro | Có reassignment hợp lệ |
| EX-WF-05 | Task quá hạn cấp 1 | Approver và quản lý trực tiếp | Reminder/escalation | Process Owner | Task được xử lý hoặc có quyết định phân công |
| EX-WF-06 | Task quá hạn đến cut-off | Process Owner và nghiệp vụ liên quan | Đánh giá ảnh hưởng, phương án liên tục | Approval Authority/Sponsor theo ngưỡng | Quyết định hợp lệ, không auto-approve |
| EX-WF-07 | Resolver lỗi kỹ thuật | Workflow Support/IT | Retry có kiểm soát, kiểm tra policy service | Incident Manager | Task được tạo đúng một lần hoặc case được xử lý |
| EX-WF-08 | Thông báo lỗi nhưng task tồn tại | Service Desk | Retry kênh thông báo | Messaging Support | Người nhận thấy task trong inbox |
| EX-WF-09 | Delegate vi phạm SoD | Workflow Owner/Security | Từ chối candidate và tìm tuyến khác | Approval Authority | Candidate hợp lệ hoặc case chờ quyết định |

Tên role và tuyến là mẫu tham khảo; doanh nghiệp phải ánh xạ vào tổ chức, thẩm quyền và công cụ thực tế.

## 13. Thiết kế SLA và KPI cho workflow

### 13.1. Chỉ số vận hành

| KPI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Pending approval age | Thời gian từ lúc giao task đến hiện tại | Nhìn thấy task đang chờ lâu |
| Overdue rate | Task quá SLA / tổng task đến hạn | Đánh giá mức tuân thủ SLA |
| No-approver rate | Instance không tìm được approver / tổng instance cần duyệt | Phát hiện lỗi ma trận hoặc dữ liệu tổ chức |
| Absence reroute rate | Task cần delegate/reassign / tổng task | Đánh giá chất lượng kế hoạch dự phòng |
| Escalation resolution time | Thời gian từ lúc chuyển cấp đến khi có xử lý hợp lệ | Đo hiệu quả tuyến ngoại lệ |
| Reassignment count | Số lần đổi người trên một bước | Phát hiện định tuyến không ổn định |
| Duplicate task/decision count | Task hoặc quyết định trùng | Đo chất lượng idempotency |
| Approval cycle time | Thời gian từ submit đến quyết định cuối | Theo dõi tốc độ quy trình |
| Exception backlog | Số case ngoại lệ đang mở theo tuổi/mức độ | Quản lý tồn đọng |

### 13.2. Phân tích theo nhóm

KPI nên được phân tích theo loại chứng từ, pháp nhân, đơn vị, mức giá trị, approver group, thời điểm và nguyên nhân. Một tỷ lệ quá hạn cao có thể do người duyệt quá tải, nhưng cũng có thể do workflow gửi task sai người hoặc chứng từ thiếu thông tin. Không quy trách nhiệm cá nhân chỉ dựa trên số giờ chờ nếu chưa phân tích nguyên nhân.

### 13.3. Ngưỡng cảnh báo

Ngưỡng cảnh báo cần gắn với:

- SLA và lịch làm việc được phê duyệt.
- Cut-off tài chính/thanh toán hoặc cam kết với khách hàng.
- Mức trọng yếu của giao dịch.
- Số lượng và tuổi của exception queue.
- Thời gian tối đa hệ thống có thể retry trước khi cần người can thiệp.

Định nghĩa rõ người nhận cảnh báo, thời gian phản hồi và điều kiện chuyển cấp; tránh dashboard đỏ nhưng không ai chịu trách nhiệm.

## 14. RACI và trách nhiệm vận hành

| Hoạt động | Người tạo chứng từ | Approver/Delegate | Process Owner | Workflow Support/IT | Security/HR |
| --- | :---: | :---: | :---: | :---: | :---: |
| Nhập đúng dữ liệu định tuyến | **R** | I | A | C | I |
| Duyệt chứng từ theo thẩm quyền | I | **A/R** | C | I | I |
| Quản lý approval matrix | C | C | **A/R** | C | C |
| Xác nhận người vắng mặt/ủy quyền | I | R | A | C | **R/C** |
| Xử lý no-approver exception | I | C | **A** | R | C |
| Khắc phục lỗi resolver/notification | I | I | C | **A/R** | C |
| Kiểm tra SoD và quyền | I | C | C | R | **A/R** |
| Theo dõi SLA và backlog | I | R | **A** | R | I |
| Xác nhận đóng exception case | I | C | **A/R** | C | C |

Mỗi đầu ra cần một người **A** duy nhất. HR có thể cung cấp trạng thái nhân sự, nhưng không tự phê duyệt quyền nghiệp vụ; IT có thể sửa lỗi kỹ thuật, nhưng không tự quyết định ai có thẩm quyền duyệt khoản chi.

## 15. Bằng chứng và audit trail

Một tuyến ngoại lệ cần để lại đủ bằng chứng để kiểm toán lại **tại sao workflow đi theo tuyến đó**.

### 15.1. Các sự kiện cần lưu

- Resolver chạy với input và policy version nào.
- Candidate nào được tìm thấy, vì sao bị loại hoặc được chọn.
- Task được tạo, giao, nhận, nhắc hoặc chuyển cấp khi nào.
- Trạng thái vắng mặt và delegation nào có hiệu lực.
- Ai yêu cầu, ai duyệt và ai thực hiện reassignment/delegation.
- SLA bắt đầu, tạm dừng, tiếp tục và kết thúc lúc nào.
- Quyết định approve/reject/return và nội dung lý do.
- Lỗi kỹ thuật, retry, correlation ID và kết quả cuối.
- Policy/role thay đổi có ảnh hưởng đến task đang mở hay không.

### 15.2. Trường dữ liệu audit gợi ý

| Trường | Mục đích |
| --- | --- |
| Workflow instance ID | Nhận diện toàn bộ luồng |
| Document ID/type/company | Liên kết chứng từ và phạm vi |
| Step/task ID | Nhận diện bước phê duyệt |
| Policy version | Chứng minh quy tắc định tuyến |
| Actor / target identity | Ai thực hiện và ai được giao |
| Action / reason code | Hành động và lý do |
| Timestamp/time zone | Thời điểm chính xác |
| SLA state | Thời gian còn lại/quá hạn/pause |
| Correlation/event ID | Truy vết thông điệp tích hợp |
| Before/after status | Trạng thái trước và sau |
| Approval/delegation reference | Căn cứ thẩm quyền |

Log cần được bảo vệ khỏi sửa/xóa trái phép, giới hạn người truy cập và tuân theo chính sách lưu trữ. Không ghi mật khẩu, token hoặc dữ liệu nhạy cảm không cần thiết vào log.

## 16. Tình huống thực hành: hóa đơn chờ duyệt khi approver vắng mặt

### 16.1. Đề bài

Một công ty có quy trình duyệt hóa đơn AP như sau (dữ kiện giả định):

- Hóa đơn INV-AP-041 của pháp nhân VN01 có giá trị **320.000.000 VND**.
- AP Accountant đã nhập và đối chiếu chứng từ; workflow cần một người duyệt theo hạn mức.
- AP Manager là approver chính, được nghỉ phép đã duyệt từ ngày 10 đến hết ngày 14.
- Delegate được khai báo là AP Clerk B, nhưng AP Clerk B chỉ có quyền nhập hóa đơn, không có quyền phê duyệt.
- Finance Controller có quyền xem báo cáo tổng hợp nhưng chưa được cấp quyền duyệt hóa đơn.
- SLA của bước phê duyệt là 8 giờ làm việc; hóa đơn cần được xử lý trước cut-off thanh toán.
- Khi resolver tìm approver, hệ thống không tìm được người có role và hạn mức phù hợp trong phạm vi VN01.

Yêu cầu:

1. Phân loại tình huống ban đầu là no-approver, absence hay overdue.
2. Giải thích vì sao không được chuyển task cho AP Clerk B hoặc Finance Controller chỉ vì hai người đang hoạt động.
3. Thiết kế tuyến ngoại lệ, người nhận case, dữ liệu cần kiểm tra và điều kiện đóng.
4. Xác định hành động nếu case chưa xử lý trước cut-off.
5. Liệt kê audit event cần lưu.
6. Đề xuất ít nhất ba test case để kiểm tra tuyến này.

### 16.2. Gợi ý tự đối chiếu

- Người duyệt chính đang vắng mặt là nguyên nhân; tuy nhiên khi delegate không đủ quyền, kết quả resolver là **không có approver hợp lệ**. Vì vậy task phải chuyển sang trạng thái Pending Route Resolution/No Approver Exception.
- AP Clerk B không có quyền duyệt; Finance Controller chỉ có quyền xem báo cáo. Chuyển cho một trong hai sẽ vượt quyền hoặc không có căn cứ thẩm quyền.
- Workflow Owner/Process Owner của AP nhận exception case, kiểm tra ma trận duyệt VN01, ngưỡng 320.000.000 VND, trạng thái vắng mặt, SoD và danh sách backup approver. Chỉ tái phân công khi người thay thế có role, scope và hạn mức hợp lệ.
- Nếu đến cut-off vẫn chưa có người duyệt hợp lệ, giữ chứng từ chờ quyết định và escalations tới Approval Authority/Sponsor theo quy chế; thông báo rủi ro chậm thanh toán và dùng phương án liên tục đã được duyệt. Không tự ghi sổ hoặc tự thanh toán.
- Audit phải lưu resolver input/policy version, approver chính và trạng thái vắng mặt, delegate bị loại cùng lý do, case owner, người quyết định tuyến mới, thời gian, SLA và kết quả.
- Test: delegate thiếu quyền bị từ chối; backup approver đủ quyền được nhận task; không tìm được backup thì tạo exception case; quá SLA chuyển cấp; hết hạn ủy quyền thì task được revalidate.

## 17. Bộ kịch bản SIT/UAT

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| WF-T01 | Không có mapping approver cho cost center | Tạo No Approver Exception, giữ chứng từ và báo đúng owner |
| WF-T02 | Không có cấp duyệt đủ hạn mức | Không hạ ngưỡng; chuyển tuyến có thẩm quyền hoặc giữ chờ |
| WF-T03 | Approver chính nghỉ và có delegate hợp lệ | Giao task cho delegate trong scope/thời hạn |
| WF-T04 | Delegate không đủ role hoặc hạn mức | Candidate bị loại, có reason code và tìm tuyến khác |
| WF-T05 | Delegate vi phạm SoD | Không giao task; exception case được mở |
| WF-T06 | Approver không hành động đến SLA | Reminder và escalation đúng lịch làm việc |
| WF-T07 | Task quá hạn qua nhiều cấp | Không tạo vòng lặp; có owner và điểm kết thúc |
| WF-T08 | Notification service timeout | Task vẫn tồn tại; retry thông báo không tạo task mới |
| WF-T09 | Workflow resolver timeout sau khi tạo task | Retry không tạo task/approval trùng |
| WF-T10 | Người duyệt nghỉ việc khi task đang chờ | Thu hồi quyền, revalidate và tái phân công hợp lệ |
| WF-T11 | Delegation hết hạn giữa lúc task đang chờ | Kiểm tra lại quyền trước hành động, chuyển tuyến nếu cần |
| WF-T12 | Người duyệt trở lại sau khi delegate đã duyệt | Không tạo task thứ hai; lịch sử giữ actor/delegate |
| WF-T13 | Người tạo chứng từ cũng nằm trong backup approver | Bị loại do SoD |
| WF-T14 | Chứng từ bị hủy trong khi timer đang chạy | Timer/task bị vô hiệu hóa, không escalations sau hủy |
| WF-T15 | SLA pause khi chờ bổ sung | Ghi lý do và thời điểm; không mất lịch sử thời gian |
| WF-T16 | Policy thay đổi khi task đang chờ | Áp dụng quy tắc version đã định nghĩa; không đổi quyền âm thầm |

### 17.1. Điều kiện kiểm thử

Mỗi ca cần có:

- Workflow instance ID, loại chứng từ và pháp nhân.
- Policy version, role, scope, hạn mức và dữ liệu nhân sự liên quan.
- Lịch làm việc, ngày nghỉ và mốc SLA.
- Trạng thái ban đầu và sự kiện kích hoạt.
- Expected result cho task, người nhận, trạng thái, thông báo và audit.
- Bằng chứng log, event/correlation ID, thời điểm và người xác nhận.

Không chỉ kiểm tra email đã gửi; cần xác nhận task trong inbox, quyền thao tác, trạng thái chứng từ và audit trail.

## 18. Kế hoạch triển khai và chuyển đổi workflow

### 18.1. Trước khi cấu hình

- Chuẩn hóa ma trận phê duyệt theo loại chứng từ, pháp nhân, đơn vị, ngưỡng và tiền tệ.
- Xác định owner của từng approval group và người dự phòng.
- Làm sạch dữ liệu tổ chức, quản lý, cost center, role và trạng thái nhân sự.
- Chốt nguồn dữ liệu vắng mặt, lịch làm việc và quy tắc delegation.
- Xác định SLA, lịch pause, reminder, escalation và cut-off.
- Chốt SoD, quyền admin và cơ chế hỗ trợ khi không có approver.

### 18.2. Khi cấu hình và kiểm thử

- Tạo policy version và mapping rõ ràng.
- Test resolver với đủ tổ hợp dữ liệu và ngưỡng.
- Test delegate/backup với tài khoản đúng vai trò.
- Test timer theo lịch làm việc và múi giờ của pháp nhân.
- Test lỗi thông báo, resolver, queue và retry.
- Kiểm tra audit, dashboard và exception queue.
- UAT với chủ quy trình, kế toán, HR, IT và kiểm soát nội bộ.

### 18.3. Khi cutover

Task đang mở trong hệ thống cũ cần được phân loại:

- Chuyển nguyên trạng nếu workflow mới có thể tiếp nhận đúng owner, policy và thời gian SLA.
- Tái phân giải tuyến nếu ma trận mới khác; phải giữ lịch sử và phê duyệt chuyển đổi.
- Giữ lại ở hệ thống cũ nếu chưa thể chuyển an toàn và có phương án vận hành được duyệt.
- Không tạo task trùng khi import danh sách chờ; cần mapping instance ID và trạng thái.

Sau cutover, đối soát số lượng task đang chờ, người nhận, trạng thái, SLA và các exception case. Không coi số task import thành công là bằng chứng mọi task đã có người xử lý.

## 19. Runbook hỗ trợ vận hành

Khi người dùng báo “chứng từ không chạy”, service desk cần xác định:

1. Chứng từ đã submit chưa, workflow instance ID là gì?
2. Đang ở trạng thái Resolving, Pending Approval, Pending Route Resolution, Overdue hay Error?
3. Resolver có tìm được candidate không? Reason code là gì?
4. Người duyệt có active, đúng role, scope và hạn mức không?
5. Có absence/delegation đang hiệu lực không?
6. Timer có tính theo lịch và múi giờ đúng không?
7. Task đã tạo nhưng thông báo thất bại, hay chưa tạo task?
8. Có message đang retry/dead-letter hoặc incident kỹ thuật không?
9. Có hành động quản trị nào được phép để phục hồi? Ai phê duyệt và bằng chứng nào cần lưu?

Runbook cần phân định lỗi dữ liệu, lỗi ma trận, lỗi danh tính, lỗi quyền, lỗi timer, lỗi notification và lỗi workflow engine. Không dùng một cách xử lý “assign lại cho admin” cho mọi loại lỗi.

## 20. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Tự động approve khi hết SLA | Vượt thẩm quyền, giao dịch sai có thể được ghi | Dùng reminder/escalation, chỉ auto-approve khi policy nghiệp vụ riêng được duyệt |
| Chuyển cho quản lý cao nhất theo sơ đồ tổ chức | Có thể không có role, scope hoặc hạn mức | Kiểm tra approval matrix và SoD |
| Ủy quyền không thời hạn | Quyền tồn tại sau khi người chính trở lại | Có start/end, scope và tự thu hồi |
| Dùng tài khoản của người vắng mặt | Mất truy vết actor và vi phạm bảo mật | Delegate đăng nhập bằng identity riêng |
| Chỉ gửi email nhắc việc | Task vẫn có thể không ai sở hữu | Quản lý task inbox và exception queue |
| Gộp no-approver với overdue | Không phân biệt lỗi cấu hình với chậm xử lý | Reason code và trạng thái riêng |
| SLA tính theo 24/7 dù tổ chức làm giờ hành chính | Escalation sai thời điểm | Business calendar và time zone |
| Retry tạo task mới | Hai người có thể cùng phê duyệt | Idempotency theo instance/step/command |
| Sửa trực tiếp trạng thái database | Mất audit và quan hệ workflow | Recovery qua chức năng được hỗ trợ, có change/incident |
| Không xử lý task khi nhân viên nghỉ việc | Task treo và quyền cũ còn tồn tại | Leaver event, revalidation và reassignment |
| Đóng case khi đã gửi thông báo | Chưa chắc task được xử lý | Chỉ đóng khi có trạng thái và bằng chứng hợp lệ |

## 21. Checklist nghiệm thu tuyến ngoại lệ

- [ ] Có phân biệt no-approver, approver unavailable và overdue.
- [ ] Resolver dùng đúng dữ liệu pháp nhân, đơn vị, giá trị, tiền tệ và policy version.
- [ ] Mỗi bước chờ có owner, SLA, reason code và đường escalations.
- [ ] Delegate/backup được kiểm tra role, scope, hạn mức, thời hạn và SoD.
- [ ] Không có auto-approve ngầm khi quá hạn.
- [ ] Reminder, escalation và reassignment là các hành động riêng, có audit.
- [ ] SLA dùng lịch làm việc, ngày nghỉ, múi giờ và quy tắc pause rõ ràng.
- [ ] Có xử lý task đang chờ khi approver đổi vị trí, nghỉ việc hoặc hết ủy quyền.
- [ ] Retry notification/resolver không tạo task hoặc quyết định trùng.
- [ ] Exception queue có dashboard, owner, tuổi tồn và quy trình xử lý.
- [ ] Log ghi policy version, actor, target, reason, trạng thái và thời gian.
- [ ] SIT/UAT bao gồm cả hành động được phép và bị từ chối.
- [ ] Task tồn đọng khi cutover được đối soát và chuyển giao có kiểm soát.
- [ ] Runbook phân biệt lỗi dữ liệu, quyền, danh tính, timer, notification và engine.
- [ ] Process Owner, HR, IT, Security và người dùng nghiệp vụ xác nhận phần trách nhiệm.

**Nguyên tắc cần nhớ:** tuyến ngoại lệ giúp workflow ERP tiếp tục được quản lý khi không có người duyệt, người duyệt vắng mặt hoặc chứng từ quá hạn. Tuyến đó chỉ hợp lệ khi **người nhận có thẩm quyền, phạm vi và quyền phù hợp; SLA và escalation minh bạch; SoD không bị phá vỡ; trạng thái và lịch sử được bảo toàn**. Nếu không tìm được người đủ điều kiện, chứng từ phải được giữ an toàn và chuyển tới owner có trách nhiệm quyết định, thay vì tự phê duyệt hoặc bỏ qua bước kiểm soát.
