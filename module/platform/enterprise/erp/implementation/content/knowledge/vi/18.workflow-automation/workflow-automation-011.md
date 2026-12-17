# Thử một người vừa đề nghị vừa được ủy quyền duyệt và kiểm tra tuyến xử lý thay thế

## 1. Mục tiêu và tình huống cần kiểm thử

Trong **ERP_IMPLEMENTATION**, workflow phê duyệt phải bảo đảm giao dịch được quyết định bởi người có thẩm quyền và không vi phạm phân tách nhiệm vụ (*Segregation of Duties – SoD*). Một tình huống dễ bị bỏ sót xuất hiện khi người tạo hoặc người đề nghị giao dịch đồng thời được một người có thẩm quyền ủy quyền duyệt thay trong thời gian vắng mặt.

Ví dụ: nhân viên **An** tạo đề nghị mua **PR-041** cho bộ phận mình. Theo ma trận, đề nghị phải được **Trưởng bộ phận Bình** duyệt. Bình đã đăng ký ủy quyền cho An xử lý công việc phê duyệt trong thời gian nghỉ phép. Khi workflow tìm người duyệt, hệ thống thấy An là delegate hợp lệ của Bình và có thể tự động giao PR-041 cho An. Nếu An bấm duyệt, người đề nghị đã tự phê duyệt giao dịch của mình thông qua quyền ủy quyền.

Đây là xung đột SoD dù An không phải người giữ chức vụ Trưởng bộ phận. **Ủy quyền chuyển giao quyền thực hiện trong một phạm vi và thời hạn; nó không xóa điều kiện độc lập giữa người đề nghị và người phê duyệt.** Workflow cần phát hiện xung đột trước khi giao task và kiểm tra lại khi người dùng thực hiện quyết định. Nếu người được ủy quyền cũng là người đề nghị, hệ thống phải tìm tuyến thay thế đã được chính sách phê duyệt. Nếu không có người thay thế hợp lệ, giao dịch phải được giữ chờ và chuyển cấp xử lý; không được tự bỏ cấp duyệt.

Sau bài học, người học có thể:

- Phân biệt người tạo, người đề nghị, người thụ hưởng, approver gốc, delegate và người thực tế ra quyết định.
- Xác định xung đột tự phê duyệt khi quyền duyệt được cấp qua ủy quyền, nhóm vai trò hoặc tuyến thay thế.
- Kiểm tra hiệu lực, phạm vi, hạn mức và tính hợp lệ của một delegation.
- Thiết kế tuyến thay thế mà không bỏ qua cấp kiểm soát bắt buộc.
- Xử lý trường hợp không có người thay thế, ủy quyền hết hạn, ủy quyền sai phạm vi hoặc cấu hình vòng lặp.
- Viết kịch bản SIT/UAT và bằng chứng chứng minh hệ thống đã chặn đúng xung đột.
- Lưu dấu vết của approver gốc, delegate, người ra quyết định thực tế và lý do chọn tuyến.

Bài dùng quy trình đề nghị mua/đơn mua để minh họa. Quy tắc cuối cùng phải theo chính sách phân quyền và SoD được doanh nghiệp phê duyệt; không giả định mọi loại giao dịch đều dùng cùng một quy tắc thay thế.

## 2. Phân biệt các vai trò trong một yêu cầu phê duyệt

Một lỗi thiết kế thường gặp là chỉ so sánh trường `created_by` với trường `approver`. Trong thực tế, nhiều vai trò khác nhau có thể tạo ra xung đột.

| Vai trò | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Requester** | Người chịu trách nhiệm đề nghị nhu cầu nghiệp vụ | An yêu cầu mua vật tư |
| **Creator/Submitter** | Người nhập hoặc gửi chứng từ vào workflow | An tự nhập PR; hoặc trợ lý nhập thay An |
| **Beneficiary/Owner** | Người hoặc đơn vị hưởng lợi từ giao dịch | Bộ phận của An là đơn vị sử dụng hàng |
| **Original approver / Principal** | Người có thẩm quyền theo ma trận trước khi ủy quyền | Bình, Trưởng bộ phận |
| **Delegate** | Người được principal ủy quyền thực hiện một phần quyền duyệt | An được Bình ủy quyền |
| **Actual decision maker / Acting approver** | Tài khoản thực tế bấm duyệt/từ chối | An hoặc người thay thế hợp lệ |
| **Alternate approver** | Người thay thế được policy hoặc cơ chế ủy quyền cho phép | Phó trưởng bộ phận Chi |
| **Process owner** | Chủ quy trình chịu trách nhiệm chính sách nghiệp vụ | Giám đốc chức năng |

**Requester, creator và beneficiary có thể là ba người khác nhau.** Ví dụ trợ lý nhập PR theo yêu cầu của trưởng nhóm; trưởng nhóm là requester/owner còn trợ lý là creator. Chính sách phải nói rõ đối tượng nào bị cấm phê duyệt giao dịch. Với kiểm soát mua hàng, có thể cấm requester và creator cùng duyệt; với quy trình khác, có thể kiểm soát thêm beneficiary hoặc người chọn nhà cung cấp.

Không được suy ra chính sách chỉ từ tên trường kỹ thuật. Hãy lập định nghĩa nghiệp vụ cho từng vai trò và ghi vào thiết kế workflow.

### 2.1. Hai danh tính phải được lưu riêng

Khi một delegate hợp lệ thay mặt principal, lịch sử phải giữ:

- **Principal:** người vốn được giao trách nhiệm duyệt theo ma trận.
- **Acting approver:** người thực tế thực hiện quyết định.
- **Delegation ID:** bản ghi ủy quyền đã cấp quyền.
- **Reason/route:** lý do task được giao cho delegate.
- **Decision:** duyệt, từ chối hoặc trả lại.
- **Timestamp:** thời điểm và múi giờ quyết định.

Không ghi tên principal như thể chính principal đã bấm duyệt nếu delegate là người thao tác. Cần thể hiện rõ “An duyệt thay Bình theo ủy quyền DG-017” để kiểm toán có thể xác định người thực hiện thật.

## 3. Nguyên tắc SoD khi có ủy quyền

### 3.1. Ủy quyền không làm mất xung đột

Nếu người đề nghị A được người duyệt B ủy quyền, A vẫn là người đề nghị. Việc workflow gán task theo vai trò của B không làm A trở thành người độc lập với giao dịch do chính mình khởi tạo.

Ví dụ:

- Requester: An.
- Principal: Bình.
- Delegate: An.
- Giao dịch: PR-041.
- Hành động: An được hệ thống mời duyệt PR-041 thay Bình.

