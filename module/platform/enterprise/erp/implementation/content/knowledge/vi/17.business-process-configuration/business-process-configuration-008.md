# Luồng phê duyệt và kiểm soát giao dịch vượt ngưỡng

## 1. Vì sao ERP cần phê duyệt theo ngưỡng?

Trong doanh nghiệp, không phải mọi giao dịch đều có cùng mức rủi ro. Một yêu cầu mua vật tư nhỏ có thể được trưởng bộ phận duyệt; một hợp đồng lớn, khoản thanh toán bất thường hoặc bút toán điều chỉnh giá trị cao cần cấp quản lý cao hơn, đôi khi cần nhiều người phê duyệt độc lập. Nếu ERP không kiểm soát theo ngưỡng, tổ chức có thể để một người tự tạo và duyệt giao dịch lớn, chia nhỏ giao dịch để né hạn mức, hoặc cho phép giao dịch tiếp tục sau khi dữ liệu thay đổi mà không được duyệt lại.

Trong module **ERP_IMPLEMENTATION**, cấu hình workflow và kiểm soát giao dịch là phần kết nối giữa thiết kế quy trình, phân quyền, kiểm soát nội bộ, tích hợp, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. Mục tiêu là biến chính sách phê duyệt thành quy tắc hệ thống có thể kiểm tra, truy vết và vận hành nhất quán.

Sau bài học, người học có thể:

1. Phân biệt ngưỡng phê duyệt, hạn mức ngân sách, hạn mức giao dịch và quyền ghi sổ.
2. Thiết kế ma trận thẩm quyền theo loại giao dịch, pháp nhân, đơn vị, giá trị, rủi ro và ngoại lệ.
3. Cấu hình workflow nhiều cấp, tuần tự hoặc song song, có phân quyền và phân tách nhiệm vụ (SoD).
4. Xử lý đúng trường hợp giao dịch bị sửa, vượt ngưỡng, chia nhỏ, gửi lại, thay người duyệt hoặc quá hạn.
5. Thiết kế audit trail, kiểm soát thay đổi cấu hình, giám sát và quy trình xử lý ngoại lệ.
6. Xây dựng SIT/UAT, tiêu chí nghiệm thu và kế hoạch vận hành sau go-live.

**Đầu ra cần có** là ma trận thẩm quyền được phê duyệt, quy tắc xác định giá trị giao dịch, sơ đồ workflow, ma trận role–permission–SoD, danh sách ngoại lệ, bằng chứng kiểm thử và báo cáo theo dõi. Không thể chỉ cấu hình một trường “approval limit” rồi coi kiểm soát đã hoàn thành; cần chứng minh toàn bộ hành trình từ tạo giao dịch đến post, thanh toán hoặc đóng chứng từ.

> Các tên tổ chức, hạn mức, số tiền và tình huống trong bài là **giả định để học tập**. Doanh nghiệp phải phê duyệt ma trận thẩm quyền theo quy chế thực tế, pháp nhân, ngân sách, ngành nghề và yêu cầu pháp lý của mình.

## 2. Phân biệt các loại ngưỡng và quyền

Một giao dịch có thể chịu nhiều kiểm soát đồng thời. Không nên dùng một con số làm thay cho mọi khái niệm.

| Khái niệm | Câu hỏi | Ví dụ |
|---|---|---|
| **Approval threshold** | Giá trị hoặc điều kiện nào làm phát sinh cấp duyệt? | PO trên 200 triệu VND cần giám đốc chức năng duyệt. |
| **Delegation of authority (DoA)** | Ai được quyền phê duyệt loại giao dịch nào, trong giới hạn nào? | Trưởng phòng duyệt đến 100 triệu VND. |
| **Budget availability/control** | Giao dịch có nằm trong ngân sách được cấp và còn số dư không? | Yêu cầu mua 80 triệu nhưng ngân sách còn 50 triệu. |
| **Transaction limit** | Một người/đơn vị được tạo hoặc thực hiện giao dịch đến mức nào? | Người lập yêu cầu không được tự phát hành PO vượt 50 triệu. |
| **Posting authority** | Ai được ghi sổ, post, đảo hoặc mở kỳ? | Kế toán nhập journal, người khác duyệt trước khi post. |
| **Payment release limit** | Ai được giải ngân và theo hạn mức nào? | Hai người cùng duyệt lệnh thanh toán lớn. |
| **Risk-based condition** | Giao dịch có yếu tố nào làm tăng mức kiểm soát dù giá trị nhỏ? | NCC mới, tài khoản ngân hàng vừa thay đổi, giao dịch khẩn cấp. |

Một giao dịch dưới ngưỡng vẫn có thể cần duyệt nếu rủi ro cao, ví dụ thay đổi tài khoản nhận tiền của nhà cung cấp. Ngược lại, giao dịch lớn có thể đã được duyệt trong hợp đồng/ngân sách nhưng vẫn cần bước kiểm tra chứng từ và thanh toán.

### 2.1. Ngưỡng theo giá trị và điều kiện phi tài chính

Điều kiện kích hoạt workflow có thể là:

- Giá trị tiền trước thuế, sau thuế, tổng cam kết hoặc giá trị từng kỳ.
- Giá trị tích lũy theo nhà cung cấp, hợp đồng, dự án hoặc đơn vị.
- Loại giao dịch, tài khoản GL, cost center, profit center, pháp nhân.
- Nhà cung cấp mới, khách hàng rủi ro, thay đổi thông tin ngân hàng.
- Giao dịch ngoài ngân sách, vượt ngân sách, mua khẩn cấp hoặc giao dịch liên công ty.
- Tỷ lệ chiết khấu, mức điều chỉnh giá, tỷ lệ hao hụt hoặc mức điều chỉnh tồn.
- Kỳ kế toán đã khóa, bút toán thủ công, giao dịch hồi tố hoặc sửa dữ liệu nhạy cảm.

### 2.2. Hạn mức không phải ngân sách

DoA trả lời **ai được duyệt**; budget control trả lời **có ngân sách hay không**. Một người có quyền duyệt PO 300 triệu nhưng ngân sách còn 100 triệu vẫn không có nghĩa hệ thống được phép tự động duyệt PO 250 triệu. Cần định nghĩa chính sách: chặn, chuyển cấp duyệt bổ sung, xin điều chỉnh ngân sách hoặc cho phép ngoại lệ có thẩm quyền.

### 2.3. Giá trị dùng để so ngưỡng

Phải ghi rõ giá trị so sánh là:

- Giá trị trước thuế hay gồm thuế.
- Giá trị đơn hàng hay giá trị cam kết cả hợp đồng.
- Giá trị một dòng hay tổng header.
- Giá trị nguyên tệ hay quy đổi về đồng tiền chức năng.
- Giá trị ban đầu hay tổng giá trị sau amendment/change order.
- Giá trị một giao dịch hay giá trị cộng dồn trong khoảng thời gian.

Không để mỗi phân hệ tự chọn một cách tính. Nếu PO so ngưỡng theo giá trị chưa thuế nhưng payment so theo số tiền thực trả gồm phí, đó có thể là chính sách đúng, nhưng phải ghi rõ và được phê duyệt.

## 3. Nguyên tắc thiết kế ma trận thẩm quyền

### 3.1. Các chiều của ma trận

Ma trận DoA nên xét tối thiểu:

1. **Legal entity:** pháp nhân chịu giao dịch.
2. **Transaction type:** PR, PO, hợp đồng, invoice, payment, journal, inventory adjustment…
3. **Organization:** BU, cost center, profit center, plant, sales/purchasing organization.
4. **Value basis:** giá trị tính ngưỡng, đồng tiền, thuế và tỷ giá.
5. **Risk/condition:** ngân sách, NCC mới, giao dịch khẩn cấp, thay đổi dữ liệu nhạy cảm.
6. **Approver role:** chức danh/vai trò, hạn mức và phạm vi ủy quyền.
7. **Effective date:** ngày bắt đầu/kết thúc hiệu lực.
8. **Escalation/substitution:** người thay thế, vắng mặt và quá hạn.

### 3.2. Ví dụ ma trận DoA giả định

