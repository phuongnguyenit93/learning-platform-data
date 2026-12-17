# Lưu vết rủi ro được chấp nhận và người phê duyệt

> **Chương:** Quyết định go-live  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt rủi ro, issue, defect, waiver và điều kiện go-live.
2. Xác định rủi ro còn lại sau khi đã triển khai biện pháp kiểm soát.
3. Đánh giá mức độ rủi ro và xác định có thể chấp nhận trong phạm vi nào.
4. Phân biệt risk owner, action owner, người đánh giá, người phê duyệt và người ra quyết định go/no-go.
5. Lập hồ sơ risk acceptance có mô tả, tác động, bằng chứng, kiểm soát bù, thời hạn và điều kiện xem xét lại.
6. Xác định trường hợp phải Hold/No-Go dù tổng điểm rủi ro hoặc bảng cân đối thử có vẻ đạt.
7. Liên kết risk register, defect log, waiver, business sign-off và quyết định của ban chỉ đạo.
8. Áp dụng quy trình lưu vết rủi ro vào diễn tập CD-09, gồm lỗi mapping R1, mốc rollback 22:45, lần diễn tập R2 và giao dịch OFF-09.

## 2. Vì sao quyết định go-live cần hồ sơ chấp nhận rủi ro?

Go-live là quyết định đưa hệ thống vào xử lý giao dịch thật. Tại thời điểm quyết định, dự án có thể còn những vấn đề chưa đóng hoàn toàn: một báo cáo phụ chưa thuận tiện, một interface có giới hạn tải đã biết, một quy trình tạm thời cần theo dõi hoặc một hành động khắc phục đã được lên lịch.

Không phải mọi vấn đề còn mở đều có cùng mức độ. Một số có thể được xử lý sau go-live nếu có kiểm soát bù an toàn; một số khác ảnh hưởng trực tiếp đến tính đúng đắn của dữ liệu, tiền, quyền truy cập hoặc khả năng phục hồi và phải chặn quyết định.

Hồ sơ chấp nhận rủi ro giúp tổ chức trả lời:

- Rủi ro cụ thể là gì và có thể xảy ra trong điều kiện nào?
- Tài sản, quy trình, pháp nhân, khách hàng hoặc dữ liệu nào bị ảnh hưởng?
- Mức độ rủi ro trước và sau kiểm soát là bao nhiêu?
- Biện pháp nào đã được thực hiện và bằng chứng nào chứng minh?
- Phần rủi ro còn lại được ai sở hữu?
- Ai có thẩm quyền chấp nhận phần rủi ro đó?
- Chấp nhận trong phạm vi và thời hạn nào?
- Khi nào phải xem xét lại, dừng hoặc mở lại quyết định?

Một quyết định “chấp nhận” không xóa rủi ro và không chuyển trách nhiệm vận hành sang người ký. Nó ghi nhận rằng người có thẩm quyền đã xem xét bằng chứng, hiểu phần phơi nhiễm còn lại và chấp thuận trong phạm vi được giao.

## 3. Phân biệt risk, issue, defect, waiver và go-live decision

| Khái niệm | Ý nghĩa | Ví dụ ERP |
|---|---|---|
| **Risk** | Sự kiện chưa chắc xảy ra nhưng nếu xảy ra sẽ gây tác động | Interface có thể xử lý lặp payment khi retry sau timeout |
| **Issue** | Vấn đề đã xảy ra và cần xử lý | Queue hiện có message bị treo |
| **Defect** | Hành vi hệ thống khác với yêu cầu hoặc expected result | AR-01 được map sang sai business partner |
| **Waiver** | Ngoại lệ được phê duyệt đối với một yêu cầu/tiêu chí cụ thể | Cho phép một báo cáo phụ được hoàn thiện sau go-live |
| **Risk acceptance** | Quyết định chính thức chấp nhận phần rủi ro còn lại | Chấp nhận một giới hạn vận hành có kiểm soát trong thời hạn xác định |
| **Go-live decision** | Quyết định cho phép, giữ, hoãn hoặc từ chối đưa hệ thống vào vận hành | GO, GO with Conditions, HOLD hoặc NO-GO |

Một defect có thể tạo ra risk; một issue có thể làm risk đã xảy ra; waiver có thể là một cách ghi nhận ngoại lệ. Nhưng không nên đổi tên defect nghiêm trọng thành “risk accepted” để vượt quality gate.

Ví dụ, mapping sai khoản phải thu đã xảy ra là defect/data issue. Rủi ro tiếp theo là khách hàng và khoản quá hạn bị nhận diện sai, có thể dẫn tới thu hồi nợ, báo cáo và quyết định tài chính sai. Hồ sơ cần giữ cả defect gốc và risk record liên quan.

## 4. Rủi ro vốn có và rủi ro còn lại

### 4.1. Inherent risk

Inherent risk là mức rủi ro trước khi tính đến các biện pháp kiểm soát. Nó phản ánh mức phơi nhiễm nếu quy trình hoặc hệ thống hoạt động mà không có kiểm soát bổ sung.

### 4.2. Controls and mitigations

Biện pháp xử lý có thể gồm:

- Preventive control: ngăn lỗi xảy ra, như validation khóa đối tác hoặc approval workflow.
- Detective control: phát hiện lỗi, như reconciliation theo partner/document/due date.
- Corrective control: sửa lỗi đã xảy ra, như reset/reversal hợp lệ và chạy lại migration.
- Contingency/recovery: giới hạn tác động, như rollback trước deadline.
- Compensating control: kiểm soát bù khi chưa thể triển khai kiểm soát chính.

Biện pháp chỉ được tính là có hiệu lực khi có owner, cách thực hiện, tần suất và bằng chứng. Một kế hoạch “sẽ kiểm tra thủ công” chưa phải kiểm soát bù đầy đủ nếu không nêu ai kiểm tra, kiểm tra những gì, trước thời điểm nào và xử lý sai lệch ra sao.

### 4.3. Residual risk

Residual risk là phần rủi ro còn lại sau khi đã xem xét các kiểm soát đang hoạt động. Đây là phần cần được so với risk appetite/tolerance và trình đúng thẩm quyền.

Không tự động giảm risk rating chỉ vì đã ghi một action vào kế hoạch. Chỉ giảm khi kiểm soát đã triển khai và có bằng chứng đủ tin cậy.

### 4.4. Risk acceptance không thay thế remediation

Nếu có thể sửa lỗi trước go-live trong thời gian an toàn, ưu tiên xử lý và retest. Risk acceptance chỉ phù hợp khi phần rủi ro còn lại được hiểu rõ, nằm trong thẩm quyền và có thể theo dõi. Không dùng chữ ký để thay thế một hành động sửa lỗi khả thi mà bắt buộc phải hoàn thành trước vận hành.

## 5. Các loại rủi ro thường gặp trước go-live ERP

| Nhóm | Ví dụ | Tác động có thể có |
|---|---|---|
| Data integrity | Sai khóa khách hàng, thiếu open item, duplicate opening balance | Sai công nợ, báo cáo và quyết định |
| Financial | Sai account determination, payment trùng, sai số dư | Thiệt hại tiền, sai báo cáo tài chính |
| Inventory | Sai quantity/location/value, stock-in-transit treo | Thiếu hàng, sai giá trị tồn và kế hoạch |
| Access/security | Role quá rộng, SoD conflict, service account dùng sai | Truy cập trái phép hoặc gian lận |
| Integration | Endpoint sai, message mất/lặp, queue backlog | Giao dịch không đến hoặc xử lý nhiều lần |
| Availability/recovery | Không đủ thời gian rollback, backup không xác minh | Gián đoạn vận hành |
| Compliance | Thiếu phê duyệt hoặc audit evidence bắt buộc | Vi phạm chính sách/pháp lý |
| Operational | Thiếu nhân sự trực, runbook chưa sẵn sàng | Không xử lý được sự cố |
| Adoption/process | Người dùng tiếp tục giao dịch ngoài ERP | Dữ liệu phân tán, kiểm soát bị bỏ qua |
| Third-party | Ngân hàng, nhà cung cấp hoặc carrier chưa sẵn sàng | Không hoàn tất giao dịch đầu-cuối |