Kết quả đúng là **chặn An khỏi task này** và tìm người thay thế được phép. Kết quả sai là coi An có thể duyệt vì delegation đang hiệu lực.

### 3.2. SoD cần kiểm tra ở cả lúc định tuyến và lúc quyết định

Chỉ kiểm tra một lần khi tạo task chưa đủ. Người được giao ban đầu có thể bị chuyển đơn vị, trở thành requester do chứng từ được sửa, mất quyền, hoặc delegation bị thu hồi trong lúc task đang chờ.

Cần kiểm tra ít nhất tại hai thời điểm:

1. **Route-time validation:** trước khi tạo/giao task.
2. **Decision-time validation:** ngay trước khi chấp nhận hành động duyệt/từ chối/trả lại.

Với giao dịch nhạy cảm, nên kiểm tra lại khi dữ liệu ảnh hưởng SoD thay đổi và trước khi ghi nhận kết quả cuối cùng.

### 3.3. Không chỉ kiểm tra trùng user ID

Một người có thể có nhiều tài khoản hoặc danh tính được liên kết. Cần dùng định danh nhân sự/identity đã được quản trị, không chỉ so chuỗi tên đăng nhập. Đồng thời phải xem các trường hợp:

- Người tạo và requester là cùng một người nhưng dùng tài khoản khác.
- Người duyệt là delegate của requester.
- Người duyệt nằm trong nhóm phê duyệt mà requester cũng là thành viên.
- Người duyệt được ủy quyền qua nhiều lớp.
- Tài khoản dịch vụ tạo task hoặc thực hiện hành động tự động thay người.
- Người thụ hưởng hoặc người có lợi ích trực tiếp thuộc diện bị hạn chế theo policy.

Quy tắc SoD phải dựa trên quan hệ danh tính và chính sách, không dựa vào tên hiển thị.

## 4. Tình huống mẫu: requester đồng thời là delegate của approver gốc

Giả định ma trận phê duyệt của doanh nghiệp quy định:

- PR/PO dưới 50 triệu VND: Trưởng bộ phận duyệt.
- Từ 50 triệu đến dưới 200 triệu VND: Trưởng bộ phận, sau đó Giám đốc chức năng.
- Từ 200 triệu VND trở lên: Trưởng bộ phận, Giám đốc chức năng, sau đó CFO.
- Người đề nghị không được tự duyệt giao dịch của mình.
- Delegate chỉ được thực hiện quyền trong phạm vi, loại giao dịch, pháp nhân, hạn mức và thời gian được ủy quyền.
- Nếu delegate xung đột SoD, workflow tìm người thay thế cùng cấp đã được phê duyệt. Nếu không có, giao dịch được giữ chờ và chuyển tới Process Owner/đầu mối quản trị phê duyệt để xử lý theo chính sách; không tự bỏ cấp.

Các hạn mức là **dữ liệu giả định dùng cho bài tập**, không phải hạn mức đề xuất cho doanh nghiệp.

### 4.1. Dữ liệu nhân sự và ủy quyền

| Thuộc tính | Giá trị giả định |
| --- | --- |
| Requester / Creator | An – EMP-101 |
| Principal approver | Bình – EMP-201, Trưởng bộ phận |
| Delegate | An – EMP-101 |
| Delegation ID | DG-017 |
| Hiệu lực ủy quyền | 10/06/2026 đến hết 20/06/2026 |
| Phạm vi | PR/PO thường, pháp nhân TM01, cost center CC-110 |
| Hạn mức ủy quyền | Tối đa 100.000.000 VND |
| Alternate approver cùng cấp | Chi – EMP-202, Phó trưởng bộ phận được phê duyệt |
| Giám đốc chức năng | Dũng – EMP-301 |

An đáp ứng điều kiện thời gian và phạm vi của DG-017, nhưng An cũng là requester của PR-041. Vì vậy, delegation hợp lệ về mặt thời gian/phạm vi vẫn **không hợp lệ để An duyệt chính PR-041**.

### 4.2. Hai chứng từ để so sánh

| Chứng từ | Người đề nghị | Giá trị | Tuyến gốc |
| --- | --- | ---: | --- |
| PR-041 | An – EMP-101 | 35.000.000 VND | Trưởng bộ phận |
| PR-042 | Hòa – EMP-102 | 35.000.000 VND | Trưởng bộ phận |

Với PR-041, An là delegate nhưng là requester nên bị loại khỏi task. Chi là alternate approver được phê duyệt và không có xung đột; task có thể chuyển cho Chi ở cùng cấp.

Với PR-042, An có thể thực hiện thay Bình nếu delegation DG-017 còn hiệu lực, đúng phạm vi và không có xung đột khác. Việc cùng là delegate không khiến An bị cấm duyệt mọi giao dịch; kiểm soát được đánh giá theo **từng chứng từ và quan hệ của người thao tác với chứng từ đó**.

## 5. Phân biệt ủy quyền hợp lệ và người thay thế hợp lệ

Một bản ghi delegation chỉ chứng minh người nhận được giao một phạm vi quyền trong một thời gian. Nó không tự chứng minh người đó đủ điều kiện duyệt mọi chứng từ.

### 5.1. Thuộc tính cần kiểm tra của delegation

| Thuộc tính | Câu hỏi kiểm tra |
| --- | --- |
| Principal | Ai là người vốn sở hữu task? |
| Delegate | Ai được ủy quyền? Định danh có hợp lệ? |
| Effective from/to | Thời gian có hiệu lực tại thời điểm hành động? |
| Legal entity | Có đúng pháp nhân không? |
| Organizational scope | Có đúng phòng ban/cost center/đơn vị không? |
| Transaction type | Có bao gồm PR, PO, CAPEX, invoice hay chỉ một số loại? |
| Value limit | Giá trị đã chuẩn hóa có nằm trong hạn mức ủy quyền? |
| Action scope | Có quyền duyệt, từ chối, trả lại hay chỉ xem/xử lý? |
| Delegation status | Đang hoạt động, bị thu hồi hay hết hiệu lực? |
| Further delegation | Có cho phép ủy quyền tiếp không? Ai có thẩm quyền? |
| Conflict check | Delegate có phải requester/creator/beneficiary hoặc người bị hạn chế? |

### 5.2. Các tình trạng cần phân biệt