| Loại giao dịch | Giá trị trước thuế | Cấp duyệt minh họa | Điều kiện bổ sung |
|---|---:|---|---|
| PR/PO | Đến 50 triệu VND | Trưởng bộ phận | Trong ngân sách, NCC đã được duyệt |
| PR/PO | Trên 50 đến 200 triệu | Trưởng bộ phận + Giám đốc chức năng | Hai vai trò độc lập |
| PR/PO | Trên 200 đến 500 triệu | Giám đốc chức năng + CFO | Kiểm tra ngân sách và hợp đồng |
| PR/PO | Trên 500 triệu | CFO + CEO/ủy ban được ủy quyền | Có hồ sơ lựa chọn NCC và phê duyệt đầu tư nếu liên quan |
| Thanh toán | Đến 100 triệu | Một người duyệt thanh toán được ủy quyền | Người tạo lệnh không được tự duyệt |
| Thanh toán | Trên 100 triệu | Hai người duyệt độc lập | Một trong hai có thể là cấp tài chính theo DoA |
| Journal thủ công | Trên 100 triệu | Kế toán trưởng hoặc người được ủy quyền | Người lập khác người duyệt; kiểm tra kỳ và chứng từ |
| Điều chỉnh tồn kho | Trên 20 triệu giá trị | Quản lý kho + kế toán kiểm soát | Điều tra nguyên nhân và kiểm kê |

Các mức tiền và cấp duyệt là **ví dụ**, không phải khuyến nghị hạn mức cho mọi doanh nghiệp. DoA thực tế cần quy định các khoảng không chồng lấn hoặc cách xử lý ranh giới rõ ràng, ví dụ giao dịch đúng 50 triệu thuộc cấp nào.

### 3.3. Tránh khoảng trống và chồng lấn

Nếu một ma trận có các dòng “dưới 100 triệu” và “từ 100 triệu trở lên”, phải xác định 100 triệu thuộc đúng một nhánh. Cần xử lý cả:

- Giá trị bằng đúng ngưỡng.
- Giá trị âm, bằng 0 hoặc credit note.
- Nhiều loại tiền tệ.
- Thiếu tỷ giá hoặc tiền tệ không được phép.
- Giao dịch sửa đổi sau phê duyệt.
- Nhiều điều kiện đồng thời kích hoạt.

Nếu hai quy tắc cùng khớp, hệ thống phải biết cách kết hợp: lấy cấp cao nhất, yêu cầu cả hai nhóm duyệt, hoặc áp dụng workflow riêng. Không dựa vào thứ tự dòng trong bảng cấu hình nếu thứ tự đó không được tài liệu hóa.

## 4. Xác định giá trị giao dịch để kích hoạt workflow

### 4.1. Giá trị header và giá trị line

Giả sử PO có ba dòng: 80 triệu, 70 triệu và 60 triệu VND. Nếu DoA xét tổng PO thì giá trị là 210 triệu và cần cấp duyệt tương ứng. Nếu chỉ xét từng dòng, mỗi dòng dưới 100 triệu có thể lọt qua. Do đó cần xác định rõ:

- Ngưỡng áp dụng cho từng dòng hay toàn chứng từ.
- Có cộng phí vận chuyển, bảo hiểm, thuế và phụ phí không.
- Hợp đồng khung và PO release được tính riêng hay cộng dồn cam kết.
- Amendment có cộng với giá trị đã duyệt trước đó hay thay thế giá trị cũ.

### 4.2. Giao dịch nhiều đồng tiền

Nếu DoA quy định ngưỡng bằng VND nhưng PO lập bằng USD, hệ thống phải quy đổi theo rate type, ngày và nguồn đã được phê duyệt. Cần lưu số tiền gốc, đồng tiền, tỷ giá, ngày áp dụng, số tiền quy đổi và phiên bản quy tắc. Không so ngưỡng bằng tỷ giá hiện tại nếu chính sách yêu cầu tỷ giá ngày chứng từ hoặc ngày phê duyệt.

### 4.3. Giá trị tích lũy và chống chia nhỏ giao dịch

Một rủi ro thường gặp là chia một nhu cầu mua lớn thành nhiều PO nhỏ để mỗi PO nằm dưới hạn mức. Có thể cần kiểm soát tích lũy theo:

- Cùng nhà cung cấp, hợp đồng, dự án hoặc yêu cầu mua.
- Cùng cost center/BU/pháp nhân trong một khoảng thời gian.
- Các giao dịch cùng loại hàng/dịch vụ hoặc cùng mục đích.
- Tổng giá trị cam kết đã duyệt và giá trị phát sinh mới.

Ví dụ ba PO 45 triệu, 40 triệu và 35 triệu cho cùng một dự án trong ngày có tổng 120 triệu. Nếu chính sách quy định phải cộng dồn theo dự án, workflow phải kích hoạt cấp cao hơn hoặc cảnh báo để rà soát. Hệ thống không thể tự suy luận mọi giao dịch liên quan chỉ từ nội dung mô tả; cần khóa nhóm, project ID, contract ID hoặc tiêu chí ghép được phê duyệt.

### 4.4. Sửa đổi sau phê duyệt

Nếu PO 180 triệu đã được duyệt, sau đó người dùng thêm dòng 40 triệu, tổng mới thành 220 triệu. Hệ thống phải tính lại ngưỡng và yêu cầu phê duyệt bổ sung theo chính sách. Nếu chỉ sửa ngày giao hàng hoặc ghi chú không ảnh hưởng rủi ro/giá trị, có thể không cần chạy lại toàn bộ workflow; phải có danh sách trường nhạy cảm và mức tác động rõ.

## 5. Thiết kế các kiểu workflow phê duyệt

### 5.1. Phê duyệt tuần tự

Các cấp duyệt được gọi lần lượt. Ví dụ: trưởng bộ phận → giám đốc chức năng → CFO. Người ở bước sau chỉ nhận nhiệm vụ khi bước trước đã duyệt.

**Phù hợp khi:** cần phân cấp rõ, mỗi cấp xem kết quả cấp trước và quyết định cuối phụ thuộc tuần tự.

**Kiểm soát:** không cho phép bỏ qua bước; từ chối ở bất kỳ bước nào phải trả về trạng thái rõ; thay đổi giá trị giữa các bước phải đánh giá lại tuyến duyệt.

~~~mermaid
flowchart TD
    A["Người lập tạo giao dịch"] --> B["Kiểm tra dữ liệu và ngưỡng"]
    B --> C["Trưởng bộ phận duyệt"]
    C -->|Đồng ý| D["Giám đốc chức năng duyệt"]
    C -->|Từ chối| X["Từ chối / trả lại"]
    D -->|Đồng ý| E["CFO duyệt"]
    D -->|Từ chối| X
    E -->|Đồng ý| F["Đủ phê duyệt"]
    E -->|Từ chối| X
    F --> G["Cho phép phát hành / post theo quyền"]
~~~

### 5.2. Phê duyệt song song

Một số giao dịch cần nhiều góc kiểm soát cùng lúc, ví dụ mua thiết bị cần chủ ngân sách, CNTT và bộ phận an toàn đánh giá. Các vai trò có thể duyệt song song; workflow chỉ hoàn tất khi đủ điều kiện.

**Phù hợp khi:** các nhóm kiểm tra độc lập, không cần chờ nhau và cùng chịu trách nhiệm cho một phần rủi ro.

**Kiểm soát:** quy định rõ cần tất cả hay một tỷ lệ người duyệt; xử lý ý kiến trái ngược; ai có quyền từ chối cuối cùng; không coi một người duyệt nhiều vai trò là đã đủ số lượng phê duyệt độc lập.

### 5.3. Phê duyệt theo điều kiện

Workflow chỉ thêm bước khi điều kiện khớp:

- Ngoài ngân sách → thêm CFO hoặc chủ ngân sách cấp cao.
- Nhà cung cấp mới → thêm kiểm tra master data/procurement compliance.
- Giá trị lớn → thêm cấp lãnh đạo.
- Tài khoản ngân hàng thay đổi gần ngày thanh toán → kiểm tra độc lập.
- Journal ảnh hưởng tài khoản nhạy cảm → kế toán trưởng duyệt.
- Giao dịch liên công ty → thêm xác nhận pháp nhân đối tác hoặc group finance.

Điều kiện phải dựa trên trường dữ liệu được quản lý và có quy tắc rõ. Tránh dùng chuỗi mô tả tự do như “khẩn cấp” làm điều kiện duy nhất nếu không có mã lý do và phê duyệt.

### 5.4. Phê duyệt theo hạn mức và người thay thế

Một cấp quản lý có thể ủy quyền trong thời gian nghỉ. Cấu hình cần xác định:

- Người ủy quyền và người nhận ủy quyền.
- Phạm vi pháp nhân, loại giao dịch và hạn mức.
- Ngày bắt đầu/kết thúc.
- Có được ủy quyền tiếp hay không.
- Các giao dịch bị cấm ủy quyền, ví dụ thay đổi quyền hoặc duyệt giao dịch của chính mình.
- Audit trail và cách xử lý giao dịch đang chờ khi hết hạn ủy quyền.

Không dùng một tài khoản chung cho cả phòng ban để tránh tắc workflow. Phê duyệt phải gắn với danh tính cá nhân và quyền được cấp.

### 5.5. Quy tắc “một người” và “hai người”

Với giao dịch rủi ro cao, có thể yêu cầu hai người duyệt độc lập (dual control). Hệ thống phải kiểm tra hai danh tính khác nhau và ngăn cùng một người phê duyệt qua hai vai trò hoặc hai phiên đăng nhập. Nếu chính sách cho phép một vai trò cấp cao thay thế hai cấp thấp, phải quy định rõ quyền override và audit.

## 6. Phân tách nhiệm vụ (SoD) và quyền hạn

### 6.1. Các bước nghiệp vụ nhạy cảm

Trong một quy trình mua hàng–thanh toán, các quyền có thể gồm:

1. Tạo yêu cầu mua (PR).
2. Duyệt PR/ngân sách.
3. Tạo hoặc sửa nhà cung cấp.
4. Phát hành PO.
5. Xác nhận nhận hàng (GR).
6. Nhập và ghi nhận hóa đơn AP.
7. Tạo lệnh thanh toán.
8. Duyệt/release thanh toán.
9. Đối chiếu ngân hàng.

Nếu một người có thể thực hiện tất cả các bước, nguy cơ gian lận hoặc sai sót không được phát hiện tăng cao. SoD xác định những tổ hợp quyền cần tách hoặc có kiểm soát bù trừ.

### 6.2. Ma trận SoD minh họa

| Tổ hợp quyền | Rủi ro | Kiểm soát đề xuất |
|---|---|---|
| Tạo NCC + sửa tài khoản ngân hàng + duyệt thanh toán | Chuyển tiền tới tài khoản trái phép | Tách master data, payment maker và payment approver; xác minh thay đổi độc lập |
| Tạo PO + duyệt PO vượt hạn mức | Tự cam kết chi tiêu | Người tạo không được duyệt cùng giao dịch |
| Nhận hàng + duyệt hóa đơn không cần đối chiếu | Xác nhận khống hoặc nhận sai | Tách kho và AP; matching PO–GR–invoice |
| Nhập journal + duyệt/post journal | Tự tạo và ghi sổ điều chỉnh | Maker-checker, giới hạn tài khoản nhạy cảm |
| Sửa tồn + duyệt điều chỉnh tồn | Che giấu thất thoát | Tách người đếm, người nhập điều chỉnh và người duyệt |
| Tạo user/role + tự cấp quyền cho mình | Leo thang đặc quyền | Tách IAM admin, approver và audit |
| Mở kỳ + post bút toán hồi tố | Thay đổi số liệu kỳ đã khóa | Phê duyệt mở kỳ độc lập và báo cáo tác động |

Ma trận phải được tùy chỉnh theo quy mô và rủi ro. Không phải mọi xung đột đều có thể loại bỏ; nếu cần quyền kết hợp, phải có kiểm soát bù trừ như báo cáo ngoại lệ hàng ngày và người độc lập rà soát.

### 6.3. Phân biệt quyền tạo, quyền duyệt và quyền thực thi

- **Create/submit:** tạo và gửi giao dịch vào workflow.
- **Approve/reject:** quyết định chấp thuận hoặc từ chối.
- **Release/post/execute:** phát hành PO, ghi sổ, giải ngân hoặc thực hiện giao dịch.
- **Maintain master/config:** sửa danh mục, ngưỡng, workflow hoặc dữ liệu nhạy cảm.
- **Review/audit:** xem lịch sử và báo cáo kiểm soát.

Một người được quyền duyệt không tự động có quyền post hoặc giải ngân. Ngược lại, người có quyền post kỹ thuật không được bỏ qua workflow nghiệp vụ.

### 6.4. Kiểm soát quyền theo pháp nhân và tổ chức

Role nên giới hạn theo legal entity, BU, cost center, plant, warehouse, sales/purchasing organization và loại giao dịch. Người quản lý BU có thể xem số liệu BU trên nhiều pháp nhân, nhưng quyền tạo chứng từ vẫn phải thuộc pháp nhân hợp đồng. Shared services có thể được giao quyền xử lý cho nhiều pháp nhân nhưng cần phạm vi, thời hạn, audit và SoD riêng.

## 7. Vòng đời giao dịch và trạng thái workflow

### 7.1. Các trạng thái điển hình

~~~text
Draft
  → Submitted
  → Pending validation
  → Pending approval
  → Approved
  → Released / Posted / Executed
  → Closed

Nhánh khác:
  Returned for correction
  Rejected
  Cancelled
  On hold
  Expired
  Recalled
  Superseded by amendment
~~~

Tên trạng thái phụ thuộc ERP. Cần mô tả điều kiện vào/ra, ai được chuyển, hành động hệ thống và ảnh hưởng tới tồn, công nợ, ngân sách, GL hoặc tích hợp.

### 7.2. Approval không phải Posting

Một PO được duyệt có thể vẫn chưa phát hành cho nhà cung cấp; một journal được duyệt có thể vẫn chưa post; một payment batch được duyệt có thể vẫn chờ ngân hàng xác nhận. Tách các trạng thái giúp người dùng biết giao dịch đang ở bước nào và tránh hiểu “approved” là đã thực hiện.

### 7.3. Kiểm tra lại điều kiện ngay trước khi thực thi

Sau khi phê duyệt, dữ liệu có thể thay đổi: nhà cung cấp bị khóa, ngân sách hết, kỳ kế toán đóng, tài khoản ngân hàng bị thay hoặc giao dịch bị hủy. Trước bước release/post/payment, hệ thống nên kiểm tra lại các điều kiện thiết yếu. Nếu điều kiện không còn hợp lệ, đưa giao dịch về trạng thái hold/reapproval theo chính sách; không thực thi dựa trên phê duyệt đã mất hiệu lực.

### 7.4. Trả lại, từ chối, hủy và thu hồi

- **Return:** yêu cầu người lập bổ sung/sửa thông tin; giữ lý do và lịch sử.
- **Reject:** từ chối giao dịch; phải có lý do và quyền từ chối.
- **Cancel:** hủy giao dịch theo quy tắc; kiểm tra đã tạo chứng từ tiếp theo chưa.
- **Recall:** người lập xin rút giao dịch khi chưa đến bước không thể đảo.
- **Reopen/reapprove:** chỉ khi được phép và có lý do, version mới, kiểm soát tác động.

Không xóa giao dịch đã được phê duyệt để làm mất dấu vết. Nếu đã post hoặc phát hành, phải dùng chứng từ đảo/điều chỉnh theo quy trình kế toán/nghiệp vụ.

## 8. Xử lý thay đổi sau phê duyệt

### 8.1. Xác định trường nhạy cảm

Phải phân loại trường thay đổi theo tác động:

| Nhóm trường | Ví dụ | Hành vi workflow có thể cần |
|---|---|---|
| Giá trị/điều kiện tài chính | Số lượng, đơn giá, chiết khấu, thuế, tiền tệ | Tính lại ngưỡng, yêu cầu duyệt lại |
| Đối tác/thanh toán | Nhà cung cấp, người thụ hưởng, tài khoản ngân hàng | Dừng, xác minh độc lập, duyệt lại |
| Phạm vi tổ chức | Legal entity, cost center, project, warehouse | Tính lại quyền, ngân sách và approver |
| Điều kiện giao hàng | Địa điểm, thời hạn, điều khoản giao nhận | Đánh giá tác động chi phí/rủi ro |
| Mô tả/hồ sơ | Ghi chú, tệp đính kèm, diễn giải | Có thể chỉ cần lưu lịch sử, tùy chính sách |
| Tài khoản/định khoản | GL account, tax code, posting date | Duyệt lại theo mức nhạy cảm |

### 8.2. Ví dụ thay đổi giá trị PO

PO ban đầu 180 triệu VND thuộc cấp duyệt giám đốc chức năng. Sau phê duyệt, người dùng tăng số lượng làm tổng thành 230 triệu VND, vượt ngưỡng 200 triệu. ERP phải:

1. Lưu phiên bản PO đã duyệt 180 triệu.
2. Ghi nhận thay đổi và người thực hiện.
3. Tính lại giá trị theo cùng cơ sở đã định nghĩa.
4. Chuyển trạng thái sang chờ phê duyệt cấp mới hoặc bổ sung.
5. Không cho phát hành thay đổi vượt quyền trước khi đủ phê duyệt.
6. Lưu quyết định mới và liên kết hai phiên bản.

Nếu chỉ thay địa chỉ giao hàng mà không ảnh hưởng ngưỡng hoặc rủi ro, chính sách có thể cho phép workflow rút gọn; cần có bảng phân loại trường và test chứng minh.

### 8.3. Không cho phép sửa ngầm sau khi duyệt

Các thay đổi qua API, import file, mobile app hoặc màn hình quản trị đều phải đi qua cùng kiểm soát. Không để một interface tích hợp cập nhật số tiền sau phê duyệt mà không kích hoạt reapproval. Kiểm thử cả đường nhập liệu chính và các kênh tích hợp.
## 9. Áp dụng workflow theo từng quy trình ERP

Một ma trận thẩm quyền chung cần được triển khai thành các quy tắc cụ thể cho từng phân hệ. Giá trị và rủi ro của PO, hóa đơn, thanh toán, journal và điều chỉnh tồn không giống nhau.

### 9.1. Mua hàng: PR → PO → GR → AP

**Điểm kiểm soát:**

1. PR: nhu cầu, ngân sách, cost center/project, người yêu cầu.
2. PO: nhà cung cấp, báo giá, giá trị cam kết, hợp đồng và điều khoản.
3. GR: số lượng/chất lượng thực nhận, người xác nhận và sai lệch.
4. AP invoice: matching PO–GR–invoice, thuế, kỳ và tài khoản.
5. Payment: hạn mức giải ngân, tài khoản thụ hưởng và maker-checker.

Ngưỡng PR/PO nên dựa trên giá trị cam kết theo chính sách; không chờ đến hóa đơn mới kiểm soát chi tiêu. GR thường được kiểm soát theo số lượng, giá trị chênh lệch, hàng nhạy cảm và phân quyền kho hơn là chỉ theo giá trị hóa đơn.

Ví dụ: PO có giá trị 240 triệu VND, trong đó 200 triệu nằm trong hợp đồng khung đã duyệt. Nếu DoA quy định PO release vẫn cần duyệt theo giá trị tổng, hệ thống phải áp dụng ngưỡng 240 triệu; không tự trừ hợp đồng khung trừ khi chính sách nêu rõ cách tính phần cam kết còn lại.

### 9.2. Thanh toán nhà cung cấp

Thanh toán có rủi ro cao vì trực tiếp chuyển tiền. Cần tách:

- Người tạo payment proposal/batch.
- Người rà soát hóa đơn, hạn thanh toán và tài khoản ngân hàng.
- Người duyệt lệnh theo hạn mức.
- Người release trên ngân hàng hoặc cổng thanh toán.
- Người đối chiếu sao kê và xử lý giao dịch thất bại.

Thay đổi tài khoản ngân hàng nhà cung cấp phải có xác minh độc lập qua kênh đã đăng ký, thời gian chờ nếu chính sách yêu cầu, audit trail và kiểm soát thanh toán đầu tiên sau thay đổi. Không coi việc người dùng có quyền sửa master data là đủ căn cứ để thanh toán.

### 9.3. Bán hàng: giá, chiết khấu và tín dụng

Các điều kiện có thể kích hoạt duyệt:

- Chiết khấu vượt mức chuẩn hoặc biên lợi nhuận dưới ngưỡng.
- Đơn vượt hạn mức tín dụng hoặc khách hàng quá hạn.
- Bán dưới giá sàn hoặc thay đổi điều khoản thanh toán.
- Miễn phí vận chuyển, hoàn tiền hoặc credit note giá trị lớn.
- Đơn bán liên pháp nhân hoặc xuất từ kho pháp nhân khác.

Không chỉ dùng tổng giá trị đơn. Một đơn nhỏ nhưng chiết khấu 80% hoặc khách hàng bị khóa tín dụng có thể cần kiểm soát cao hơn.

### 9.4. Điều chỉnh tồn kho và giá trị hàng

Điều chỉnh tăng/giảm tồn cần xem xét:

- Số lượng, giá trị, SKU, lô/serial và kho.
- Nguyên nhân: kiểm kê, hư hỏng, mất mát, hết hạn, sai mapping.
- Tài khoản ảnh hưởng và kỳ ghi sổ.
- Người đếm, người nhập điều chỉnh, người duyệt.
- Tần suất điều chỉnh của cùng người/kho/SKU.

Ngưỡng có thể dựa trên giá trị hoặc tỷ lệ so với tồn hiện có. Một điều chỉnh nhỏ lặp lại nhiều lần có thể là tín hiệu rủi ro; cần báo cáo tích lũy thay vì chỉ xét từng phiếu.

### 9.5. Journal thủ công và điều chỉnh cuối kỳ

Journal có thể ảnh hưởng trực tiếp báo cáo tài chính. Workflow cần xét:

- Giá trị tuyệt đối và loại tài khoản.
- Journal thủ công hay tự động từ phân hệ.
- Bút toán hồi tố, tài khoản nhạy cảm, bút toán cuối kỳ.
- Người lập, người duyệt, người post và người mở kỳ.
- Chứng từ hỗ trợ, mô tả, pháp nhân, kỳ và dimension bắt buộc.

Không nên bắt mọi bút toán tự động từ hệ thống đi qua workflow thủ công giống journal do người dùng nhập. Tuy nhiên, cần kiểm soát nguồn tạo, cấu hình mapping và tổng hợp bút toán tự động.

### 9.6. Master data và thay đổi cấu hình

Các đối tượng như nhà cung cấp, tài khoản ngân hàng, khách hàng, bảng giá, COA, tài khoản thuế, ngưỡng DoA và workflow cần kiểm soát riêng. Thay đổi cấu hình phê duyệt có thể ảnh hưởng hàng nghìn giao dịch, do đó cần change request, người duyệt độc lập, kiểm thử và ngày hiệu lực.

## 10. Ngoại lệ, escalation và xử lý khi không có người duyệt

### 10.1. Ma trận xử lý ngoại lệ

| Tình huống | Hành vi hệ thống | Chủ xử lý |
|---|---|---|
| Không tìm thấy approver | Hold, báo lỗi cấu hình; không tự bỏ bước | Workflow admin + owner DoA |
| Approver nghỉ/vắng mặt | Chuyển người thay thế còn hiệu lực theo delegation | Manager/HR + workflow owner |
| Approver quá hạn | Nhắc, escalation theo SLA; không tự duyệt | Approver cấp trên/PMO |
| Approver từ chối | Trả lại hoặc đóng theo lý do và quyền | Người lập/chủ quy trình |
| Giao dịch thay đổi sau duyệt | Tính lại ngưỡng, yêu cầu duyệt lại nếu cần | Người lập + approver mới |
| Ngân sách không đủ | Chặn hoặc chuyển xin điều chỉnh ngân sách | Budget owner/Finance |
| Kỳ kế toán đã khóa | Chặn post hoặc dùng quy trình mở kỳ được duyệt | Kế toán trưởng |
| Nhà cung cấp bị khóa | Dừng giao dịch/thanh toán, điều tra trạng thái | Procurement/Finance |
| Tỷ giá hoặc dữ liệu bắt buộc thiếu | Hold, yêu cầu bổ sung và audit | Finance master data |
| Workflow service lỗi | Giữ trạng thái an toàn, cảnh báo và phục hồi | IT/application support |

### 10.2. SLA và escalation

Mỗi bước có thể quy định:

- Thời hạn phản hồi theo mức độ và loại giao dịch.
- Thời điểm nhắc lần đầu, lần tiếp theo và escalation.
- Người nhận escalation và phạm vi có thể quyết định.
- Xử lý khi approver không có mặt hoặc hết quyền.
- Cách giữ giao dịch không bị treo vô thời hạn.

Ví dụ giả định: PO thông thường cần phản hồi trong 2 ngày làm việc; giao dịch khẩn cấp có SLA 4 giờ nhưng phải có mã lý do và phê duyệt khẩn cấp theo DoA. Các SLA phải được chủ quy trình duyệt và phù hợp múi giờ, ngày nghỉ của pháp nhân.