Rủi ro phải được mô tả theo quy trình và tác động thực tế. Không chỉ ghi chung “data risk high” hoặc “integration risk medium”.

## 6. Mô tả rủi ro có thể đánh giá được

### 6.1. Cấu trúc risk statement

Một risk statement nên có:

**Do** nguyên nhân/điều kiện, **có thể xảy ra** sự kiện, **dẫn đến** hậu quả cụ thể.

Ví dụ:

> Do bước chuẩn hóa rút hai mã khách hàng A-09 và B-09 thành cùng khóa 09, AR-01 và AR-02 có thể bị gán nhầm business partner, dẫn đến sai tuổi nợ, đối chiếu công nợ và quyết định thu hồi tiền.

### 6.2. Thông tin cần ghi

- Risk ID và ngày nhận diện.
- Nguyên nhân/điều kiện.
- Sự kiện rủi ro.
- Hậu quả và phạm vi.
- Quy trình, pháp nhân, hệ thống và dữ liệu liên quan.
- Tín hiệu cảnh báo hoặc trigger.
- Kiểm soát hiện có.
- Inherent rating và residual rating.
- Risk owner và action owner.
- Kế hoạch xử lý và thời hạn.
- Quyết định và người phê duyệt.

### 6.3. Tránh mô tả mơ hồ

Các câu như “có thể có vấn đề dữ liệu”, “rủi ro tích hợp”, “người dùng chưa sẵn sàng” không đủ để chấp nhận. Cần chỉ rõ đối tượng, sự kiện, điều kiện, hậu quả, cách phát hiện và hành động.

## 7. Đánh giá khả năng xảy ra và mức độ tác động

### 7.1. Likelihood

Có thể dùng thang định tính:

| Mức | Diễn giải |
|---|---|
| 1 — Rare | Hiếm, có điều kiện đặc biệt mới xảy ra |
| 2 — Unlikely | Ít khả năng, chưa có dấu hiệu thường xuyên |
| 3 — Possible | Có thể xảy ra trong điều kiện vận hành dự kiến |
| 4 — Likely | Khả năng cao hoặc đã có dấu hiệu lặp |
| 5 — Almost Certain | Gần như chắc chắn nếu không thay đổi |

### 7.2. Impact

Đánh giá riêng các chiều:

- Tài chính: số tiền, số dư, payment, doanh thu/chi phí.
- Nghiệp vụ: quy trình bị dừng, giao dịch bị chậm hoặc sai.
- Dữ liệu: mất, trùng, sai khóa, sai quyền sở hữu.
- Khách hàng/đối tác: thanh toán, giao hàng, hóa đơn hoặc công nợ sai.
- Bảo mật: truy cập trái phép, rò rỉ hoặc thay đổi không được phép.
- Pháp lý/tuân thủ: nghĩa vụ bắt buộc và audit.
- Vận hành: downtime, recovery và nhân sự.

Không chỉ dùng giá trị tiền để đánh giá. Một lỗi quyền truy cập có thể nghiêm trọng dù chưa ghi nhận thiệt hại tài chính.

### 7.3. Ma trận định tính

| Likelihood \ Impact | 1 — Insignificant | 2 — Minor | 3 — Moderate | 4 — Major | 5 — Severe |
|---|---|---|---|---|---|
| 5 — Almost Certain | Medium | High | High | Critical | Critical |
| 4 — Likely | Medium | Medium | High | Critical | Critical |
| 3 — Possible | Low | Medium | High | High | Critical |
| 2 — Unlikely | Low | Low | Medium | High | High |
| 1 — Rare | Low | Low | Medium | Medium | High |

Ma trận này chỉ là ví dụ minh họa. Tổ chức phải dùng risk framework và ngưỡng đã phê duyệt. Một số tiêu chí như pháp lý, an toàn, dữ liệu tài chính trọng yếu hoặc truy cập trái phép có thể là hard gate dù điểm số tổng thấp.

### 7.4. Không để điểm số che khuất hard gate

Không lấy trung bình các rủi ro để quyết định go-live. Một rủi ro Critical không thể được bù bởi nhiều rủi ro Low. Cần xem cả mức độ, loại tác động, khả năng phát hiện và khả năng phục hồi.

## 8. Phân biệt risk owner và người phê duyệt

Đây là điểm quan trọng nhất của hồ sơ risk acceptance. Người theo dõi rủi ro không nhất thiết có quyền chấp nhận rủi ro thay cho tổ chức.

| Vai trò | Trách nhiệm |
|---|---|
| **Risk Owner** | Chịu trách nhiệm theo dõi rủi ro, bảo đảm biện pháp xử lý và báo cáo khi mức rủi ro thay đổi |
| **Action Owner** | Thực hiện hành động giảm thiểu, khắc phục hoặc kiểm soát bù |
| **Risk Assessor** | Phân tích likelihood, impact, residual risk và tính hiệu lực của kiểm soát |
| **Control Owner** | Xác nhận kiểm soát đang hoạt động và có bằng chứng |
| **Risk Acceptance Authority** | Có thẩm quyền chấp nhận phần residual risk trong giới hạn được giao |
| **Go-live Decision Authority** | Quyết định GO/HOLD/NO-GO cho release hoặc phạm vi go-live |
| **Risk Coordinator/PMO** | Duy trì risk register, theo dõi hạn, hồ sơ và escalation |

### 8.1. Risk Owner

Risk Owner phải hiểu quy trình và hậu quả của rủi ro, có khả năng theo dõi chỉ báo và yêu cầu hành động. Họ không được tự nhận quyền chấp nhận nếu approval matrix không giao quyền đó.

### 8.2. Action Owner

Action Owner thực hiện công việc cụ thể, ví dụ sửa mapping, kiểm tra endpoint, bổ sung role test hoặc hoàn thành reconciliation. Người này báo cáo kết quả và cung cấp evidence; không tự kết luận rủi ro đã được chấp nhận.

### 8.3. Risk Acceptance Authority

Người phê duyệt phải có thẩm quyền tương ứng với loại rủi ro, giá trị, pháp nhân và phạm vi ảnh hưởng. Có thể là Finance Director, Security/Control Owner, Operations Executive hoặc cấp được ủy quyền, tùy governance.

### 8.4. Go-live Decision Authority

Ban chỉ đạo hoặc người được ủy quyền ra quyết định go-live sau khi xem các xác nhận chuyên môn và risk acceptance hợp lệ. Việc ký chấp nhận một rủi ro đơn lẻ không tự động cho phép mở production.

### 8.5. Nguyên tắc độc lập

- Người thực hiện hành động không tự xác nhận độc lập rằng kiểm soát của mình hiệu quả nếu policy yêu cầu reviewer.
- Người tạo giao dịch không tự duyệt ngoại lệ thuộc SoD.
- Người sở hữu rủi ro không tự phê duyệt vượt hạn mức được giao.
- Người phê duyệt phải được cung cấp đủ evidence và có thời gian xem xét.

## 9. Ai có quyền chấp nhận loại rủi ro nào?

### 9.1. Thẩm quyền theo domain

| Domain | Xác nhận chuyên môn | Risk acceptance authority tham khảo |
|---|---|---|
| AR/AP/GL và số dư | Finance Controller/Chief Accountant | Finance Director hoặc cấp được ủy quyền |
| Inventory quantity/value | Warehouse/Inventory Control và Finance | Supply Chain/Operations + Finance theo loại tác động |
| Master data | Data Owner | Data Governance Owner hoặc Process Owner theo policy |
| Access/SoD | Security/Control Owner | CISO/Control Authority hoặc cấp được giao |
| Endpoint/integration | Technical/Integration Owner | IT Service Owner/Technology Authority |
| Recovery/availability | Operations/BCP Owner | Operations Executive/Service Owner |
| Business process | Process Owner | Process Sponsor/Steering theo governance |
| Compliance/legal | Compliance/Legal Owner | Authority được quy định theo chính sách/pháp luật |

Đây là mô hình tham khảo. Phải dùng đúng approval matrix và delegation của tổ chức. Không tự suy ra chức danh cụ thể nếu dự án chưa xác định.

### 9.2. Rủi ro liên domain