- **Delegation active and in scope:** có hiệu lực, đúng phạm vi; vẫn phải qua kiểm tra SoD.
- **Expired/not yet effective:** không được sử dụng.
- **Revoked:** không còn quyền kể cả task đã được giao trước đó, trừ khi chính sách có quy tắc chuyển tiếp rõ.
- **Out of scope:** sai pháp nhân, loại chứng từ hoặc hạn mức; không dùng quyền ủy quyền.
- **Conflict:** delegate thuộc diện bị cấm cho chứng từ cụ thể; loại khỏi task và tìm tuyến thay thế.
- **Invalid/cyclic:** cấu hình không hợp lệ hoặc tạo vòng lặp; giữ chờ và báo quản trị.

### 5.3. Không suy rộng quyền từ chức danh hoặc nhóm

Nếu An là Phó phòng hoặc thành viên nhóm approver, điều đó không tự động cho phép An duyệt thay Bình. Cần có một trong các căn cứ được policy chấp nhận: role được gán, alternate approver được phê duyệt hoặc delegation có hiệu lực. Quyền phải được kiểm tra ở cấp giao dịch, pháp nhân và giá trị.

## 6. Thiết kế tuyến thay thế mà không bỏ cấp kiểm soát

Khi delegate bị xung đột SoD, workflow cần giải quyết **đúng approval node** đang chờ. Mục tiêu là thay người thực hiện tại node đó bằng một người đủ thẩm quyền và độc lập.

### 6.1. Thứ tự tìm tuyến thay thế

Một thứ tự tham chiếu có thể là:

1. **Alternate approver đã được policy chỉ định** cho cùng approval node, cùng pháp nhân/phạm vi và còn hiệu lực.
2. **Delegate khác của principal** nếu delegation hợp lệ, không xung đột và được phép sử dụng cho loại chứng từ này.
3. **Người thay thế cùng cấp** theo cơ cấu phê duyệt đã được phê duyệt (ví dụ Phó trưởng bộ phận được chỉ định).
4. **Escalation role** được quy định rõ, có thẩm quyền tương đương hoặc cao hơn và không làm mất yêu cầu kiểm soát.
5. **Exception queue / Process Owner** để xem xét chỉ định người xử lý hợp lệ hoặc yêu cầu cập nhật ma trận.

Thứ tự này chỉ được dùng nếu đã được policy xác nhận. Không tự động chuyển thẳng lên CFO, bỏ qua cấp Trưởng bộ phận, hoặc cho người quản trị hệ thống duyệt thay chỉ vì họ có quyền kỹ thuật.

### 6.2. Thay người trong node khác với bỏ node

Nếu quy trình bắt buộc Trưởng bộ phận duyệt, việc delegate xung đột không có nghĩa bỏ luôn bước Trưởng bộ phận. Workflow phải tìm người thay thế thực hiện **chính node đó**. Sau khi node được hoàn tất, các node tiếp theo vẫn chạy theo thứ tự đã định.

Nếu không tìm được người thay thế hợp lệ, task ở trạng thái chờ xử lý. Process Owner có thể đề nghị người có thẩm quyền chỉ định alternate theo cơ chế được duyệt; hệ thống phải lưu quyết định và căn cứ. Việc thay đổi ma trận hoặc cấp quyền ngoại lệ cần phê duyệt riêng, không biến thành một hành động kỹ thuật âm thầm.

### 6.3. Ví dụ tuyến PR-041

```mermaid
flowchart TD
    A["PR-041 do An tạo/gửi"] --> B["Ma trận: Trưởng bộ phận duyệt"]
    B --> C["Principal Bình vắng mặt"]
    C --> D["Resolve delegation DG-017: Bình → An"]
    D --> E{"An có xung đột với PR-041?"}
    E -->|Có: An là requester| F["Không giao task cho An"]
    F --> G{"Có alternate hợp lệ cùng cấp?"}
    G -->|Có: Chi được chỉ định| H["Giao task cho Chi"]
    H --> I["Chi duyệt/từ chối theo thẩm quyền"]
    G -->|Không| J["Giữ chờ và chuyển exception queue"]
    J --> K["Process Owner xử lý theo policy"]
    E -->|Không| L["Kiểm tra delegation và phạm vi"]
    L --> M["An có thể duyệt thay Bình nếu hợp lệ"]
```

PR-041 không được chuyển trực tiếp sang Dũng nếu điều đó bỏ node Trưởng bộ phận. Dũng chỉ có thể tham gia theo tuyến escalation hoặc thay thế nếu ma trận đã quy định rõ thẩm quyền đó.

## 7. Bảng quyết định cho trường hợp delegate bị xung đột

Một decision table giúp nhóm triển khai và QA kiểm tra tất cả tổ hợp quan trọng.

| Rule | Delegation hợp lệ? | Delegate trùng requester/creator bị cấm? | Có alternate hợp lệ cùng node? | Hành động |
| --- | --- | --- | --- | --- |
| DG-01 | Có | Không | Không cần | Giao task cho delegate |
| DG-02 | Có | Có | Có | Loại delegate, giao alternate |
| DG-03 | Có | Có | Không | Giữ chờ, đưa vào exception queue |
| DG-04 | Không | Bất kỳ | Principal còn đủ điều kiện | Giao principal nếu còn hiệu lực và không xung đột |
| DG-05 | Không | Bất kỳ | Có alternate được chỉ định | Giao alternate theo policy |
| DG-06 | Không | Bất kỳ | Không | Giữ chờ/escalate; không tự bỏ cấp |
| DG-07 | Có nhưng sai phạm vi/hạn mức | Bất kỳ | Có alternate hợp lệ | Không dùng delegate; chọn tuyến hợp lệ khác |
| DG-08 | Có nhưng bị thu hồi trước khi quyết định | Bất kỳ | Có alternate hợp lệ | Thu hồi task delegate, giao alternate |
| DG-09 | Có nhiều delegate nhưng tất cả đều xung đột | Có | Không | Giữ chờ và báo Process Owner |
| DG-10 | Delegation tạo vòng lặp hoặc chuỗi không được phép | Bất kỳ | Bất kỳ | Chặn cấu hình, giữ task và báo quản trị |

**Điều kiện “delegate không trùng requester/creator bị cấm”** phải dựa trên đúng chính sách SoD. Nếu policy chỉ cấm requester, không tự mở rộng sang mọi người có liên quan; nếu policy cấm cả creator và beneficiary, phải kiểm tra đủ các vai trò đó.

### 7.1. Bảng quyết định phải có kết quả duy nhất

Đảm bảo:

- Mỗi tổ hợp đầu vào hợp lệ cho ra một hành động rõ ràng.
- Các rule không chồng lấn hoặc có thứ tự ưu tiên minh bạch.
- Trường dữ liệu thiếu không tự rơi vào rule dễ dãi.
- Không có alternate thì có trạng thái chờ và owner.
- Không có đường đi nào cho phép delegate xung đột bấm duyệt qua giao diện khác hoặc API.

## 8. Kiểm tra người thay thế có thực sự đủ thẩm quyền

Không phải người nào khác requester cũng là alternate hợp lệ. Trước khi giao task, cần kiểm tra độc lập các điều kiện:

1. Có role/ủy quyền đúng cấp và đúng loại giao dịch.
2. Đang hoạt động và có quan hệ tổ chức phù hợp.
3. Được phép duyệt cho pháp nhân, cost center và đơn vị liên quan.
4. Hạn mức phê duyệt đủ cho giá trị đã chuẩn hóa.
5. Không có xung đột với requester, creator, beneficiary hoặc người có lợi ích theo policy.
6. Không phải người đã bị khóa quyền hoặc đang bị hạn chế.
7. Không tạo vòng lặp với principal/delegate khác.
8. Có thể thực hiện quyết định trong thời gian và kênh được phép.

### 8.1. Kiểm tra thẩm quyền theo giá trị

Ví dụ Chi được chỉ định là alternate của Bình nhưng hạn mức duyệt của Chi chỉ tới 50 triệu VND. PR-041 trị giá 35 triệu có thể nằm trong phạm vi; một PR khác trị giá 80 triệu không thể được giao cho Chi nếu không có thẩm quyền đủ cao. Workflow cần đánh giá **giá trị giao dịch sau quy đổi** và phạm vi delegation/role.

### 8.2. Kiểm tra xung đột của alternate

Nếu Chi là alternate nhưng cũng là người thụ hưởng hoặc người tạo chứng từ, Chi phải bị loại nếu chính sách cấm. Không dừng kiểm tra sau khi tìm thấy người đầu tiên trong danh sách alternate; phải tìm người đầu tiên **thực sự đủ điều kiện** theo toàn bộ rule.

### 8.3. Nhiều alternate cùng cấp

Nếu có nhiều alternate, policy cần quy định cách chọn:

- Theo thứ tự ưu tiên đã phê duyệt.
- Theo phạm vi chuyên môn/đơn vị.
- Theo tải công việc, nếu được phép và có kiểm soát.
- Chuyển vào nhóm phê duyệt để một thành viên đủ điều kiện nhận task, nếu policy cho phép.

Không nên chọn ngẫu nhiên hoặc theo thứ tự bản ghi cơ sở dữ liệu. Cần lưu lý do tại sao người cụ thể được chọn.

## 9. Luồng xử lý workflow và các checkpoint

### 9.1. Trình tự kiểm tra đề xuất

1. Đọc trạng thái chứng từ và snapshot người requester/creator/beneficiary.
2. Tìm approval node theo phiên bản ma trận có hiệu lực.
3. Xác định principal approver từ tổ chức, role và phạm vi.
4. Tìm delegation có hiệu lực tại thời điểm định tuyến.
5. Kiểm tra delegation về principal, delegate, thời hạn, loại chứng từ, pháp nhân, giá trị và hành động.
6. Xác định danh tính người thực hiện dự kiến.
7. Kiểm tra SoD với requester, creator, beneficiary và các quan hệ bị cấm.
8. Nếu xung đột, loại người đó khỏi node và tìm alternate theo policy.
9. Kiểm tra thẩm quyền, phạm vi và SoD của alternate.
10. Nếu tìm thấy, giao task; nếu không, giữ chờ và tạo exception case.
11. Lưu route decision, policy version, delegation ID, người bị loại và lý do.
12. Khi người dùng quyết định, kiểm tra lại trạng thái quyền, delegation, SoD và trạng thái chứng từ.
13. Chỉ ghi nhận kết quả nếu mọi điều kiện vẫn hợp lệ.

### 9.2. Pseudocode minh họa

```text
function assignApprovalTask(document, approvalNode):
    requester = resolveIdentity(document.requesterId)
    creator = resolveIdentity(document.createdBy)
    principal = resolvePrincipal(approvalNode, document.scope)

    candidates = resolveDelegates(principal, document, currentTime)
    candidates += resolveApprovedAlternates(approvalNode, document.scope)

    for candidate in candidates.inPolicyPriorityOrder():
        if not candidate.isActive:
            continue
        if not hasAuthority(candidate, approvalNode, document):
            continue
        if not delegationOrAlternateIsValid(candidate, principal, document):
            continue
        if violatesSoD(candidate.identity, requester, creator, document):
            recordExcludedCandidate(candidate, "SOD_CONFLICT")
            continue

        createTask(
            approvalNode = approvalNode,
            principal = principal,
            actingApprover = candidate,
            routeReason = candidate.routeReason
        )
        return "ASSIGNED"

    createExceptionCase(
        document = document,
        approvalNode = approvalNode,
        reason = "NO_ELIGIBLE_APPROVER"
    )
    return "ON_HOLD"
```

Đây là pseudocode giải thích nguyên tắc, không phải API hoặc cú pháp bắt buộc của một sản phẩm ERP. Cần tránh thêm candidate trùng lặp và bảo đảm danh sách được duyệt theo thứ tự policy.

### 9.3. Kiểm tra ngay trước khi ghi nhận quyết định

```text
function approve(task, actor):
    assert task.status == "PENDING"
    assert actor.identity == task.assignedActor
    assert actor.isActive
    assert authorityIsStillValid(actor, task)
    assert delegationIsStillValid(actor, task)
    assert not violatesSoD(actor, task.document)
    assert documentVersionIsUnchanged(task.documentSnapshot)

    recordDecision(
        principal = task.principal,
        actingApprover = actor,
        delegationId = task.delegationId,
        policyVersion = task.policyVersion,
        decision = "APPROVED"
    )
```

Nếu chứng từ thay đổi sau khi task được giao, cần kiểm tra version/snapshot và tính lại tuyến khi thay đổi ảnh hưởng SoD hoặc thẩm quyền. Không để task cũ được sử dụng cho chứng từ đã thay đổi người requester, giá trị hoặc phạm vi.

## 10. Xử lý khi không có tuyến thay thế hợp lệ

Không tìm thấy người thay thế không phải lý do để workflow tự bỏ qua bước. Cần một trạng thái rõ ràng để tránh giao dịch nằm im mà không ai chịu trách nhiệm.

### 10.1. Trạng thái và thông tin exception

Một exception case nên có:

- Mã chứng từ và approval node đang chờ.
- Principal và delegation được xem xét.
- Danh sách candidate đã bị loại cùng lý do.
- Loại xung đột (self-approval, hết hạn, sai phạm vi, thiếu hạn mức, không còn hoạt động).
- Ngày/giờ phát hiện và thời hạn xử lý.
- Process Owner/approver governance chịu trách nhiệm.
- Hành động cần thực hiện: chỉ định alternate, khôi phục principal, cập nhật delegation hoặc từ chối/hủy yêu cầu.

### 10.2. Ai được xử lý exception?

Tùy quy chế, có thể là:

- Process Owner hoặc người quản lý cấp trên.
- Bộ phận quản trị phân quyền/ủy quyền.
- Finance/Procurement Governance.
- Ban phê duyệt có thẩm quyền.

System Administrator chỉ hỗ trợ kỹ thuật; không mặc nhiên có quyền ra quyết định nghiệp vụ. Người xử lý exception không được cấp quyền tạm để tự duyệt nếu không có phê duyệt theo quy chế.

### 10.3. Thời hạn và escalation

Cần định nghĩa SLA xử lý exception, cảnh báo khi gần quá hạn và cấp escalation nếu không có phản hồi. Khi quá hạn, hệ thống có thể nhắc hoặc chuyển cấp theo policy; không tự chuyển sang trạng thái APPROVED. Nếu giao dịch không thể tiếp tục, người có thẩm quyền có thể yêu cầu trả lại, hủy hoặc tạo yêu cầu mới.

## 11. Ủy quyền có hiệu lực theo thời gian và sự kiện thay đổi

### 11.1. Hiệu lực thời gian

Cần thống nhất:

- Thời điểm bắt đầu và kết thúc, bao gồm hay không bao gồm ngày kết thúc.
- Múi giờ áp dụng và cách xử lý thời điểm biên.
- Ngày nghỉ, ngày làm việc và trường hợp thay đổi lịch.
- Thời điểm hệ thống kiểm tra hiệu lực: lúc giao task hay lúc bấm duyệt.
- Delegation được thu hồi trước hạn có hiệu lực ngay hay từ thời điểm khác.

Ví dụ DG-017 hết hiệu lực hết ngày 20/06. Một task được tạo ngày 19/06 nhưng An bấm duyệt ngày 21/06 cần xử lý theo policy. Một cách kiểm soát an toàn là kiểm tra delegation tại thời điểm ra quyết định; nếu hết hiệu lực thì không chấp nhận quyết định của An, thu hồi task và tìm tuyến hợp lệ khác.

### 11.2. Thay đổi phạm vi trong lúc task đang chờ

Nếu An được ủy quyền cho TM01/CC-110 nhưng sau đó chuyển sang CC-220, delegation có thể không còn phù hợp. Tương tự, nếu giá trị PO tăng vượt hạn mức delegation, người được ủy quyền không còn đủ thẩm quyền.

Cần tái kiểm tra khi:

- Delegation bị thu hồi hoặc thay đổi.
- Người duyệt/delegate nghỉ việc, khóa tài khoản hoặc chuyển đơn vị.
- Pháp nhân, cost center, loại giao dịch hoặc giá trị thay đổi.
- Người requester/creator thay đổi do chứng từ được chuyển giao.
- Approval matrix hoặc SoD policy đổi version.

### 11.3. Không cho ủy quyền vòng lặp ngoài chính sách

Ví dụ Bình ủy quyền cho An, An lại ủy quyền cho Chi, Chi lại ủy quyền về Bình. Nếu policy không cho phép ủy quyền tiếp, hệ thống phải từ chối chuỗi đó. Nếu có cho phép, cần giới hạn số lớp, phạm vi và người phê duyệt. Không được để một chuỗi delegation vô hạn hoặc quay lại chính principal.

## 12. Thay đổi chứng từ sau khi route và xử lý race condition

Một task có thể được giao cho Chi thay An, nhưng trong lúc đó requester thay đổi hoặc delegation của Chi bị thu hồi. Workflow phải xử lý các thay đổi đồng thời.

### 12.1. Những trường làm thay đổi kết quả SoD hoặc thẩm quyền

- Requester, creator, beneficiary.
- Pháp nhân, cost center, đơn vị hoặc loại chứng từ.
- Giá trị, tiền tệ, tỷ giá và tổng cam kết.
- Approval matrix, role, delegation và alternate list.
- Trạng thái nhân sự hoặc quyền tài khoản.

Khi một trường quan trọng thay đổi, workflow cần hủy/đóng task cũ theo cách có audit trail, tính lại tuyến và tạo task mới. Không chuyển kết quả duyệt cũ sang bản chứng từ mới nếu policy không cho phép.

### 12.2. Hai người cùng thao tác

Có thể xảy ra khi task được giao lại nhưng người cũ vẫn mở màn hình. Hệ thống cần:

- Kiểm tra task assignment và version ngay khi submit decision.
- Dùng khóa giao dịch hoặc optimistic concurrency để chỉ một quyết định hợp lệ được ghi nhận.
- Nếu task đã thu hồi, trả thông báo task không còn hiệu lực.
- Không cho hai người cùng duyệt hoặc một người duyệt sau khi đã bị loại do SoD.
- Ghi log cả hành động bị từ chối nếu cần cho kiểm toán.

### 12.3. Kiểm tra qua mọi kênh

SoD không chỉ áp dụng trên giao diện người dùng. Phải kiểm tra ở API, mobile, email approval link, batch action và integration endpoint. Nếu UI ẩn nút duyệt nhưng API vẫn chấp nhận lệnh của requester, kiểm soát đã thất bại.

## 13. Thiết kế trạng thái và thông báo cho người dùng

Một số trạng thái tham chiếu:

| Trạng thái | Ý nghĩa |
| --- | --- |
| PENDING_APPROVAL | Có task đang chờ người duyệt hợp lệ |
| APPROVER_RESOLUTION | Đang tìm principal/delegate/alternate phù hợp |
| SOD_CONFLICT | Candidate bị loại do xung đột SoD |
| ON_HOLD_NO_APPROVER | Không có người thay thế hợp lệ; cần xử lý exception |
| REASSIGNED | Task đã được giao cho alternate |
| DELEGATION_EXPIRED | Ủy quyền hết hiệu lực hoặc bị thu hồi |
| RETURNED | Chứng từ được trả lại để sửa |
| REJECTED | Chứng từ bị từ chối |
| APPROVED | Đã đủ các node phê duyệt hợp lệ |
| CANCELLED | Chứng từ được hủy theo quyền |