**Quá SLA không đồng nghĩa tự động được duyệt.** Có thể chuyển cấp hoặc giữ trạng thái chờ; auto-approval chỉ được dùng nếu chính sách cho phép rõ ràng, đánh giá rủi ro và có audit trail.

### 10.3. Quy trình khẩn cấp

Một số tình huống cần xử lý ngoài quy trình thường, ví dụ sự cố an toàn nhà máy hoặc gián đoạn dịch vụ trọng yếu. Quy trình khẩn cấp nên có:

1. Điều kiện kích hoạt được định nghĩa.
2. Người có quyền phê duyệt khẩn cấp và hạn mức riêng.
3. Mã lý do, tài liệu chứng minh và thời gian.
4. Phạm vi hành động được phép, không miễn trừ các kiểm soát bắt buộc.
5. Rà soát hậu kiểm bởi người độc lập trong thời hạn quy định.
6. Báo cáo tất cả giao dịch dùng đường khẩn cấp.

Không tạo tài khoản quản trị chung hoặc nút bypass approval không kiểm soát để giải quyết tắc nghẽn.

## 11. Audit trail và khả năng chứng minh kiểm soát

### 11.1. Thông tin phải được lưu

Mỗi lần workflow chuyển trạng thái cần ghi:

- Transaction ID, document version và legal entity.
- Người tạo, người gửi, người duyệt, vai trò và phạm vi quyền tại thời điểm hành động.
- Thời điểm, múi giờ, trạng thái trước/sau và hành động.
- Giá trị dùng để xác định ngưỡng, currency, rate ID nếu có.
- Quy tắc DoA/workflow version đã áp dụng.
- Lý do duyệt, từ chối, trả lại, override hoặc thay thế người duyệt.
- Các trường thay đổi trước/sau và ai thay đổi.
- Bằng chứng đính kèm, liên kết hợp đồng/báo giá/biên bản.
- Người thực hiện release/post/payment và ID giao dịch tiếp theo.

### 11.2. Audit trail không chỉ là lịch sử trạng thái

Một log chỉ ghi “Approved by Manager” chưa đủ. Cần chứng minh:

- Manager đó có quyền với pháp nhân/loại giao dịch tại thời điểm duyệt.
- Giao dịch có giá trị và dữ liệu nào khi họ duyệt.
- Workflow đã yêu cầu những cấp nào và cấp nào còn thiếu.
- Có thay đổi sau phê duyệt hay không.
- Người duyệt có phải người tạo hoặc người hưởng lợi không.
- Giao dịch đã được post/release/payment bởi ai và khi nào.

### 11.3. Bảo vệ audit log

Audit log phải có quyền đọc/ghi riêng, retention theo chính sách, khả năng truy xuất và bảo vệ khỏi sửa/xóa trái phép. Người quản trị workflow không nên có khả năng xóa dấu vết phê duyệt của chính mình. Với hệ thống cloud/SaaS, cần xác nhận phạm vi log nhà cung cấp lưu, thời gian lưu, cách xuất và phí nếu có.

### 11.4. Báo cáo kiểm soát định kỳ

Các báo cáo nên có:

- Giao dịch vượt ngưỡng đang chờ duyệt và tuổi tồn.
- Giao dịch bị từ chối, trả lại, hủy và lý do.
- Giao dịch có thay đổi sau duyệt hoặc reapproval.
- Giao dịch dùng delegation, emergency path hoặc override.
- Giao dịch chia nhỏ/cộng dồn đáng ngờ theo nhà cung cấp/dự án/người tạo.
- Xung đột SoD và quyền tạm thời.
- Workflow lỗi, không tìm được approver hoặc quá SLA.
- Thay đổi DoA, role, rule và cấu hình trong kỳ.

## 12. Quản trị cấu hình DoA và workflow

### 12.1. Không để người dùng nghiệp vụ tự sửa ngưỡng production

Ngưỡng và tuyến duyệt là cấu hình kiểm soát trọng yếu. Mọi thay đổi phải có:

1. Yêu cầu thay đổi và lý do.
2. Chủ sở hữu chính sách/DoA.
3. Đánh giá tác động tới giao dịch và báo cáo.
4. Phê duyệt của đúng cấp.
5. Cấu hình ở DEV/TEST trước khi chuyển PROD.
6. SIT/UAT hoặc test hồi quy phù hợp.
7. Effective date, version, người triển khai và người xác nhận.
8. Phương án quay lui và kiểm tra giao dịch đang chờ.

### 12.2. Mẫu bảng cấu hình rule

| Rule ID | Phạm vi | Điều kiện | Tuyến duyệt | Hiệu lực |
|---|---|---|---|---|
| DOA-PO-01 | VN01, PR/PO | Tổng trước thuế ≤ 50 triệu VND | Trưởng bộ phận | 01/01/2027–31/12/2027 |
| DOA-PO-02 | VN01, PR/PO | > 50 đến 200 triệu VND | Trưởng bộ phận → Giám đốc chức năng | 01/01/2027–31/12/2027 |
| DOA-PO-03 | VN01, PR/PO | > 200 triệu VND | Giám đốc chức năng → CFO; thêm CEO nếu vượt ngưỡng cao | 01/01/2027–31/12/2027 |
| DOA-PAY-01 | VN01, Payment | ≤ 100 triệu VND | Payment approver độc lập | 01/01/2027–31/12/2027 |
| DOA-PAY-02 | VN01, Payment | > 100 triệu VND | Hai approver độc lập | 01/01/2027–31/12/2027 |
| DOA-JE-01 | VN01, Manual journal | > 100 triệu VND hoặc tài khoản nhạy cảm | Kế toán trưởng/người ủy quyền | 01/01/2027–31/12/2027 |

Đây là bảng minh họa. Cấu hình thực tế phải xác định ngưỡng bằng/đúng biên, currency conversion, tổng header, điều kiện ngân sách, ngày hiệu lực và cách kết hợp rule. Không để rule có khoảng trống hoặc hai rule xung đột mà không có thứ tự ưu tiên.

### 12.3. Quản lý người duyệt

Không gán approver bằng tên cá nhân cố định trong mọi rule nếu tổ chức thay đổi thường xuyên. Nên dùng vai trò hoặc quan hệ quản lý có kiểm soát, ví dụ budget owner của cost center, manager của BU hoặc CFO của legal entity. Tuy nhiên, phải xác minh rằng việc suy ra người duyệt luôn trả về đúng một người có quyền; nếu có nhiều hoặc không có kết quả, workflow phải dừng và báo lỗi.

### 12.4. Quản lý giao dịch đang chờ khi thay DoA

Khi rule mới có hiệu lực, cần xác định giao dịch đã gửi trước đó:

- Tiếp tục theo rule tại thời điểm submit?
- Chạy lại theo rule mới nếu chưa được duyệt?
- Giữ các phê duyệt cũ và yêu cầu bổ sung bước mới?
- Giao dịch đã duyệt nhưng chưa release có cần kiểm tra lại không?

Chính sách phải quy định trước và được test. Không thay đổi ngưỡng hồi tố để hợp thức hóa giao dịch đã vượt quyền.

## 13. Ví dụ thực hành A – PO vượt ngưỡng và thay đổi sau phê duyệt

### 13.1. Chính sách giả định

Pháp nhân VN01 có ma trận DoA cho PO tính theo **tổng giá trị trước thuế**, quy đổi về VND theo tỷ giá tại ngày submit:

| Khoảng giá trị | Tuyến duyệt |
|---|---|
| Đến và gồm 50 triệu VND | Trưởng bộ phận |
| Trên 50 đến và gồm 200 triệu VND | Trưởng bộ phận → Giám đốc chức năng |
| Trên 200 triệu VND | Trưởng bộ phận → Giám đốc chức năng → CFO |

Giả định giao dịch nằm trong ngân sách, nhà cung cấp đã được duyệt, không có điều kiện rủi ro bổ sung và không thuộc danh mục phải duyệt đặc biệt.

### 13.2. PO ban đầu

Người mua tạo PO gồm:

| Dòng | Giá trị trước thuế |
|---|---:|
| Thiết bị A | 80.000.000 VND |
| Thiết bị B | 70.000.000 VND |
| Dịch vụ lắp đặt | 30.000.000 VND |
| **Tổng** | **180.000.000 VND** |