Một rủi ro có thể cần nhiều xác nhận chuyên môn. Ví dụ mapping AR sai vừa là rủi ro dữ liệu, vừa là rủi ro tài chính và nghiệp vụ thu hồi nợ. Data Owner xác nhận mapping; Finance xác nhận công nợ; Process Owner xác nhận quy trình. Người có thẩm quyền cuối cùng chấp nhận rủi ro theo governance của tổ chức.

Không yêu cầu một người ký thay tất cả domain. Các chữ ký chuyên môn là đầu vào cho quyết định tổng thể.

### 9.3. Hạn mức và phạm vi phê duyệt

Approval matrix phải nêu:

- Loại rủi ro và mức độ.
- Giá trị hoặc mức ảnh hưởng.
- Pháp nhân, site và quy trình.
- Thời gian chấp nhận.
- Quyền phê duyệt độc lập hoặc đồng phê duyệt.
- Cấp escalation khi vượt hạn mức.

Nếu rủi ro vượt thẩm quyền của người đề xuất, hồ sơ phải được chuyển cấp. Không chia nhỏ một rủi ro thành nhiều record để né approval threshold.

## 10. Các phương án xử lý rủi ro

| Phương án | Ý nghĩa | Khi phù hợp |
|---|---|---|
| **Avoid** | Thay đổi hoặc dừng hoạt động để loại bỏ phơi nhiễm | Quy trình không an toàn hoặc không thể đáp ứng điều kiện bắt buộc |
| **Mitigate/Reduce** | Giảm likelihood hoặc impact | Có thể sửa mapping, thêm validation hoặc kiểm soát |
| **Transfer/Share** | Chuyển giao hoặc chia sẻ một phần tác động theo hợp đồng/bảo hiểm | Có bên thứ ba nhận trách nhiệm thực sự |
| **Accept** | Chấp nhận residual risk trong phạm vi thẩm quyền | Rủi ro còn lại nằm trong tolerance và có monitoring |
| **Defer/Hold** | Hoãn quyết định cho tới khi có thêm bằng chứng hoặc kiểm soát | Chưa đủ dữ liệu hoặc chưa đạt hard gate |

Không nhầm Transfer với việc ghi tên nhà cung cấp vào risk register. Hợp đồng hoặc SLA phải thực sự phân bổ trách nhiệm và vẫn cần đánh giá phần rủi ro tổ chức giữ lại.

## 11. Khi nào không được chấp nhận rủi ro để vượt go-live gate?

Một số điều kiện phải được xem là hard gate theo policy và loại nghiệp vụ. Ví dụ:

- Số dư hoặc khoản mở trọng yếu sai khóa, sai đối tác, sai tiền hoặc không đối soát.
- Có nguy cơ payment duplicate hoặc không xác định được trạng thái thanh toán.
- Quyền truy cập trái phép, SoD trọng yếu hoặc dữ liệu nhạy cảm bị lộ.
- Không thể xác định giao dịch nào đã được xử lý khi retry.
- Không có phương án backup/restore/rollback bắt buộc.
- Endpoint trỏ sai production tenant hoặc môi trường.
- Nghĩa vụ pháp lý/kiểm soát bắt buộc chưa đáp ứng.
- Thiếu người có thẩm quyền xác nhận nghiệp vụ hoặc tài chính trọng yếu.

Risk acceptance không thể biến một kết quả sai thành đúng. Nếu dữ liệu sai, phải sửa và đối soát; nếu quyền sai, phải sửa role; nếu không còn thời gian rollback, phải hoãn hoặc chọn phương án an toàn khác.

### 11.1. Rủi ro có thể xem xét chấp nhận

Một issue ít ảnh hưởng có thể được xem xét nếu:

- Không ảnh hưởng tính đúng đắn của giao dịch trọng yếu.
- Không vi phạm luật hoặc kiểm soát bắt buộc.
- Có workaround đã thử và an toàn.
- Có owner và thời hạn khắc phục.
- Có monitoring và trigger dừng.
- Người có thẩm quyền phê duyệt đúng phạm vi.

### 11.2. Không dùng conditional GO cho hard gate

GO with Conditions chỉ áp dụng cho điều kiện được phép tồn tại theo governance. Không sử dụng để vượt qua hard gate như sai công nợ, duplicate payment, bypass quyền hoặc không đủ thời gian phục hồi.

## 12. Nội dung bắt buộc của risk acceptance record

Một record phải đủ chi tiết để người khác có thể tái dựng lý do quyết định.

| Trường | Nội dung |
|---|---|
| Risk ID | Mã duy nhất |
| Title | Tên rủi ro ngắn gọn |
| Date identified | Ngày phát hiện |
| Project/release | Dự án, wave và release |
| Process/system | Quy trình, module, interface |
| Legal entity/site | Pháp nhân, địa điểm và phạm vi |
| Risk statement | Nguyên nhân – sự kiện – hậu quả |
| Affected assets/data | Tài sản, khoản mở, người dùng, giao dịch |
| Inherent rating | Mức trước kiểm soát |
| Existing controls | Kiểm soát đang hoạt động |
| Evidence | Bằng chứng chứng minh kiểm soát |
| Residual rating | Mức sau kiểm soát |
| Treatment decision | Avoid, Mitigate, Transfer, Accept hoặc Hold |
| Risk Owner | Người chịu trách nhiệm theo dõi |
| Action Owner | Người thực hiện hành động |
| Acceptance Authority | Người có thẩm quyền chấp nhận |
| Scope/conditions | Phạm vi, giới hạn và điều kiện |
| Effective/expiry date | Thời gian bắt đầu và hết hạn |
| Review trigger | Sự kiện buộc xem xét lại |
| Monitoring | Chỉ số, tần suất và báo động |
| Contingency | Cách dừng, khôi phục hoặc giảm tác động |
| Decision rationale | Lý do chấp nhận hoặc từ chối |
| Approval evidence | Chữ ký, timestamp và delegation |
| Status/history | Trạng thái và lịch sử thay đổi |

Không để trống risk owner, authority, scope, expiry hoặc monitoring khi đề nghị Accepted.

## 13. Quy trình lập, xem xét và phê duyệt risk acceptance

### 13.1. Các bước thực hiện

1. **Nhận diện:** ghi nhận rủi ro từ test, migration, rehearsal, security review, operations hoặc business workshop.
2. **Phân loại:** liên kết với process, system, legal entity, data và release.
3. **Đánh giá:** xác định nguyên nhân, likelihood, impact và residual risk.
4. **Xác minh kiểm soát:** kiểm tra biện pháp đã thực hiện, owner, evidence và hiệu lực.
5. **Đề xuất xử lý:** avoid, mitigate, transfer/share, accept hoặc hold.
6. **Xác định thẩm quyền:** tra approval matrix và delegation.
7. **Review độc lập:** domain owner, control owner hoặc risk function xem xét khi cần.
8. **Quyết định:** người có thẩm quyền chấp nhận, từ chối hoặc yêu cầu bổ sung.
9. **Ghi nhận:** lưu rationale, scope, conditions, expiry và approval evidence.
10. **Theo dõi:** risk owner cập nhật indicator, action và trigger.
11. **Đóng/mở lại:** đóng khi rủi ro được loại bỏ hoặc giảm theo tiêu chí; mở lại khi điều kiện thay đổi.

### 13.2. Hồ sơ phải được trình trước thời điểm cần quyết định

Không đợi đến phút cuối của cutover mới xin chữ ký. Risk acceptance pack cần được chuẩn bị trong rehearsal và readiness review, để người phê duyệt có thời gian hiểu hậu quả và hỏi lại.

Nếu xuất hiện rủi ro mới trong cửa sổ cutover, có thể dùng quy trình escalation khẩn cấp nhưng vẫn phải lưu đầy đủ thời điểm, bằng chứng, người quyết định và lý do.

### 13.3. Không phê duyệt bằng im lặng

Không phản hồi, vắng mặt trong cuộc họp, nhận email hoặc tiếp tục tham gia dự án không được coi là chấp nhận. Trạng thái phải là Pending/Hold cho tới khi có quyết định rõ ràng.

### 13.4. Quyết định phải có căn cứ

Biên bản phải cho biết:

- Bằng chứng nào đã được xem.
- Những lựa chọn nào đã cân nhắc.
- Vì sao không thể xử lý trước go-live.
- Vì sao kiểm soát bù đủ an toàn.
- Rủi ro nào tổ chức vẫn giữ lại.
- Ai có thẩm quyền và căn cứ thẩm quyền.
- Điều kiện nào làm quyết định hết hiệu lực.

## 14. Kiểm soát bù, điều kiện và giới hạn chấp nhận

### 14.1. Kiểm soát bù cần có thiết kế cụ thể

Một compensating control phải mô tả:

- Mục tiêu kiểm soát.
- Người thực hiện và người review.
- Dữ liệu/phạm vi được kiểm tra.
- Tần suất và thời điểm.
- Tiêu chí pass/fail.
- Evidence cần lưu.
- Cách escalation khi fail.
- Ngày kết thúc hoặc thời điểm thay bằng kiểm soát chính.

Ví dụ, nếu một báo cáo phụ chưa tự động hóa, có thể dùng đối chiếu thủ công có kiểm soát trong thời hạn ngắn. Nhưng nếu báo cáo đó là bằng chứng pháp lý bắt buộc hoặc dùng để ngăn payment sai, phải đánh giá xem kiểm soát thủ công có thực sự đáp ứng nghĩa vụ và hard gate hay không.

### 14.2. Conditions phải đo được

Tránh điều kiện chung như “theo dõi chặt”, “xử lý sớm” hoặc “cố gắng khắc phục”. Dùng:

- Owner cụ thể.
- Ngày/giờ hoàn tất.
- Số liệu hoặc ngưỡng cảnh báo.
- Evidence cần nộp.
- Người kiểm tra.
- Hành động khi quá hạn hoặc fail.

### 14.3. Expiry và review date

Risk acceptance cần thời hạn. Nếu không có expiry, ngoại lệ tạm thời có thể trở thành trạng thái vĩnh viễn. Đến hạn phải:

- Đóng rủi ro nếu đã xử lý và xác minh.
- Gia hạn bằng phê duyệt mới nếu vẫn trong tolerance.
- Tăng biện pháp kiểm soát.
- Dừng quy trình hoặc thu hồi quyền nếu không còn an toàn.

Gia hạn phải có rationale mới và không tự động kéo dài.

### 14.4. Trigger buộc xem xét lại

- Mức độ hoặc phạm vi ảnh hưởng tăng.
- Control fail hoặc không còn được thực hiện.
- Phát sinh incident/defect mới.
- Thay đổi build, endpoint, mapping, role hoặc quy trình.
- Hết hạn waiver hoặc delegation.
- Chỉ số vượt ngưỡng.
- Có yêu cầu mới từ Finance, Security, Legal hoặc regulator.
- Điều kiện cutover/rollback khác với giả định đã phê duyệt.

## 15. Lưu vết phê duyệt và tính toàn vẹn hồ sơ

### 15.1. Bằng chứng phê duyệt

Mỗi quyết định cần lưu:

- Risk ID và phiên bản record.
- Người đề xuất và người phê duyệt.
- Chức danh/vai trò và phạm vi authority.
- Delegation evidence nếu ký thay.
- Ngày giờ, timezone và phương thức phê duyệt.
- Decision: Accepted, Rejected, Deferred hoặc Hold.
- Scope, conditions và expiry.
- Bằng chứng đã xem và rationale.

### 15.2. Không chỉ lưu ảnh chữ ký

Ảnh chữ ký hoặc email “OK” không đủ nếu không xác định được nội dung được chấp nhận. Hồ sơ cần liên kết đến đúng version của risk record, defect, evidence và conditions. Với workflow/e-signature, lưu transaction ID và audit trail.

### 15.3. Versioning

Không ghi đè lịch sử risk acceptance. Mỗi thay đổi về rating, scope, control, approver hoặc expiry phải tạo version/change record có:

- Giá trị trước và sau.
- Người thay đổi.
- Thời điểm.
- Lý do.
- Người review/phê duyệt.

### 15.4. Repository và quyền truy cập

Lưu risk register, decision log, evidence và waiver trong repository chính thức có:

- Phân quyền theo vai trò.
- Version history và audit trail.
- Liên kết với defect/change/release record.
- Retention theo chính sách.
- Khả năng truy xuất theo risk ID, process, release và approver.

Không lưu bản duy nhất trong email cá nhân hoặc thư mục không kiểm soát.

## 16. Liên kết risk register với go-live decision

### 16.1. Risk register

Risk register là danh sách có cấu trúc để theo dõi rủi ro, owner, rating, action, due date, status và decision. Nó phải liên kết với:

- Defect/issue register.
- Cutover task/runbook.
- Data reconciliation.
- Access/SoD assessment.
- Integration/interface readiness.
- Business acceptance.
- Operations readiness.
- Go-live decision record.

### 16.2. Go-live decision pack

Trước cuộc họp go/no-go, chuẩn bị:

1. Readiness dashboard.
2. Danh sách hard gate và kết quả.
3. Risk register có residual rating.
4. Danh sách risk acceptance đã được phê duyệt.
5. Các risk còn Pending/Rejected/Expired.
6. Defect và waiver còn mở.
7. Data/Finance/Security/Operations sign-off.
8. Cutover timeline và latest rollback start.
9. Rollback/recovery status.
10. Đề xuất GO/HOLD/NO-GO và rationale.

### 16.3. Không dùng số lượng risk accepted làm chỉ số thành công

Nhiều risk được chấp nhận không chứng minh dự án quản trị tốt. Có thể phản ánh thiết kế yếu hoặc gate bị nới lỏng. Cần xem loại rủi ro, mức độ, thời hạn, số quá hạn, control effectiveness và số incident sau go-live.

### 16.4. Decision log

Go-live decision record cần chỉ ra risk IDs đã xem, các rủi ro bị từ chối, điều kiện còn mở, người có quyền quyết định và thời điểm quyết định. Nếu hoãn hoặc rollback, phải lưu cả lý do và trạng thái hệ thống sau hành động.

## 17. Trạng thái và vòng đời risk acceptance

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Identified | Mới nhận diện | Mô tả và phân loại |
| Assessed | Đã đánh giá | Xác định inherent/residual risk |
| Mitigation In Progress | Đang giảm thiểu | Theo dõi action owner và due date |
| Pending Approval | Đã trình | Chờ đúng authority |
| Accepted | Được chấp nhận trong scope/expiry | Theo dõi control và trigger |
| Accepted with Conditions | Chấp nhận kèm điều kiện cụ thể | Theo dõi từng condition |
| Rejected | Không chấp nhận | Sửa, tránh hoặc escalate |
| Deferred/Hold | Chưa đủ căn cứ hoặc chưa tới thời điểm | Không được coi là approval |
| Expired | Hết hạn | Review và quyết định lại |
| Closed | Rủi ro đã được xử lý/không còn áp dụng | Lưu closure evidence |
| Reopened | Rủi ro tái xuất hiện hoặc điều kiện đổi | Đánh giá lại |

Không chuyển từ Pending sang Accepted chỉ vì go-live date đã đến. Trạng thái phản ánh quyết định thực tế và evidence.

## 18. Áp dụng CD-09: bối cảnh và số dư chốt nguồn

> **Tình huống thực hành:** Công ty CT09 dùng VND, giờ Việt Nam. Thời điểm chốt nguồn là 20:00 ngày 30/09/2026. Đích là môi trường thử có thể đặt lại. Các giá trị tiền trong bảng tính bằng triệu đồng. Hai phương án chuyển đổi có công cụ và nhật ký riêng; không nạp lại bằng Migration Cockpit vào hệ thống đã chuyển đổi.

### 18.1. Các khoản mở và đối tượng phải bảo toàn

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Không chỉ bảo toàn tổng giá trị. Mỗi khoản mở phải đúng khóa đối tác, chứng từ, hạn thanh toán, tài khoản và số tiền. Tồn kho phải đúng lượng, vị trí và giá trị; tài sản phải đúng nguyên giá và hao mòn; tiền gửi phải khớp sao kê.

### 18.2. Bảng cân đối thử

| Bên Nợ | Triệu VND | Bên Có | Triệu VND |
|---|---:|---|---:|
| Phải thu | 130 | Hao mòn lũy kế | 30 |
| Tồn kho | 60 | Phải trả | 70 |
| Nguyên giá tài sản | 120 | Vốn | 250 |
| Tiền gửi | 40 | | |
| **Tổng Nợ** | **350** | **Tổng Có** | **350** |