Đây là tên trạng thái minh họa; sản phẩm ERP có thể dùng tên khác. Điều quan trọng là trạng thái phản ánh đúng lý do chờ và người chịu trách nhiệm tiếp theo.

### 13.1. Thông báo cho requester

Thông báo nên giải thích hành động cần làm mà không tiết lộ quá nhiều thông tin nhạy cảm. Ví dụ:

> Yêu cầu PR-041 đang chờ phân công người phê duyệt thay thế do người được ủy quyền không thể xử lý yêu cầu này theo quy tắc phân tách nhiệm vụ. Bộ phận quản trị phê duyệt đang xử lý; bạn sẽ nhận thông báo khi có người được giao.

Không nên hiển thị thông tin cá nhân hoặc lý do nhạy cảm chi tiết của người khác nếu requester không có quyền xem. Với Process Owner, log nội bộ có thể hiển thị candidate, delegation ID và mã lý do đầy đủ.

## 14. Bằng chứng và audit trail

Để giải thích tại sao một người được giao hoặc bị loại khỏi task, cần lưu được các quyết định tự động.

### 14.1. Các trường audit tối thiểu

| Nhóm | Bằng chứng |
| --- | --- |
| Chứng từ | Document ID, version, requester, creator, beneficiary, pháp nhân, cost center, giá trị |
| Approval node | Node ID, ma trận và policy version, thứ tự duyệt |
| Principal | User/employee ID, role, phạm vi và thẩm quyền gốc |
| Delegation | Delegation ID, principal, delegate, thời hạn, phạm vi, hạn mức, trạng thái |
| SoD evaluation | Các danh tính được so sánh, loại xung đột, kết quả pass/fail |
| Candidate resolution | Danh sách candidate, thứ tự xét, lý do loại và người được chọn |
| Actual decision | Người thao tác thực tế, vai trò, thời điểm, quyết định, lý do |
| Exception | Case ID, owner, escalation, phê duyệt ngoại lệ và kết quả |
| System context | Môi trường, tenant, timezone, correlation ID và nguồn kích hoạt |

Không chỉ lưu kết quả cuối cùng “approved by Chi”. Cần lưu vì sao Chi được chọn, An bị loại, principal là Bình và delegation DG-017 đã được đánh giá.

### 14.2. Audit trail phải bất biến theo chính sách

Lịch sử quyết định không nên bị sửa hoặc xóa tùy tiện. Nếu có điều chỉnh, lưu sự kiện bổ sung, người thực hiện, lý do và liên kết với quyết định trước. Thời hạn lưu và quyền truy cập tuân theo chính sách lưu trữ, kiểm toán và bảo vệ dữ liệu của doanh nghiệp.

## 15. Ma trận kiểm thử SIT/UAT cho tuyến ủy quyền và thay thế

### 15.1. Kịch bản cốt lõi

| Test ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| DEL-01 | An là requester và delegate của Bình; Chi là alternate hợp lệ | An bị loại do SoD; task giao Chi cùng approval node |
| DEL-02 | Hòa là requester; An là delegate hợp lệ của Bình | An nhận task nếu delegation còn hiệu lực và không có xung đột |
| DEL-03 | An là requester/delegate, không có alternate | Task ON_HOLD_NO_APPROVER; tạo exception cho Process Owner |
| DEL-04 | Delegation chưa đến ngày bắt đầu | Không giao task cho delegate |
| DEL-05 | Delegation hết hạn trước thời điểm bấm duyệt | Không chấp nhận quyết định; tìm tuyến thay thế |
| DEL-06 | Delegation bị thu hồi khi task đang chờ | Thu hồi task cũ, đánh giá lại principal/alternate |
| DEL-07 | Delegate đúng thời hạn nhưng sai pháp nhân | Không dùng delegation |
| DEL-08 | Delegate đúng phạm vi nhưng giá trị vượt hạn mức | Không dùng delegate; chọn tuyến khác đủ thẩm quyền hoặc giữ chờ |
| DEL-09 | Alternate cũng là creator/requester bị cấm | Loại alternate và tìm người tiếp theo |
| DEL-10 | Không tìm được alternate cùng node | Không bỏ node; giữ chờ/escalate |
| DEL-11 | Requester đổi sau khi task được giao | Hủy task cũ nếu xung đột mới xuất hiện; route lại |
| DEL-12 | Hai người bấm duyệt gần như đồng thời sau reassignment | Chỉ task/actor hiện hành được ghi nhận; task cũ bị từ chối |
| DEL-13 | Gửi lệnh duyệt qua API khi actor bị loại do SoD | API từ chối, ghi audit |
| DEL-14 | Chuỗi delegation tạo vòng lặp | Chặn cấu hình hoặc không resolve được task; tạo exception |
| DEL-15 | Nhiều alternate cùng hợp lệ | Chọn theo thứ tự/tiêu chí policy, lưu lý do chọn |
| DEL-16 | Workflow có hai node song song, một node xung đột | Chỉ thay người ở node bị xung đột; node còn lại vẫn theo quy tắc |

### 15.2. Phân biệt SIT và UAT

- **SIT** kiểm tra thuật toán resolve principal/delegate, hiệu lực delegation, identity mapping, API, trạng thái task, concurrency và audit event.
- **UAT** để Process Owner, Procurement và người duyệt xác nhận tuyến thay thế đúng quy chế, không bỏ cấp, người dùng hiểu trạng thái chờ và có thể xử lý exception.
- **Security/SoD test** xác nhận mọi kênh thao tác đều chặn tự duyệt, bao gồm UI, mobile, email link và API.
- **Regression** xác nhận các giao dịch không có xung đột vẫn route bình thường, không làm chậm hoặc chặn nhầm người duyệt hợp lệ.

### 15.3. Bằng chứng nghiệm thu

Mỗi test case nên lưu:

- Test ID, version workflow và version SoD policy.
- Dữ liệu requester/creator/beneficiary và principal/delegate/alternate.
- Delegation ID, phạm vi, hạn mức và thời gian hiệu lực.
- Approval node, kết quả route, người bị loại và lý do.
- Người được giao, trạng thái task và quyết định.
- Log API/UI, correlation ID và thời điểm.
- Bằng chứng không có node nào bị bỏ qua.
- Người thực hiện, người xác nhận và kết quả pass/fail.

## 16. Tiêu chí go/no-go và xử lý ngoại lệ

### 16.1. Điều kiện go

Có thể nghiệm thu khi:

- Người đề nghị không thể tự phê duyệt qua delegation hoặc alternate.
- Delegation được kiểm tra đúng thời gian, phạm vi, loại chứng từ và hạn mức.
- Alternate có thẩm quyền tương đương hoặc phù hợp với approval node.
- Nếu không có alternate, workflow giữ chờ và chuyển đúng exception owner.
- Mọi kênh quyết định đều thực thi cùng kiểm tra SoD.
- Task cũ bị thu hồi khi delegation hoặc phạm vi thay đổi.
- Audit trail thể hiện principal, acting approver, delegation và route reason.
- Các test biên và tình huống concurrency đạt.

### 16.2. Điều kiện no-go

Không đưa workflow vào production nếu:

- Người requester có thể duyệt giao dịch của mình bằng delegation.
- Hệ thống tự bỏ cấp phê duyệt khi không có alternate.
- Alternate có thể vượt hạn mức hoặc sai phạm vi nhưng vẫn được giao task.
- Delegation hết hạn/thu hồi vẫn có thể dùng để duyệt.
- API hoặc email approval bypass được kiểm tra SoD.
- Không xác định được ai là principal và ai là acting approver.
- Không có audit trail cho quyết định route và việc loại candidate.

### 16.3. Cách xử lý khi phát hiện lỗi production

Nếu phát hiện một giao dịch đã được tự duyệt qua delegation:

1. Ghi nhận incident và xác định các chứng từ bị ảnh hưởng.
2. Ngăn các task tương tự tiếp tục route sai; có thể tạm dừng nhánh workflow theo quyền.
3. Xác định quyết định nào đã được ghi nhận, giao dịch nào đã phát sinh tiếp theo.
4. Báo Process Owner/Finance/Compliance theo quy trình sự cố.
5. Xác định hành động cần làm với chứng từ đã duyệt: rà soát lại, phê duyệt lại hoặc giao dịch điều chỉnh theo thẩm quyền.
6. Sửa rule, role hoặc delegation và kiểm thử hồi quy.
7. Rà soát log để xác định phạm vi, nguyên nhân và thời gian ảnh hưởng.
8. Lưu quyết định xử lý và bằng chứng đóng incident.

Không xóa lịch sử phê duyệt để che việc tự duyệt. Nếu cần phê duyệt lại, phải lưu quyết định cũ, lý do vô hiệu/không hợp lệ và quyết định thay thế.

## 17. Quản trị chính sách ủy quyền và thay đổi sau go-live

Delegation là dữ liệu có vòng đời, không nên được cấu hình bằng một trường “backup approver” không có ngày hiệu lực hoặc phạm vi.

Cần quy định:

- Ai được tạo, sửa, phê duyệt và thu hồi delegation.
- Principal có được tự chọn delegate hay cần cấp trên duyệt.
- Có cho phép ủy quyền tiếp hay không.
- Phạm vi pháp nhân, loại chứng từ, giá trị và hành động.
- Cách xử lý task đang chờ khi delegation thay đổi.
- Cách thông báo cho principal, delegate và Process Owner.
- Thời hạn lưu lịch sử và báo cáo ủy quyền.
- Quy trình rà soát delegation đang hoạt động định kỳ.

### 17.1. Thay đổi SoD policy

Khi doanh nghiệp thay đổi quy định tự phê duyệt, cần versioning và ngày hiệu lực. Chứng từ đang chờ phải có quy tắc chuyển tiếp: giữ policy snapshot, đánh giá lại hoặc gửi duyệt lại. Không thay rule giữa chừng mà không lưu version đã áp dụng.

### 17.2. Theo dõi chỉ số vận hành

| Chỉ số | Ý nghĩa |
| --- | --- |
| Số task bị chặn do SoD | Nhận diện xung đột thường xuyên hoặc cấu hình ủy quyền chưa hợp lý |
| Tỷ lệ task được route tới alternate | Đánh giá mức độ phụ thuộc vào người thay thế |
| Số exception không có approver | Phát hiện khoảng trống trong ma trận hoặc tổ chức |
| Thời gian xử lý exception | Đo khả năng giải quyết khi không có tuyến hợp lệ |
| Số delegation hết hạn nhưng còn task | Phát hiện task cần tái phân công |
| Số lần thử duyệt bị từ chối | Phát hiện lỗi thao tác hoặc hành vi cần rà soát |
| Tỷ lệ audit evidence đầy đủ | Bảo đảm truy vết quyết định |

Không đặt mục tiêu giảm số task bị chặn bằng cách nới lỏng SoD. Mục tiêu là giảm xung đột phát sinh do lập kế hoạch ủy quyền kém, đồng thời giữ nguyên kiểm soát bắt buộc.

## 18. Bài tập thực hành

### Đề bài

Một công ty dùng workflow mua hàng với quy tắc:

- PR dưới **50.000.000 VND** cần Trưởng bộ phận duyệt.
- PR từ **50.000.000 VND** đến dưới **200.000.000 VND** cần Trưởng bộ phận rồi Giám đốc chức năng.
- PR từ **200.000.000 VND** trở lên cần thêm CFO.
- Người đề nghị không được tự duyệt PR.
- Người được ủy quyền chỉ được duyệt cho pháp nhân TM01, cost center CC-110, PR/PO thường và giá trị tối đa 100.000.000 VND.
- Delegation có hiệu lực từ **10/06/2026 đến hết 20/06/2026**.
- Nếu delegate xung đột, workflow phải tìm alternate cùng cấp theo danh sách đã duyệt; nếu không có, giữ chờ và chuyển Process Owner. Không được tự bỏ cấp.

Danh tính:

- **An – EMP-101:** người đề nghị PR-041 và PR-043; cũng là delegate của Bình.
- **Bình – EMP-201:** Trưởng bộ phận, principal approver.
- **Chi – EMP-202:** alternate approver cùng cấp, được chỉ định cho TM01/CC-110.
- **Dũng – EMP-301:** Giám đốc chức năng.
- **Hòa – EMP-102:** người đề nghị PR-042.
- **Minh – EMP-203:** alternate khác, chỉ có hạn mức duyệt 50.000.000 VND.

Các chứng từ:

| Chứng từ | Người đề nghị | Pháp nhân/đơn vị | Giá trị | Thời điểm cần xử lý |
| --- | --- | --- | ---: | --- |
| PR-041 | An | TM01/CC-110 | 35.000.000 VND | 15/06/2026 |
| PR-042 | Hòa | TM01/CC-110 | 35.000.000 VND | 15/06/2026 |
| PR-043 | An | TM01/CC-110 | 120.000.000 VND | 15/06/2026 |
| PR-044 | Hòa | TM01/CC-110 | 35.000.000 VND | 21/06/2026 |
| PR-045 | Hòa | TM02/CC-220 | 35.000.000 VND | 15/06/2026 |
| PR-046 | An | TM01/CC-110 | 35.000.000 VND | 15/06/2026; Chi bị thu hồi quyền trước lúc bấm duyệt |