Tổng PO 180 triệu nằm trong khoảng trên 50 đến 200 triệu. Workflow yêu cầu trưởng bộ phận và giám đốc chức năng duyệt. Khi cả hai duyệt, PO chuyển sang Approved; chỉ người có quyền release mới phát hành PO cho nhà cung cấp.

### 13.3. Sửa PO sau khi duyệt

Nhà cung cấp báo tăng khối lượng thiết bị A thêm 50 triệu. Tổng PO mới là:

\[
180.000.000 + 50.000.000 = 230.000.000\ \text{VND}
\]

Giá trị mới vượt 200 triệu, nên workflow cần cấp CFO theo chính sách. Hệ thống phải lưu version 180 triệu đã duyệt, thay đổi 50 triệu, version mới 230 triệu và các quyết định bổ sung. Nếu PO đã phát hành, phải dùng amendment/change order theo quy trình; không sửa trực tiếp chứng từ đã gửi nhà cung cấp mà không có dấu vết.

### 13.4. Các phép kiểm tra

1. Tổng giá trị được tính theo header, không chỉ theo từng dòng.
2. Thuế không bị cộng vào ngưỡng nếu chính sách quy định trước thuế.
3. Đúng ranh giới: 50 triệu thuộc cấp đầu; 200 triệu thuộc hai cấp; 200 triệu cộng thêm 1 đồng phải lên CFO.
4. Người lập PO không thể tự duyệt.
5. Giám đốc chức năng không thể bỏ qua bước trưởng bộ phận nếu workflow yêu cầu tuần tự.
6. Sau khi tăng giá trị, không thể release khi CFO chưa duyệt.
7. Lịch sử version và giá trị tại từng lần duyệt có thể truy xuất.

## 14. Ví dụ B – Phát hiện chia nhỏ giao dịch theo dự án

### 14.1. Tình huống

Một dự án cải tạo nhà máy có ngân sách mua thiết bị được duyệt. Trong cùng một ngày, người mua tạo ba PO cho cùng nhà cung cấp và cùng project ID:

| PO | Giá trị trước thuế |
|---|---:|
| PO-101 | 45.000.000 VND |
| PO-102 | 40.000.000 VND |
| PO-103 | 35.000.000 VND |
| **Tổng cộng** | **120.000.000 VND** |

Giả định DoA quy định các giao dịch liên quan cùng project và nhà cung cấp trong cửa sổ 7 ngày được rà soát tổng cam kết nếu có cùng mục đích mua. Mỗi PO riêng lẻ nằm dưới 50 triệu, nhưng tổng cộng 120 triệu thuộc tuyến duyệt hai cấp.

### 14.2. Thiết kế kiểm soát

- Bắt buộc nhập project ID, supplier ID, legal entity và loại chi phí.
- Tạo báo cáo hoặc rule cộng dồn trong khoảng thời gian được phê duyệt.
- Cảnh báo khi các PO liên quan có dấu hiệu chia nhỏ.
- Nếu chính sách quy định phải duyệt theo tổng cam kết, đưa giao dịch vào tuyến duyệt cao hơn hoặc chặn release để rà soát.
- Ghi lý do khi các giao dịch được xác nhận là độc lập, ví dụ khác phạm vi hoặc khác hợp đồng.

Không nên tự động gộp mọi PO cùng nhà cung cấp thành một giao dịch. Có thể là các nhu cầu độc lập hợp lệ. Điều kiện ghép phải dùng dữ liệu có cấu trúc và quy tắc được duyệt; người rà soát phải xác nhận mối liên quan.

### 14.3. Bằng chứng

Lưu danh sách giao dịch cùng project/supplier, khoảng thời gian, tổng giá trị, rule ID, cảnh báo, người rà soát và quyết định. Báo cáo nên theo dõi cả các trường hợp chia nhỏ lặp lại theo người tạo, bộ phận và nhà cung cấp.

## 15. Ví dụ C – Giao dịch ngoại tệ và ngưỡng phê duyệt

### 15.1. Chính sách giả định

VN01 có functional currency VND. DoA quy định ngưỡng PO theo VND trước thuế. Người mua tạo PO bằng USD **8.000**. Tỷ giá được duyệt tại ngày submit là **1 USD = 25.000 VND**.

\[
8.000 \times 25.000 = 200.000.000\ \text{VND}
\]

Theo ma trận ở ví dụ A, giao dịch đúng 200 triệu cần trưởng bộ phận và giám đốc chức năng duyệt, chưa cần CFO.

### 15.2. Nếu tỷ giá thay đổi sau khi submit

Nếu tỷ giá ngày hôm sau là 25.200 VND/USD, giá trị quy đổi sẽ thành 201.600.000 VND. Không tự động đổi tuyến duyệt của giao dịch đã submit nếu policy quy định khóa tỷ giá tại thời điểm submit. Nếu policy yêu cầu dùng tỷ giá tại ngày release hoặc ngày PO, hệ thống cần xác định rõ thời điểm và cách tái tính.

Khi giao dịch được sửa, tăng số tiền USD hoặc đổi ngày có ảnh hưởng tới tỷ giá, phải tính lại theo policy và có thể yêu cầu phê duyệt lại. Lưu cả USD gốc, rate ID, ngày, số tiền VND, policy version và lý do thay đổi.

### 15.3. Các kiểm soát bắt buộc

- Cặp tiền và chiều yết giá rõ ràng.
- Nguồn tỷ giá và ngày hiệu lực được phê duyệt.
- Không cho người lập tự nhập tỷ giá không có quyền.
- Nếu thiếu tỷ giá hợp lệ, hold giao dịch thay vì tự dùng tỷ giá mặc định không rõ nguồn.
- Báo cáo được giao dịch sát ngưỡng, giao dịch đổi ngày hoặc đổi tiền tệ sau submit.

## 16. Ví dụ D – Thanh toán có kiểm soát maker-checker

### 16.1. Quy trình giả định

Một payment batch của VN01 gồm ba hóa đơn:

| Hóa đơn | Giá trị phải trả |
|---|---:|
| AP-001 | 60.000.000 VND |
| AP-002 | 45.000.000 VND |
| AP-003 | 30.000.000 VND |
| **Tổng batch** | **135.000.000 VND** |

Giả định payment DoA quy định:

- Đến 100 triệu: một người duyệt độc lập.
- Trên 100 triệu: hai người duyệt độc lập.

Nếu kiểm soát áp dụng theo tổng batch, 135 triệu cần hai approver. Không thể chia batch thành 90 triệu và 45 triệu chỉ để tránh cấp duyệt cao hơn nếu các khoản cùng đợt thanh toán và cùng mục đích.

### 16.2. Các bước

1. AP team tạo payment proposal từ hóa đơn đã duyệt.
2. Hệ thống kiểm tra vendor status, due date, bank account, currency, duplicate payment và hold status.
3. Maker kiểm tra danh sách hóa đơn và tổng batch.
4. Approver 1 xác nhận chứng từ, số tiền và tài khoản thụ hưởng.
5. Approver 2 xác nhận độc lập theo DoA.
6. Người được quyền release gửi lệnh tới ngân hàng/cổng thanh toán.
7. Ngân hàng trả kết quả; ERP cập nhật trạng thái và đối chiếu sao kê.

### 16.3. Kiểm tra thay đổi tài khoản ngân hàng

Giả sử vendor vừa thay tài khoản ngân hàng trước ngày payment. Dù payment batch dưới ngưỡng, hệ thống có thể cần hold và xác minh độc lập. Phê duyệt payment không thay thế việc xác minh master data. Người sửa tài khoản không được tự xác nhận thay đổi và release payment nếu vi phạm SoD.

### 16.4. Bằng chứng

Giữ payment batch ID, danh sách invoice, tổng tiền, bank account version, kết quả xác minh, maker, approver 1/2, thời điểm release, bank reference và kết quả reconciliation. Nếu một khoản bị ngân hàng từ chối, không tự tạo lệnh mới không có liên kết; phải xử lý trạng thái và chống thanh toán trùng.

## 17. Kiểm thử SIT/UAT và tiêu chí nghiệm thu

### 17.1. Ma trận ca kiểm thử