FA-01 có nguyên giá 120 và hao mòn lũy kế 30, giá trị còn lại 90. Dòng giá trị tài sản 90 trong bảng nguồn là giá trị còn lại; không cộng thêm 90 vào bảng cân đối thử khi nguyên giá 120 và hao mòn 30 đã được ghi nhận.

Nếu import từng open item đã tạo số dư tài khoản đối chiếu, không import thêm số dư tổng tương ứng lần nữa. Nếu không kiểm soát điểm này, sổ cái có thể bị ghi trùng dù từng khoản mở trông có vẻ hợp lệ.

### 18.3. Những điều kiện không được đánh đổi

Trong CD-09, các điều kiện phải được xác minh:

- Không lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào.
- AR-01 và AR-02 phải đúng business partner.
- AP-01 phải đúng BP-C và trạng thái chưa thanh toán.
- ST-01 phải đúng 100 chiếc, vị trí PL1/K01/M01/L01 và giá trị 60 triệu.
- FA-01 phải thể hiện gross 120, accumulated depreciation 30 và net book value 90, không double count.
- BK-01 phải khớp số dư sao kê 40 triệu.
- Tổng Nợ/Có 350/350 là điều kiện kiểm tra tổng thể, không thay thế kiểm tra chi tiết.

## 19. CD-09 R1: ghi nhận rủi ro và quyết định không chấp nhận

### 19.1. Sự kiện R1

Ở lượt R1, bước chuẩn hóa rút hai mã khách A-09 và B-09 thành cùng khóa 09. Bảng mapping bị sửa tay nhưng ghép nhầm:

- AR-01 trị giá 80 triệu của khách A-09 sang BP-B.
- AR-02 trị giá 50 triệu của khách B-09 sang BP-A.

Kết quả vẫn có hai khoản phải thu, tổng 130 triệu và bảng cân đối thử vẫn cân. Nhưng phân bổ theo đối tác sai:

| Đối tác | Nguồn đúng | R1 thực tế | Chênh lệch đích − nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | **−30** |
| BP-B | 50 | 80 | **+30** |
| **Tổng** | **130** | **130** | **0** |

Khoản quá hạn của A-09 bị gắn sang BP-B. Đây là lỗi dữ liệu đã xảy ra, không chỉ là một khả năng trong tương lai. Nó tạo ra rủi ro về tuổi nợ, thu hồi nợ, đối chiếu khách hàng và báo cáo.

### 19.2. Mẫu risk record cho R1

| Trường | Giá trị CD-09 |
|---|---|
| Risk/Issue ID | CD09-R1-AR-MAP |
| Process | Accounts Receivable / Opening Items |
| Risk statement | Do hai mã khách bị chuẩn hóa thành khóa 09, khoản mở có thể bị gán sai BP, dẫn đến sai tuổi nợ và đối chiếu |
| Event observed | AR-01 → BP-B; AR-02 → BP-A |
| Impact | Sai partner-level balance 30 triệu mỗi chiều; khoản quá hạn thuộc sai khách |
| Inherent risk | Critical đối với tính đúng đắn dữ liệu công nợ |
| Control evidence | R1 reconciliation theo partner/source key/document/due date |
| Residual status | Không chấp nhận; hard gate chưa đạt |
| Risk owner | Finance/AR Process Owner theo phân công dự án |
| Action owner | Data Migration/Mapping Lead |
| Technical evidence owner | Migration/Integration Lead |
| Decision authority | Steering Committee/authorized go-live authority, sau xác nhận Finance |
| Decision | NO-GO cho kết quả R1; giữ log, sửa mapping, reset/reversal hợp lệ và chạy R2 |

Các vai trò trên là phân công cho tình huống học tập; dự án thực tế phải thay bằng người và authority đã được phê duyệt.

### 19.3. Vì sao không được chấp nhận R1?

- Sai khóa đối tác là sai dữ liệu trọng yếu.
- Tổng AR 130 triệu không phát hiện được hoán đổi.
- Bảng cân đối thử 350/350 không chứng minh đúng khách hàng.
- Khoản quá hạn bị chuyển sang đối tác khác.
- Không có cơ sở để Finance ký xác nhận số liệu R1.
- Không thể dùng một kiểm tra tổng hợp để bù cho lỗi chi tiết trên khoản mở.

Quyết định đúng là **không chấp nhận R1 để go-live**. Giữ nguyên nhật ký R1, đánh dấu hai dòng sai, sửa mapping và dùng thủ tục reset/reversal hợp lệ trong môi trường thử trước R2. Không nạp chồng hai khoản mới lên kết quả R1.

### 19.4. Lưu vết quyết định

Hồ sơ phải giữ:

- Run ID và timestamp R1.
- Source key, target key sai và target key đúng.
- Giá trị từng khoản và variance BP-A/B.
- Reconciliation report và defect reference.
- Người phát hiện, người kiểm tra và người nhận trách nhiệm sửa.
- Quyết định không ký R1 và lý do.
- Phương án reset/reversal và bằng chứng target đã sạch.

Không xóa R1 sau khi chạy R2. R1 là bằng chứng cho thấy lỗi đã xảy ra và vì sao kiểm soát được bổ sung.

## 20. CD-09 R2: điều kiện khắc phục và bằng chứng chấp nhận

### 20.1. Chạy lại cùng đầu vào

Sau khi sửa mapping:

- AR-01 phải liên kết đúng BP-A với 80 triệu.
- AR-02 phải liên kết đúng BP-B với 50 triệu.
- Chạy cùng đầu vào R2 phải giữ đúng một dòng cho từng khóa nguồn.
- Không có khoản R1 còn sót hoặc khoản mới bị nạp chồng.
- Đối chiếu theo đối tác, chứng từ, hạn thanh toán và tài khoản.

### 20.2. Nhánh thử riêng với BP-B thiếu trường bắt buộc

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra:

- Đối tượng liên quan bị từ chối rõ ràng.
- Error log chỉ ra trường/đối tượng thiếu.
- Các dòng hợp lệ không bị ghi nhận trùng khi retry.
- Sau khi bổ sung trường, chỉ tải lại phần bị từ chối theo thủ tục hỗ trợ.

Nhánh lỗi phải có run ID riêng, không trộn vào kết quả R2 chuẩn. Một dòng bị từ chối đúng cách là bằng chứng validation hoạt động; nó không được biến thành một khoản mở hợp lệ hoặc bị bỏ quên trong queue.

### 20.3. Tiêu chí chấp nhận sau R2

Chỉ xem xét xác nhận dữ liệu khi:

- Mỗi source key có đúng một target record.
- Partner, document, due date và account khớp.
- Không có sai lệch quantity hoặc amount.
- Không còn duplicate, missing hoặc rejected record không có owner.
- Bảng cân đối thử vẫn 350/350 và các khoản mở khớp chi tiết.
- FA-01 không bị double count.
- BK-01 khớp sao kê.
- Finance ký đối chiếu công nợ và sổ cái.

R2 đúng khóa là bằng chứng khắc phục lỗi R1. Nó không tự động là quyết định go-live; quyền, kết nối, recovery và nhân sự trực vẫn phải được xác nhận.

### 20.4. Giao dịch thu thử 20 triệu trên bản sao sau R2

Trong bản sao sau R2, thử thu 20 triệu đồng cho AR-01:

- AR-01/BP-A còn **60 triệu**.
- AR-02/BP-B còn **50 triệu**.
- Tiền gửi tăng từ 40 lên **60 triệu**.
- Khoản quá hạn vẫn thuộc BP-A.

Giao dịch này là phép thử sau R2 trên bản sao riêng. Phải có transaction reference và reconciliation riêng; loại giao dịch thử khỏi biên bản số dư tại thời điểm chốt nguồn 20:00 ngày 30/09/2026. Không cộng ngược giao dịch thử vào snapshot ban đầu.

## 21. CD-09: mốc rollback và quyết định hoãn

### 21.1. Đồng hồ diễn tập