**Yêu cầu:**

1. Với từng PR, xác định Bình, An, Chi hoặc Minh có thể nhận task hay không; giải thích dựa trên SoD, thời hạn, phạm vi và hạn mức.
2. Thiết kế tuyến thay thế cho PR-041 khi An là delegate nhưng cũng là requester.
3. Với PR-043, xác định có thể giao An duyệt thay Bình không và tuyến tiếp theo là ai.
4. Với PR-044, xử lý ra sao khi delegation đã hết hiệu lực.
5. Với PR-045, giải thích vì sao delegation của An không được dùng dù còn thời hạn.
6. Với PR-046, xác định hành động khi alternate bị thu hồi quyền sau khi nhận task nhưng trước khi ra quyết định.
7. Viết ít nhất sáu test case bổ sung và nêu bằng chứng cần lưu cho mỗi quyết định route.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**PR-041:** An là requester và delegate của Bình nên không được duyệt. Chi có thể nhận task cùng node nếu role, phạm vi và quyền còn hiệu lực. Nếu Chi không hợp lệ, thử alternate khác đủ thẩm quyền; nếu không có, giữ chờ/escalate. Minh có thể không đủ nếu policy/hạn mức hoặc danh sách ưu tiên không cho phép.

**PR-042:** Hòa là requester, An không phải requester và delegation còn hiệu lực, đúng TM01/CC-110, PR thường, 35 triệu dưới hạn mức 100 triệu. An có thể duyệt thay Bình nếu không có xung đột khác. Sau khi node Trưởng bộ phận hoàn tất, workflow tiếp tục theo các node còn lại nếu có.

**PR-043:** An không phải requester; tuy nhiên giá trị 120 triệu vượt hạn mức delegation 100 triệu nên An không được dùng quyền ủy quyền. Giao Bình nếu còn hoạt động, hoặc alternate đủ hạn mức và được policy cho phép; không giao Minh nếu hạn mức chỉ 50 triệu. Nếu không có alternate hợp lệ, giữ chờ. Theo ma trận giả định, 120 triệu còn cần Giám đốc chức năng sau node Trưởng bộ phận.

**PR-044:** Ngày 21/06 đã ngoài thời hạn DG-017; không giao An. Nếu Bình còn hoạt động thì giao Bình; nếu không, tìm alternate hợp lệ cùng cấp hoặc giữ chờ.

**PR-045:** Sai pháp nhân và cost center so với phạm vi delegation TM01/CC-110; không giao An theo DG-017. Dùng principal/alternate được phê duyệt cho TM02/CC-220.

**PR-046:** Chi đã nhận task nhưng bị thu hồi quyền trước khi bấm duyệt. Tại decision-time validation, từ chối quyết định của Chi, đóng/thu hồi task và resolve lại principal/alternate. Không dùng quyền đã hết hiệu lực.

**Bằng chứng:** requester/creator, scope, giá trị, delegation ID và effective window, hạn mức, kết quả SoD, candidate bị loại và lý do, alternate được chọn, approval node, policy version, thời điểm và actor thực tế.

</details>

## 19. Mẫu đặc tả và checklist triển khai

### 19.1. Mẫu đặc tả rule

```text
APPROVAL_NODE_ID:
DOCUMENT_TYPE:
LEGAL_ENTITY / ORGANIZATIONAL_SCOPE:
REQUESTER / CREATOR / BENEFICIARY:
ORIGINAL_APPROVER (PRINCIPAL):
DELEGATION_ID:
DELEGATE:
DELEGATION_EFFECTIVE_FROM / TO:
DELEGATION_SCOPE / VALUE_LIMIT:
SOD_POLICY_VERSION:
CONFLICT_CHECK_FIELDS:
ALTERNATE_APPROVER_LIST / PRIORITY:
ALTERNATE_AUTHORITY_CHECK:
FALLBACK / ESCALATION_OWNER:
NO_ELIGIBLE_APPROVER_ACTION:
TASK_REASSIGNMENT_RULE:
DECISION_TIME_REVALIDATION:
AUDIT_FIELDS:
SIT / UAT TEST IDS:
PROCESS OWNER SIGN-OFF:
OPEN DECISIONS:
```

### 19.2. Checklist phê duyệt thiết kế

- [ ] Đã định nghĩa requester, creator, beneficiary, principal, delegate và actual approver.
- [ ] Chính sách nêu rõ vai trò nào không được tự phê duyệt giao dịch.
- [ ] Delegation có principal, delegate, thời hạn, phạm vi, hạn mức và hành động cụ thể.
- [ ] SoD được kiểm tra khi định tuyến và ngay trước khi ghi nhận quyết định.
- [ ] Candidate bị xung đột được loại khỏi task dù delegation còn hiệu lực.
- [ ] Alternate được chọn đúng approval node và có thẩm quyền tương ứng.
- [ ] Không tự bỏ cấp hoặc chuyển cho System Admin khi không tìm thấy alternate.
- [ ] Có exception queue, owner, SLA và escalation.
- [ ] Task bị thu hồi khi delegation hết hạn, bị thu hồi hoặc phạm vi thay đổi.
- [ ] Thay đổi chứng từ/requester kích hoạt đánh giá lại khi cần.
- [ ] API, mobile, email link và các kênh khác dùng cùng kiểm tra SoD.
- [ ] Có kiểm soát concurrency để task cũ không được duyệt sau reassignment.
- [ ] Audit trail ghi principal, acting approver, delegation ID, route reason và policy version.
- [ ] SIT/UAT bao phủ delegate xung đột, alternate, không có alternate, hết hạn và thu hồi.
- [ ] Process Owner, Procurement, Finance, Security và QA xác nhận theo thẩm quyền.

**Điểm cần ghi nhớ:** người được ủy quyền không mặc nhiên được duyệt mọi giao dịch thuộc quyền của principal. Khi delegate đồng thời là người đề nghị, workflow phải **chặn task đó do SoD, tìm người thay thế có thẩm quyền tại đúng cấp, hoặc giữ chờ để xử lý exception**. Kiểm tra cả lúc giao task lẫn lúc ra quyết định, lưu rõ principal và người thao tác thực tế, giúp ERP duy trì kiểm soát ngay cả khi tổ chức có nghỉ phép, ủy quyền và thay đổi nhân sự.