| Test ID | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| WF-01 | PO đúng bằng ngưỡng thấp | Chỉ tuyến duyệt theo quy tắc biên được kích hoạt |
| WF-02 | PO cao hơn ngưỡng một đơn vị tiền nhỏ nhất | Thêm cấp duyệt cao hơn |
| WF-03 | PO có nhiều dòng, tổng header vượt ngưỡng | Workflow dùng đúng cơ sở tổng đã duyệt |
| WF-04 | PO sửa tăng sau khi được duyệt | Reapproval theo giá trị/version mới; không release sớm |
| WF-05 | Ba PO liên quan có tổng vượt ngưỡng cộng dồn | Cảnh báo/rà soát theo rule; không tự gộp giao dịch độc lập |
| WF-06 | PO ngoại tệ sát ngưỡng | Đúng rate type, rate date, currency conversion |
| WF-07 | Người lập tự duyệt giao dịch | Hệ thống từ chối theo SoD |
| WF-08 | Không tìm thấy approver | Hold và cảnh báo; không bỏ qua bước |
| WF-09 | Approver vắng mặt, delegation hết hạn | Chỉ người thay thế hợp lệ được duyệt |
| WF-10 | Approver quá SLA | Escalation đúng; không auto-approve trái policy |
| WF-11 | Payment batch vượt ngưỡng | Đủ hai approver độc lập, maker không tự duyệt |
| WF-12 | Vendor đổi bank account trước payment | Hold/xác minh bổ sung theo rule |
| WF-13 | Journal thủ công vào tài khoản nhạy cảm | Workflow bổ sung đúng kể cả khi giá trị thấp |
| WF-14 | Inventory adjustment lặp nhiều lần dưới ngưỡng | Báo cáo tích lũy/cảnh báo theo chính sách |
| WF-15 | Rule DoA thay đổi khi có giao dịch đang chờ | Xử lý theo effective date và policy về pending transaction |
| WF-16 | API/import tạo giao dịch vượt ngưỡng | Workflow giống kênh UI; không bypass |
| WF-17 | Workflow service lỗi giữa các bước | Trạng thái an toàn, không post/release khi chưa đủ duyệt |
| WF-18 | Audit trail và báo cáo ngoại lệ | Truy được rule version, người duyệt, giá trị và thời điểm |

### 17.2. Test case phải lưu gì?

- Test ID, requirement/DoA rule ID, pháp nhân và loại giao dịch.
- User/role của người tạo, approver và người thực thi.
- Giá trị đầu vào, currency, thuế, cơ sở tính ngưỡng và rate ID.
- Ngưỡng áp dụng, tuyến duyệt kỳ vọng và workflow version.
- Trạng thái trước/sau mỗi bước, thời điểm và lý do.
- Các trường bị thay đổi, version chứng từ và kết quả tính lại.
- Audit log, chứng từ, journal/payment reference và defect/retest.
- Expected result, actual result, kết luận và người xác nhận.

### 17.3. Tiêu chí nghiệm thu minh họa

1. Mọi loại giao dịch trọng yếu trong phạm vi có rule DoA, owner, ngày hiệu lực và cơ sở tính giá trị được phê duyệt.
2. Các test tại ngưỡng, dưới ngưỡng và trên ngưỡng đi đúng tuyến, không có khoảng trống/chồng lấn ngoài chủ đích.
3. Không người nào tự duyệt giao dịch của chính mình hoặc vi phạm tổ hợp SoD bị cấm.
4. Thay đổi trường nhạy cảm sau duyệt kích hoạt reapproval hoặc kiểm soát được định nghĩa.
5. Không giao dịch nào được release/post/payment khi thiếu phê duyệt bắt buộc.
6. Ngoại lệ không tìm được approver, quá SLA, khẩn cấp và delegation có trạng thái, chủ xử lý và audit.
7. Giao dịch từ UI, API, import và mobile đều chịu cùng rule.
8. Báo cáo kiểm soát truy được rule version, người duyệt, giá trị, thay đổi và trạng thái cuối.
9. Thay đổi DoA được kiểm soát version, effective date, test và phương án quay lui.

Các ngưỡng và phạm vi kiểm thử phải được doanh nghiệp phê duyệt. Một bộ test đạt không thay thế việc theo dõi giao dịch thực tế và rà soát SoD định kỳ.
## 18. Giám sát và cải tiến workflow sau go-live

### 18.1. Chỉ số vận hành

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Approval cycle time | Thời gian từ submit đến quyết định cuối, phân theo loại giao dịch/cấp | Phát hiện nút thắt và SLA không phù hợp |
| Pending aging | Số giao dịch chờ theo khoảng tuổi | Xác định hồ sơ bị treo |
| Rejection/return rate | Tỷ lệ bị từ chối hoặc trả lại | Chất lượng dữ liệu và hướng dẫn người dùng |
| Reapproval rate | Tỷ lệ giao dịch phải duyệt lại sau sửa | Chất lượng nhập liệu và thay đổi |
| Emergency/override rate | Số giao dịch đi đường khẩn cấp hoặc override | Theo dõi ngoại lệ và rủi ro |
| SoD conflict | Số xung đột quyền, quyền tạm thời, vi phạm | Hiệu quả kiểm soát truy cập |
| Threshold distribution | Phân bố giao dịch ngay dưới/trên ngưỡng | Dấu hiệu chia nhỏ hoặc thiết kế ngưỡng không hợp lý |
| Workflow failure rate | Tỷ lệ workflow lỗi, không tìm được approver, timeout | Chất lượng cấu hình và dịch vụ |
| Duplicate/changed transaction | Giao dịch trùng hoặc thay đổi sau duyệt | Tính toàn vẹn và hiệu lực phê duyệt |

Chỉ số phải phân theo pháp nhân, BU, loại giao dịch, người tạo, approver và mức giá trị. Một cycle time trung bình thấp có thể che giấu một số payment lớn bị treo nhiều ngày.

### 18.2. Rà soát ngưỡng định kỳ

Ngưỡng được đặt cách đây vài năm có thể không còn phù hợp do lạm phát, quy mô giao dịch, thay đổi cơ cấu tổ chức hoặc rủi ro mới. Rà soát:

- Số lượng và giá trị giao dịch ở từng khoảng.
- Tần suất giao dịch ngay dưới ngưỡng.
- Số giao dịch phải xin ngoại lệ.
- Mức độ tập trung quyền vào một vài cá nhân.
- Thời gian duyệt và backlog.
- Sự thay đổi ngân sách, pháp nhân, tiền tệ và quy trình.
- Kết quả kiểm toán, sự cố và phát hiện gian lận.

Không tự động tăng ngưỡng chỉ để giảm số lượng phê duyệt. Phải cân bằng hiệu quả vận hành với mức độ rủi ro và được chủ sở hữu DoA phê duyệt.

### 18.3. Cảnh báo và rà soát bất thường

Các cảnh báo có thể gồm:

- Nhiều giao dịch cùng người tạo nằm ngay dưới ngưỡng.
- Một nhà cung cấp nhận nhiều PO nhỏ bất thường cùng ngày/dự án.
- Giao dịch được duyệt ngoài giờ hoặc từ vị trí bất thường.
- Người duyệt phê duyệt hàng loạt trong thời gian rất ngắn.
- Tỷ lệ emergency approval tăng đột biến.
- Thay đổi bank account ngay trước payment.
- Một người có nhiều role xung đột hoặc được ủy quyền kéo dài.
- Workflow rule bị sửa sát thời điểm giao dịch lớn.

Cảnh báo là tín hiệu để điều tra, không tự động kết luận gian lận. Cần giữ dữ liệu, kiểm tra ngữ cảnh và ghi kết quả rà soát.

## 19. Kế hoạch triển khai từ DoA đến cấu hình production

### 19.1. Các giai đoạn

| Giai đoạn | Công việc | Đầu ra |
|---|---|---|
| Khảo sát | Thu thập DoA, ngân sách, quy trình, SoD và ngoại lệ hiện tại | Current-state, risk register |
| Thiết kế | Xác định ngưỡng, cơ sở tính, role, workflow và escalation | DoA matrix, workflow design, SoD matrix |
| Fit–gap | So chức năng chuẩn ERP với yêu cầu kiểm soát | Gap register, decision log |
| Cấu hình | Thiết lập rule, người duyệt, condition, notification và audit | Config baseline, version |
| SIT | Kiểm thử ranh giới, thay đổi, ngoại lệ, API/import và lỗi workflow | SIT results, defect/retest |
| UAT | Chủ quy trình và tài chính kiểm tra giao dịch thật theo vai trò | UAT sign-off |
| Cutover | Chuyển rule, role, delegation và giao dịch đang chờ | Cutover checklist, reconciliation |
| Hypercare | Theo dõi backlog, lỗi, escalation và quyền | Dashboard, issue log, handover |