| Giờ Việt Nam | Mốc | Bằng chứng |
|---|---|---|
| 20:00–20:30 | Khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn và xác nhận bản phục hồi | Freeze confirmation, source snapshot, job/interface status, restore point |
| 20:30–21:40 | Chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở theo thứ tự phụ thuộc | Run ID, mapping version, load log, reject log |
| 21:40–22:10 | Đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi | Reconciliation report, BP-A/B variance, defect/decision log |
| 22:10 | Ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng thêm 20 phút | Estimate, resource confirmation, revised timeline |
| 00:00 ngày 01/10 | Hạn đưa hệ thống đã xác minh trở lại phục vụ | Go/no-go decision và service readiness |

### 21.2. Tính thời điểm quyết định cuối

Khôi phục cần:

- Restore: 45 phút.
- Verification: 15 phút.
- Safety buffer: 15 phút.
- Tổng: **75 phút**.

Hạn mở lại hệ thống là 00:00 ngày 01/10. Vì vậy:

\[
\text{Latest Rollback Start}=00{:}00-75\text{ phút}=22{:}45
\]

Tại 22:10, nếu tiếp tục theo ước lượng ban đầu, R2 mất 40 phút và kiểm chứng thêm 20 phút, chỉ có thể xác nhận lúc **23:10**. Mốc này đã muộn hơn 22:45, nên không còn đủ 75 phút để restore, verify và giữ buffer trước 00:00.

### 21.3. Hồ sơ quyết định hoãn

Tại 22:10:

- R1 có lỗi hoán đổi hai khách hàng.
- Chủ nghiệp vụ không ký số liệu R1.
- Trưởng vận hành báo không còn đủ cửa sổ dự phòng nếu tiếp tục R2 theo ước lượng ban đầu.
- Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45.

Quyết định này phải được ghi là **NO-GO/POSTPONE**, không phải Accepted Risk. Tổ chức không chấp nhận sai lệch dữ liệu R1; tổ chức chọn hoãn để bảo toàn khả năng khôi phục.

### 21.4. Mẫu decision record cho mốc 22:10

| Trường | Nội dung |
|---|---|
| Decision ID | CD09-GO-NO-GO-R1 |
| Time | 22:10, giờ Việt Nam |
| Trigger | R1 mapping AR-01/AR-02 sai đối tác; Finance chưa ký |
| Remaining work | R2 40 phút + verification 20 phút |
| Reopen deadline | 00:00 ngày 01/10 |
| Rollback duration | 45 + 15 + 15 = 75 phút |
| Latest rollback start | 22:45 |
| Forecast verification | 23:10 |
| Risk | Không đủ cửa sổ khôi phục nếu tiếp tục |
| Decision | NO-GO/POSTPONE; bắt đầu restore trước hoặc tại 22:45 |
| Business confirmation | Chủ nghiệp vụ không ký R1 |
| Operations input | Trưởng vận hành xác nhận thiếu cửa sổ dự phòng |
| Final authority | Ban chỉ đạo |
| Evidence | R1 log, reconciliation, timeline, recovery estimate, decision log |

Không chờ tới 23:10 mới ra quyết định. Một kế hoạch thử tiếp chỉ hợp lý nếu vẫn còn đủ thời gian cho phương án an toàn khi thử thất bại.

## 22. Lần diễn tập độc lập tiếp theo và điều kiện phê duyệt

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước **22:35**. Đây là một lượt riêng, cần run ID, config version và nhật ký riêng; không gộp với lượt R1 đã bị hoãn.

Chỉ được phê duyệt khi đồng thời xác nhận:

1. Số dư và khoản mở đúng theo đối tác, chứng từ, hạn và tài khoản.
2. Inventory đúng quantity, location và value.
3. Fixed asset đúng nguyên giá, hao mòn và giá trị còn lại.
4. Bank balance khớp sao kê.
5. Phân quyền production và service account đúng scope.
6. Endpoint, kết nối và authentication hoạt động.
7. Interface, queue, scheduler và retry/idempotency đã được kiểm tra.
8. Khả năng phục hồi và thời gian rollback còn đáp ứng kế hoạch.
9. Finance, Warehouse, Operations và process owner ký phần thuộc trách nhiệm.
10. Nhân sự trực và escalation contact sẵn sàng.

R2 hoàn tất trước 22:35 là một mốc tiến triển, không tự động cho phép GO. Nếu các xác nhận còn lại chưa hoàn tất hoặc cửa sổ rollback không còn đủ, phải tiếp tục HOLD/NO-GO.

## 23. Giao dịch ngoại tuyến OFF-09 và rủi ro ghi nhận trùng

OFF-09 phát sinh lúc **21:55** trong cửa sổ cutover. Giao dịch này không nằm trong snapshot nguồn lúc 20:00.

### 23.1. Kiểm soát bắt buộc

- Ghi OFF-09 vào offline transaction register, gồm thời điểm, người tạo, chứng từ và trạng thái.
- Không cộng OFF-09 vào số dư chốt nguồn 20:00.
- Khi quyết định hệ thống nào tiếp tục phục vụ, chọn đúng một hệ thống làm nơi nhập giao dịch.
- Trước khi nhập, tra cứu reference để xác nhận OFF-09 chưa được ghi nhận ở hệ thống được chọn.
- Nhập đúng một lần sau khi hệ thống được mở lại.
- Lưu document ID, người nhập, thời điểm và bằng chứng đối chiếu.
- Kiểm tra interface/queue không gửi lại cùng giao dịch lần thứ hai.

### 23.2. Phân công

Process Owner chịu trách nhiệm xác định giao dịch thuộc quy trình nào và nơi tiếp tục xử lý. Người vận hành nhập giao dịch sau khi hệ thống mở; Operations xác nhận trạng thái dịch vụ; Finance hoặc owner chuyên môn đối chiếu kết quả nếu có tác động tài chính. Người kiểm tra độc lập xác nhận không có bản ghi trùng.

### 23.3. Rủi ro không được xem là đã chấp nhận trước khi đối soát

Việc ghi OFF-09 vào register không đồng nghĩa giao dịch đã được ghi nhận trên ERP. Việc nhập một lần cũng chưa đủ nếu queue có thể gửi lại. Chỉ đóng action khi có document ID duy nhất, trạng thái đích, log interface và reconciliation chứng minh giao dịch được ghi đúng một lần.

Nếu rollback về hệ thống cũ, nhập OFF-09 ở hệ thống cũ sau khi mở lại. Nếu go-live được phê duyệt trên ERP mới, nhập ở ERP mới. Không ghi cùng giao dịch ở cả hai hệ thống.

## 24. Bàn giao và chữ ký theo chuyên môn

Trong CD-09, hồ sơ phải phân biệt xác nhận chuyên môn và quyết định cuối:

| Vai trò | Phần xác nhận | Bằng chứng |
|---|---|---|
| Trưởng tài chính | Đối chiếu công nợ, số dư và sổ cái | AR/AP reconciliation, TB, GL report |
| Trưởng kho | Số lượng và giá trị tồn | Stock count, inventory reconciliation |
| Trưởng vận hành | Thời gian, khả năng phục hồi và nhân sự trực | Cutover timeline, restore/verification estimate, roster |
| Chủ nghiệp vụ | Chấp nhận kết quả quy trình/khoản mở trong phạm vi | Business reconciliation và acceptance |
| Ban chỉ đạo | Quyết định cuối GO/HOLD/NO-GO | Decision record, risk register và sign-offs |

Trưởng tài chính không ký thay trưởng kho về số lượng thực tế. Trưởng kho không ký thay Finance về công nợ và GL. Trưởng vận hành xác nhận khả năng phục hồi, không tự quyết định chấp nhận sai số liệu nghiệp vụ. Ban chỉ đạo ra quyết định cuối dựa trên các xác nhận đó.

### 24.1. Bộ bằng chứng phải lưu

- Run ID, config version và timestamp.
- Khóa nguồn, khóa đích sai và khóa đúng.
- Báo cáo chênh lệch trước/sau R1 và R2.
- Người thực hiện, người kiểm tra và người phê duyệt.
- Finance reconciliation và TB.
- Warehouse quantity/value reconciliation.
- Operations recovery estimate và decision time.
- OFF-09 register và document ID sau reopen.
- Queue, interface và background job status sau mở lại.
- Quyết định hoãn/GO/NO-GO và lý do.

### 24.2. Phân biệt ba hồ sơ

1. **Technical log:** chứng minh thao tác, migration run, endpoint, interface, queue và job đã chạy thế nào.
2. **Business acceptance:** chứng minh số dư, dữ liệu, số lượng và quy trình được nghiệp vụ xác nhận.
3. **Project decision record:** chứng minh ai quyết định GO/HOLD/NO-GO, dựa trên bằng chứng nào và tại thời điểm nào.

Không dùng một file log kỹ thuật thay thế chữ ký nghiệp vụ hoặc quyết định của ban chỉ đạo.

## 25. Mẫu hồ sơ chấp nhận rủi ro

Mẫu sau dùng để lập một record cho từng rủi ro. Thay trường trong ngoặc vuông bằng dữ liệu thực; không để trống phần authority, scope, expiry hoặc evidence khi trình Accepted.

~~~text
RISK ACCEPTANCE RECORD

1. IDENTIFICATION
Risk ID:
Title:
Project / Release / Wave:
Process / Module / Interface:
Legal Entity / Site / Data Scope:
Date Identified:
Related Defect / Issue / Change ID:

2. RISK STATEMENT
Cause / Condition:
Risk Event:
Business / Financial / Data / Security / Operational Consequence:
Affected Assets / Users / Transactions:
Trigger / Early Warning Indicator:

3. ASSESSMENT
Inherent Likelihood:
Inherent Impact:
Inherent Rating:
Existing Controls:
Control Evidence:
Residual Likelihood:
Residual Impact:
Residual Rating:
Hard Gate? [Yes/No + rationale]

4. TREATMENT
Treatment: [Avoid / Mitigate / Transfer-Share / Accept / Hold]
Mitigation / Compensating Control:
Control Owner:
Action Owner:
Risk Owner:
Monitoring / Frequency:
Threshold / Trigger:
Contingency / Stop Action:

5. ACCEPTANCE SCOPE
What is accepted:
What is excluded:
Legal Entity / Process / User / Transaction scope:
Conditions:
Effective Date:
Expiry Date:
Review Date / Trigger:
Remediation Plan:

6. DECISION AND AUTHORITY
Risk Assessor:
Domain / Control Reviewer:
Acceptance Authority:
Authority Basis / Approval Limit:
Delegation Evidence (if applicable):
Decision: [Accepted / Accepted with Conditions / Rejected / Hold]
Decision Rationale:
Evidence Reviewed:

7. SIGN-OFF
Risk Owner:
Control Owner:
Acceptance Authority:
Date / Time / Timezone:
Signature / Workflow Transaction ID:

8. MONITORING AND CLOSURE
Review Results:
Threshold Breaches:
Action Status:
Closure Evidence:
Closed By / Date:
Version History:
~~~

## 26. Mẫu sổ đăng ký rủi ro và decision log

### 26.1. Risk register

| Risk ID | Risk statement | Residual rating | Risk owner | Action owner | Treatment | Approver | Expiry | Status |
|---|---|---|---|---|---|---|---|---|
| [R-01] | [Cause-event-impact] | [Level] | [Role] | [Role] | [Mitigate/Accept/Hold] | [Authority] | [Date] | [State] |

Mỗi dòng phải dẫn đến record chi tiết. Risk register tổng hợp không thay thế bằng chứng và rationale của từng quyết định.

### 26.2. Decision log

| Trường | Nội dung |
|---|---|
| Decision ID | Mã quyết định |
| Related Risk IDs | Các rủi ro được xem xét |
| Date/time/timezone | Thời điểm |
| Trigger | Vì sao cần quyết định |
| Evidence reviewed | Báo cáo và xác nhận đã xem |
| Options considered | Các phương án |
| Decision | GO/HOLD/NO-GO/Accept/Reject |
| Decision authority | Người/cấp quyết định |
| Rationale | Lý do và đánh đổi |
| Conditions/actions | Điều kiện, owner, deadline |
| Next review | Mốc xem xét tiếp |

### 26.3. Bản đồ liên kết hồ sơ

~~~text
Defect / Issue / Rehearsal Finding
              |
              v
Risk Register and Assessment
              |
              v
Control Evidence / Mitigation / Residual Risk
              |
              v
Risk Acceptance Record (if eligible)
              |
              v
Domain Sign-offs (Finance / Data / Security / Ops)
              |
              v
Go-live Decision Pack
              |
              v
GO / HOLD / NO-GO Decision Log
              |
              v
Monitoring / Expiry / Closure / Reopen
~~~

## 27. Ma trận kiểm tra risk acceptance và go-live governance

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| RSK-01 | Risk statement chỉ ghi “data risk” | Trả lại để mô tả nguyên nhân, sự kiện và hậu quả |
| RSK-02 | Không có risk owner | Không trình phê duyệt |
| RSK-03 | Action owner bị nhầm với acceptance authority | Làm rõ vai trò |
| RSK-04 | Người phê duyệt vượt hạn mức/không có delegation | Chữ ký không hợp lệ |
| RSK-05 | Risk acceptance không có expiry | Không chấp nhận |
| RSK-06 | Kiểm soát bù chưa có evidence | Không giảm residual rating |
| RSK-07 | Điều kiện chỉ ghi “theo dõi chặt” | Yêu cầu owner, ngưỡng, tần suất và evidence |
| RSK-08 | Risk hard gate được đề nghị conditional GO | HOLD/NO-GO; xử lý hard gate |
| RSK-09 | Defect sai dữ liệu được đổi tên thành accepted risk | Giữ defect và không cho vượt gate |
| RSK-10 | Tổng GL cân nhưng partner-level balance sai | Gate fail; cần reconciliation chi tiết |
| RSK-11 | Risk accepted nhưng scope không ghi pháp nhân | Record không đầy đủ |
| RSK-12 | Email “OK” không gắn version/evidence | Không đủ approval evidence |
| RSK-13 | Không phản hồi được hiểu là đồng ý | Trạng thái Pending/Hold |
| RSK-14 | Waiver hết hạn nhưng vẫn dùng | Reassess và phê duyệt lại |
| RSK-15 | Control owner báo kiểm soát fail | Mở lại residual assessment |
| RSK-16 | R1 AR-01/AR-02 bị hoán đổi nhưng tổng AR đúng | Không chấp nhận; giữ R1 log và sửa mapping |
| RSK-17 | R1 GL cân nhưng khoản quá hạn thuộc sai khách | Finance không ký; không GO |
| RSK-18 | R2 cùng input tạo nhiều dòng cho một source key | Reconciliation fail; không ký dữ liệu |
| RSK-19 | R2 dự kiến xác minh 23:10, rollback latest start 22:45 | Postpone; không chờ tới 23:10 |
| RSK-20 | OFF-09 nhập vào hai hệ thống | Duplicate; chỉ một system of record |
| RSK-21 | OFF-09 cộng vào snapshot 20:00 | Snapshot reconciliation fail |
| RSK-22 | R2 rehearsal pass nhưng access/connectivity/recovery/staffing chưa xác nhận | Chưa GO |
| RSK-23 | Finance/Warehouse/Operations chưa ký phần chuyên môn | Giữ Hold cho phần liên quan |
| RSK-24 | Risk acceptance record thay đổi sau khi ký nhưng không version | Audit trail fail |
| RSK-25 | Risk trigger vượt ngưỡng sau go-live | Kích hoạt contingency và reopen review |

## 28. Chỉ số theo dõi chất lượng risk governance

| Chỉ số | Cách hiểu |
|---|---|
| Open critical risk count | Số rủi ro Critical còn mở |
| Risk acceptance by rating | Số risk được chấp nhận theo mức residual |
| Overdue mitigation actions | Hành động giảm thiểu quá hạn |
| Expired acceptance count | Hồ sơ chấp nhận đã hết hạn |
| Control effectiveness | Tỷ lệ kiểm soát có evidence đạt |
| Reopened risk rate | Tỷ lệ rủi ro phải mở lại |
| Approval cycle time | Thời gian từ trình đến quyết định |
| Unauthorized acceptance count | Số quyết định không đúng thẩm quyền |
| Go-live decision reversal | Số quyết định phải đổi do thông tin/rủi ro mới |
| Post-go-live risk incidents | Sự cố liên quan rủi ro đã ghi nhận |