### 19.2. Phân biệt cấu hình và chính sách

DoA là chính sách được tổ chức phê duyệt; cấu hình ERP là cách hiện thực chính sách. Nếu cấu hình không thể biểu diễn chính xác một quy tắc, phải ghi gap và quyết định phương án thay thế. Không sửa chính sách chỉ để vừa khả năng sản phẩm mà không có người có thẩm quyền chấp thuận.

### 19.3. Cutover workflow

Trước go-live:

1. Chốt version DoA và ngày hiệu lực.
2. Tải role, approver hierarchy, delegation và phạm vi pháp nhân.
3. Kiểm tra approver không nghỉ việc, không bị khóa và có đúng quyền.
4. Xử lý các giao dịch đang chờ ở hệ thống cũ: tiếp tục, chuyển đổi, hủy hoặc tạo lại theo quy tắc.
5. Kiểm tra giao dịch đã duyệt nhưng chưa release/post.
6. Kiểm tra thông báo, email/task inbox, escalation và tài khoản dịch vụ.
7. Chạy smoke test cho PR/PO, payment, journal, inventory adjustment và giao dịch ngoại lệ.
8. Chốt người hỗ trợ, hotline, runbook và báo cáo backlog.

Không chuyển một giao dịch đang chờ từ hệ thống cũ sang ERP mới chỉ bằng cách nhập lại số tiền. Phải giữ trạng thái, phê duyệt cũ có còn hiệu lực không, tài liệu hỗ trợ và cách tiếp tục theo DoA mới.

## 20. Bài tập tự thực hành

**Tình huống giả định:** Công ty An Phú có hai pháp nhân VN01 và SG01. DoA của VN01 quy định:

- PO đến 50 triệu VND: Trưởng bộ phận duyệt.
- Trên 50 đến 200 triệu VND: Trưởng bộ phận và Giám đốc chức năng duyệt.
- Trên 200 triệu VND: thêm CFO.
- Payment trên 100 triệu VND: hai người duyệt độc lập.
- Thay đổi tài khoản ngân hàng nhà cung cấp cần xác minh độc lập.

Một người mua tạo PO bằng USD 8.000, tỷ giá được duyệt tại ngày submit là 25.000 VND/USD. PO ban đầu được duyệt. Sau đó người mua tăng giá trị thêm 50 triệu VND. Cùng ngày, người mua tạo thêm hai PO khác cho cùng nhà cung cấp và cùng project với giá trị lần lượt 40 triệu và 35 triệu VND. Cuối tuần, AP tạo một payment batch gồm ba hóa đơn với tổng 135 triệu VND. Nhà cung cấp vừa gửi yêu cầu đổi tài khoản ngân hàng.

**Yêu cầu:**

1. Tính giá trị PO USD quy đổi sang VND và xác định tuyến duyệt ban đầu.
2. Xác định hành vi workflow khi PO tăng thêm 50 triệu.
3. Tính tổng ba PO liên quan và nêu kiểm soát cần áp dụng để phát hiện chia nhỏ.
4. Xác định số người duyệt payment batch theo DoA.
5. Nêu những kiểm tra cần thực hiện trước khi payment được release sau khi vendor đổi tài khoản ngân hàng.
6. Viết ít nhất sáu test case, bao gồm ranh giới ngưỡng, sửa sau duyệt, chia nhỏ, SoD, delegation và API/import.
7. Liệt kê dữ liệu audit trail cần giữ và người có thẩm quyền ký nghiệm thu.

### 20.1. Gợi ý tự đối chiếu

- PO USD 8.000 × 25.000 = **200.000.000 VND**. Theo quy tắc, đúng 200 triệu thuộc tuyến Trưởng bộ phận + Giám đốc chức năng.
- Sau khi tăng 50 triệu, tổng thành **250.000.000 VND**; cần cấp CFO. Giữ version 200 triệu đã duyệt, version mới và không release khi thiếu phê duyệt bổ sung.
- Hai PO khác 40 + 35 triệu, cộng với PO gốc hoặc amendment liên quan project/supplier, tạo tổng cam kết cần rà soát theo rule. Nếu cộng cả PO sau amendment 250 triệu thì tổng cam kết giả định là **325.000.000 VND**; việc cộng dồn phải dựa trên project/contract ID và chính sách, không tự động gộp nếu mục đích độc lập.
- Payment batch 135 triệu lớn hơn 100 triệu nên cần **hai approver độc lập**, maker không được là một trong hai nếu policy cấm.
- Vendor đổi bank account: hold payment theo rule; xác minh độc lập qua kênh đã đăng ký; ghi version master data, người sửa và người xác nhận; kiểm tra tài khoản trên payment proposal; chỉ release khi xác minh và phê duyệt đủ.
- Test case có thể gồm: PO đúng 200 triệu; PO 200 triệu + 1 đồng; amendment tăng giá trị; cộng dồn theo project; maker tự duyệt; delegation hết hạn; payment sau đổi tài khoản; giao dịch API vượt ngưỡng.
- Audit trail cần giữ transaction ID/version, số tiền/currency/rate ID, rule version, approver/role, thời gian, quyết định/lý do, thay đổi trường, bank account version, release reference và kết quả ngân hàng.

Người ký gồm chủ quy trình mua hàng, chủ ngân sách, tài chính/kế toán, treasury hoặc payment owner, chủ kiểm soát nội bộ và CNTT xác nhận cấu hình theo phần trách nhiệm. Người triển khai không tự ký thay chủ nghiệp vụ.

## 21. Checklist nghiệm thu luồng phê duyệt

### Chính sách và ma trận thẩm quyền

- [ ] Mỗi loại giao dịch trọng yếu có DoA owner và version.
- [ ] Ngưỡng ghi rõ tiền tệ, trước/sau thuế, header/line, cộng dồn và thời điểm quy đổi.
- [ ] Khoảng ngưỡng không có lỗ hổng hoặc chồng lấn không chủ đích.
- [ ] Có điều kiện rủi ro phi giá trị như NCC mới, đổi tài khoản, tài khoản nhạy cảm và ngoài ngân sách.
- [ ] DoA được phê duyệt theo pháp nhân/BU/đơn vị và ngày hiệu lực.

### Workflow và SoD

- [ ] Workflow tuần tự/song song/điều kiện đúng chính sách.
- [ ] Người tạo không tự duyệt; maker-checker payment hoạt động.
- [ ] Quyền release/post/execute tách khỏi quyền approve khi cần.
- [ ] Delegation có phạm vi, thời hạn, người thay thế và audit.
- [ ] Không tìm thấy approver hoặc quá SLA không tự động bỏ bước.
- [ ] Thay đổi sau duyệt kích hoạt reapproval theo trường nhạy cảm.
- [ ] Emergency/override có điều kiện, lý do và hậu kiểm.

### Kiểm thử và bằng chứng

- [ ] Đã thử dưới ngưỡng, đúng ngưỡng, trên ngưỡng và giao dịch nhiều dòng.
- [ ] Đã thử ngoại tệ, tỷ giá, thuế và giá trị tích lũy.
- [ ] Đã thử UI, API, import, mobile và các kênh tạo giao dịch khác.
- [ ] Đã thử SoD, delegation, approver nghỉ việc, workflow lỗi và escalation.
- [ ] Audit trail lưu giá trị tại thời điểm duyệt, rule version và danh tính.
- [ ] Báo cáo giao dịch chờ, override, thay đổi và chia nhỏ có thể xuất.
- [ ] Defect trọng yếu được xử lý/retest và có người xác nhận.

### Cutover và vận hành

- [ ] DoA, role, approver hierarchy và delegation đã được kiểm tra trước go-live.
- [ ] Giao dịch đang chờ ở hệ thống cũ có phương án chuyển/đóng rõ.
- [ ] Có runbook, owner, SLA, escalation và đầu mối hỗ trợ.
- [ ] Có lịch rà soát DoA/SoD và chỉ số vận hành.
- [ ] Thay đổi production phải qua change control và kiểm thử hồi quy.

**Kết quả cần đạt** là mỗi giao dịch vượt ngưỡng được chuyển tới đúng người có thẩm quyền, đúng phạm vi và đúng thời điểm; giao dịch không thể tự đi tiếp khi thiếu phê duyệt; mọi thay đổi, ngoại lệ và quyết định đều có thể truy vết; đồng thời quy trình vẫn đủ rõ để người dùng thực hiện và đội vận hành kiểm soát sau go-live.