Không dùng số lượng risk accepted thấp làm mục tiêu nếu điều đó khiến rủi ro bị che giấu. Cũng không dùng số lượng risk accepted cao làm bằng chứng quản trị tốt. Đánh giá dựa trên chất lượng record, hiệu lực kiểm soát, thẩm quyền và kết quả thực tế.

## 29. Bài tập thực hành

### Đề bài

Sử dụng dữ liệu CD-09:

1. Lập risk statement cho lỗi R1 làm AR-01 và AR-02 bị hoán đổi BP-A/B.
2. Tính variance theo quy ước đích trừ nguồn cho từng đối tác.
3. Giải thích vì sao tổng AR 130 và trial balance 350/350 không đủ để chấp nhận R1.
4. Xác định risk owner, action owner, domain reviewer và go-live decision authority.
5. Nêu bằng chứng phải lưu trước khi chạy R2.
6. Xác định điều kiện để R2 được xem xét chấp nhận.
7. Tính latest rollback start khi hạn mở lại là 00:00 và recovery cần 45 phút, verification 15 phút, buffer 15 phút.
8. Ở 22:10, R2 và verification dự kiến xong 23:10. Đưa ra quyết định và lý do.
9. Ở lần diễn tập độc lập, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Những điều kiện nào vẫn phải xác nhận trước GO?
10. Giao dịch thử thu 20 triệu cho AR-01 làm thay đổi BP-A, BP-B và bank ra sao? Vì sao phải loại khỏi snapshot 20:00?
11. OFF-09 phát sinh lúc 21:55 cần được ghi nhận và nhập lại thế nào?
12. Ai ký đối chiếu công nợ/sổ cái, lượng/giá trị tồn, thời gian/khả năng phục hồi và quyết định cuối?

### Gợi ý tự đối chiếu

1. Do chuẩn hóa A-09/B-09 thành khóa 09, AR-01 và AR-02 có thể bị gán sai business partner, dẫn đến sai tuổi nợ, đối chiếu và thu hồi nợ.
2. BP-A: 50 − 80 = **−30 triệu**; BP-B: 80 − 50 = **+30 triệu**.
3. Tổng 130 và trial balance cân chỉ chứng minh tổng giá trị, không chứng minh đúng partner, document và due date. Khoản quá hạn bị gán sai khách hàng.
4. Finance/AR Process Owner sở hữu rủi ro và xác nhận công nợ; Data Migration Lead thực hiện sửa mapping; Finance reviewer xác nhận đối chiếu; Steering Committee/authorized authority quyết định GO/NO-GO.
5. R1 run log, hai dòng sai, source/target keys, variance, reconciliation report, defect reference, mapping version, reset/reversal evidence và decision log.
6. R2 phải đúng một dòng cho mỗi source key; BP-A 80, BP-B 50; đối chiếu partner/document/due date/account; không duplicate/missing; Finance ký; các domain khác cũng phải sẵn sàng.
7. 45 + 15 + 15 = **75 phút**; 00:00 − 75 phút = **22:45**.
8. **NO-GO/POSTPONE** và bắt đầu khôi phục trước hoặc tại 22:45. Không chờ 23:10 vì không còn đủ cửa sổ restore, verify và buffer.
9. Số dư, access/SoD, endpoint/connectivity, interface/queue, recovery window, staffing, Finance/Warehouse/Operations/process owner sign-offs.
10. BP-A còn **60 triệu**, BP-B còn **50 triệu**, bank tăng lên **60 triệu**. Đây là giao dịch thử sau R2, không thuộc snapshot nguồn lúc 20:00.
11. Ghi OFF-09 vào offline register, loại khỏi snapshot 20:00, chọn một system of record sau reopen, tra cứu chưa ghi, nhập đúng một lần, lưu document ID và reconciliation.
12. Trưởng tài chính ký công nợ/sổ cái; trưởng kho ký lượng/giá trị; trưởng vận hành xác nhận thời gian/khả năng phục hồi; ban chỉ đạo ký quyết định cuối.

## 30. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Risk statement mơ hồ | Không thể đánh giá hoặc giám sát | Dùng nguyên nhân–sự kiện–hậu quả |
| Không có risk owner | Rủi ro không được theo dõi | Chỉ định owner trước khi trình |
| Action owner tự phê duyệt | Thiếu độc lập | Tách người làm và người chấp nhận |
| Không kiểm tra authority | Chữ ký không hợp lệ | Tra approval matrix/delegation |
| Không có expiry | Ngoại lệ tồn tại vô thời hạn | Đặt expiry và review trigger |
| Tính kế hoạch là kiểm soát đã hoạt động | Residual rating bị đánh giá thấp | Chỉ ghi nhận control có evidence |
| Dùng tổng GL cân thay kiểm tra chi tiết | Sai khoản mở không được phát hiện | Reconcile key, partner, document và due date |
| Đổi defect thành risk acceptance | Che lỗi đã xảy ra | Giữ defect và xử lý hard gate |
| GO with Conditions cho mọi loại lỗi | Đưa rủi ro không thể chấp nhận vào production | Phân biệt hard gate và residual risk được phép |
| Chờ kết quả thử đến khi quá deadline rollback | Không còn khả năng phục hồi an toàn | Tính latest rollback start trước |
| Nhập offline transaction ở cả hai hệ thống | Duplicate posting | Chọn một system of record và đối chiếu |
| Không lưu lý do hoãn | Không thể audit quyết định | Decision log có timestamp/evidence/authority |
| Sửa record đã ký mà không version | Mất tính toàn vẹn hồ sơ | Amendment/version history |

## 31. Checklist nghiệm thu hồ sơ risk acceptance và go-live

- [ ] Mỗi risk có ID và mô tả nguyên nhân–sự kiện–hậu quả.
- [ ] Issue/defect đã xảy ra được phân biệt với risk chưa xảy ra.
- [ ] Inherent và residual risk được đánh giá riêng.
- [ ] Kiểm soát hiện có có owner, tần suất và evidence.
- [ ] Risk owner và action owner được chỉ định.
- [ ] Acceptance authority đúng approval matrix và hạn mức.
- [ ] Hard gate được xác định và không bị waiver thông thường vượt qua.
- [ ] Risk acceptance có scope, conditions, expiry và review trigger.
- [ ] Compensating control có tiêu chí, người thực hiện, reviewer và evidence.
- [ ] Decision rationale nêu lựa chọn và lý do.
- [ ] Chữ ký gắn với đúng version, timestamp và delegation.
- [ ] Risk register liên kết defect, reconciliation, cutover và go-live decision.
- [ ] Risk Pending/Rejected/Expired không bị hiển thị thành Accepted.
- [ ] R1 mapping sai được lưu log, không chấp nhận để go-live.
- [ ] R2 được xác minh theo partner, document, due date và account.
- [ ] Trial balance 350/350 không thay thế kiểm tra chi tiết khoản mở.
- [ ] FA-01 gross 120, depreciation 30, NBV 90 không bị double count.
- [ ] Deadline rollback 22:45 được dùng trong quyết định ở 22:10.
- [ ] Lần diễn tập độc lập có run ID và evidence riêng.
- [ ] OFF-09 được nhập đúng một lần sau reopen và không cộng vào snapshot 20:00.
- [ ] Finance, Warehouse, Operations và process owner ký đúng phần.
- [ ] Ban chỉ đạo lưu quyết định GO/HOLD/NO-GO và rationale.
- [ ] Risk monitoring, expiry, escalation và closure owner được bàn giao sau go-live.

**Điểm cốt lõi:** Chấp nhận rủi ro là một quyết định có giới hạn, bằng chứng và thẩm quyền. Risk Owner theo dõi; Action Owner xử lý; domain owner xác nhận chuyên môn; Acceptance Authority chấp nhận phần residual risk trong hạn mức; Steering/authorized authority quyết định go-live. Trong CD-09, R1 sai mapping không được chấp nhận dù tổng AR và GL cân; R2 dự kiến xác minh lúc 23:10 vượt mốc rollback cuối 22:45 nên quyết định đúng là hoãn và khôi phục. Mọi giao dịch offline như OFF-09 phải được theo dõi và nhập đúng một lần vào hệ thống được chọn sau khi mở lại.
